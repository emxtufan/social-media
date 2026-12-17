from pathlib import Path
import warnings
import av
from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image
from pypdf import PdfReader
from . import config as cfg
from .security import Ctx
from .db import Media, uid

router = APIRouter(prefix="/api/v1/media")
FORMATS = {".png":("image/png","image",10),".jpg":("image/jpeg","image",10),
    ".jpeg":("image/jpeg","image",10),".gif":("image/gif","image",10),
    ".mp4":("video/mp4","video",500),".pdf":("application/pdf","document",100)}

def inspect(path, kind, mime):
    if kind=="image":
        with warnings.catch_warnings():
            warnings.simplefilter("error",Image.DecompressionBombWarning)
            with Image.open(path) as im:
                if Image.MIME.get(im.format)!=mime or im.width*im.height>=36152320 or getattr(im,"n_frames",1)>250:
                    raise ValueError()
                im.verify()
    elif kind=="document":
        with path.open("rb") as f:
            if f.read(5)!=b"%PDF-":
                raise ValueError()
            f.seek(0)
            reader = PdfReader(f,strict=True)
            if reader.is_encrypted or not 1<=len(reader.pages)<=300:
                raise ValueError()
    else:
        with path.open("rb") as f:
            if path.stat().st_size<75000 or f.read(8)[4:]!=b"ftyp":
                raise ValueError()
        with av.open(str(path), format="mov",options={"protocol_whitelist":"file","enable_drefs":"0"}) as clip:
            if not clip.streams.video or not clip.duration or not 3<=clip.duration/av.time_base<=1800:
                raise ValueError()

def describe(m):
    return dict(id=m.id,name=m.name,kind=m.kind,mime=m.mime,size=m.size,url="/api/v1/media/"+m.id)

@router.post("/upload")
def upload(file: UploadFile,ctx: Ctx):
    ctx.need("write")
    name = Path(file.filename or "").name
    fmt = FORMATS.get(Path(name).suffix.lower())
    if not fmt or file.content_type!=fmt[0]:
        raise HTTPException(400,"Alege o imagine JPG, PNG, GIF, un MP4 sau un PDF.")
    mime,kind,limit = fmt
    ident = uid()
    path = cfg.MEDIA / ident
    try:
        size = 0
        with path.open("xb") as f:
            while chunk := file.file.read(1024**2):
                size += len(chunk)
                if size > limit*1000000:
                    raise HTTPException(413,f"Fișierul depășește {limit} MB.")
                f.write(chunk)
        try:
            inspect(path,kind,mime)
        except Exception:
            raise HTTPException(400,"Fișier invalid. Verifică formatul, durata sau numărul de pagini.")
        item = Media(id=ident,workspace=ctx.ws,name=name[:200],kind=kind,mime=mime,size=size)
        ctx.db.add(item)
        ctx.audit("Fișier adăugat",ident)
        ctx.db.commit()
        return describe(item)
    except Exception:
        path.unlink(missing_ok=True)
        raise

@router.get("/{id}")
def download(id:str,ctx:Ctx):
    item = ctx.need().get(Media,id)
    return FileResponse(cfg.MEDIA/item.id, media_type=item.mime,filename=item.name,
        content_disposition_type="attachment" if item.kind=="document" else "inline")
