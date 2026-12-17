"""Instagram Login, professional account identity, renewable grants and publishing."""
import base64
import hmac
import io
import json
import re
import secrets
import time
from urllib.parse import urlencode, urlsplit

import av
import httpx
from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Form, HTTPException, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse
from PIL import Image, ImageOps
from pydantic import BaseModel
from sqlalchemy import delete, select, update

from . import config as cfg
from .db import Account, Audit, Event, Login, Media, Member, Post, Session, State, now, uid
from .linkedin import PublishError, RECONNECT, UNKNOWN, seal, unseal
from .security import ADMIN, Ctx, DB, digest, session_for

router = APIRouter(prefix="/api")
GRAPH = "https://graph.instagram.com"
SCOPE = ("instagram_business_basic", "instagram_business_content_publish")
DAY = 86400
MEDIA_PATH = "/api/instagram/media/"
REAUTHORIZE = "Autorizarea Instagram a expirat sau a fost retrasă. Reconectează contul."
UNCERTAIN = "Verifică postarea în Instagram înainte de o nouă încercare. ESA nu va retrimite automat."


def api(path):
    return f"{GRAPH}/{cfg.IG_VERSION}/{path}"


def bearer(token):
    return {"Authorization": "Bearer " + token}


def state_key(value):
    # LinkedIn uses 64 hexadecimal digits, so its state can never have this prefix.
    return "ig" + digest(value)[:62]


def numeric(value):
    ident = str(value)
    if not re.fullmatch(r"[1-9][0-9]{0,39}", ident):
        raise ValueError("invalid Instagram id")
    return ident


def settings():
    credentials, state = cfg.instagram_configuration()
    if state != "ready":
        raise HTTPException(503, cfg.instagram_message(state))
    return credentials


class Connect(BaseModel):
    account: str | None = None


@router.post("/auth/instagram/start")
def start(data: Connect, ctx: Ctx):
    ctx.need("admin")
    if data.account and ctx.get(Account, data.account).provider != "instagram":
        raise HTTPException(400, "Alege un cont Instagram.")
    client, _ = settings()
    state = secrets.token_urlsafe(40)
    ctx.db.execute(delete(State).where(State.expires <= now()))
    # Domain separation prevents a LinkedIn callback from consuming this state.
    ctx.db.add(State(id=state_key(state), user=ctx.user.id, workspace=ctx.ws,
                     session=ctx.login.id, expires=now()+600, org=False, target=data.account))
    ctx.db.commit()
    return {"url": "https://www.instagram.com/oauth/authorize?" + urlencode({
        "client_id": client, "redirect_uri": cfg.IG_CALLBACK, "response_type": "code",
        "scope": ",".join(SCOPE), "state": state, "enable_fb_login": "0", "force_reauth": "true",
    })}


def back(result):
    return RedirectResponse(cfg.URL + "/#/accounts?result=ig_" + result, 303)


@router.get("/auth/instagram/callback", include_in_schema=False)
def callback(db: DB, state: str="", code: str="", error: str=""):
    # The public media host need not (and must not) receive the local ESA session cookie.
    # Return only an encrypted ticket to the fixed application origin. The local handler
    # verifies the initiating session, workspace and role before exchanging any code.
    if cfg.IG_URL and not (state or code or error):
        return {"service":"esa-instagram","callback":"reachable"}
    if not cfg.IG_URL or len(state)>120 or len(code)>4096 or not db.scalar(select(State.id).where(
            State.id==state_key(state), State.expires>now(), State.pending.is_(None))):
        return back("invalid")
    ticket = seal(dict(state=state, code=code, denied=bool(error or not code)))
    return RedirectResponse(cfg.URL+"/api/auth/instagram/complete?"+urlencode({"ticket":ticket}), 303)


def long_token(response):
    data = response.raise_for_status().json()
    access, ttl = data["access_token"], int(data["expires_in"])
    if not isinstance(access, str) or not access or ttl <= 0:
        raise ValueError("token")
    return dict(access=access, expires=now()+ttl, issued=now())


def exchange(code):
    client, secret = settings()
    form = dict(client_id=client, client_secret=secret, grant_type="authorization_code",
                redirect_uri=cfg.IG_CALLBACK, code=code)
    data = httpx.post("https://api.instagram.com/oauth/access_token",
                      files={k:(None,v) for k,v in form.items()}, timeout=20).raise_for_status().json()
    short = data["data"][0] if "data" in data else data
    permissions = short.get("permissions", [])
    if isinstance(permissions, str):
        permissions = re.split(r"[\s,]+", permissions)
    if not set(SCOPE).issubset(permissions):
        raise PermissionError()
    token = long_token(httpx.get(GRAPH+"/access_token", params=dict(grant_type="ig_exchange_token",
        client_secret=secret, access_token=short["access_token"]), timeout=20))
    profile = httpx.get(api("me"), headers=bearer(token["access"]),
                        params={"fields":"user_id,username"}, timeout=20).raise_for_status().json()
    ident = numeric(profile["user_id"])
    scoped_id = numeric(short.get("user_id") or profile.get("id") or ident)
    token["subject"] = digest(f"ig-user:{client}:{scoped_id}")
    if not re.fullmatch(r"[A-Za-z0-9._]{1,30}",profile["username"]):
        raise ValueError("username")
    return "instagram:"+ident, "@"+profile["username"], token


@router.get("/auth/instagram/complete", include_in_schema=False)
def complete(db: DB, request: Request, ticket: str=""):
    try:
        login = session_for(db, request)
        data = json.loads(cfg.CIPHER.decrypt(ticket.encode(), ttl=120))
        key = state_key(data["state"])
    except (HTTPException, InvalidToken, ValueError, KeyError, TypeError):
        return back("invalid")
    st = db.scalar(delete(State).where(State.id==key, State.session==login.id,
        State.user==login.user, State.workspace==login.workspace, State.expires>now(),
        State.pending.is_(None)).returning(State))
    db.commit()
    if not st or db.scalar(select(Member.role).where(Member.workspace==st.workspace,
            Member.user==st.user)) not in ADMIN:
        return back("invalid")
    if data["denied"]:
        return back("denied")
    try:
        urn, name, token = exchange(data["code"])
    except PermissionError:
        return back("scope")
    except (httpx.HTTPError, HTTPException, ValueError, TypeError, KeyError, IndexError, AttributeError):
        return back("error")
    # Recheck after the network round trip, in case the session or role changed.
    if not db.scalar(select(Member.id).where(Member.workspace==st.workspace,Member.user==st.user,
            Member.role.in_(ADMIN))) or not db.scalar(select(Login.id).where(
            Login.id==st.session, Login.workspace==st.workspace, Login.expires>now())):
        return back("invalid")
    account = db.scalar(select(Account).where(Account.workspace==st.workspace,
        Account.provider=="instagram", Account.urn==urn))
    if st.target and (not account or account.id!=st.target or not account.credentials):
        return back("wrong")
    if not account:
        account = Account(id=uid(),workspace=st.workspace,provider="instagram",urn=urn,org=False)
        db.add(account)
    account.name, account.photo, account.revoked = name, None, False
    account.instagram_subject = token.pop("subject", None)
    account.connected, account.expires, account.scope = now(), token["expires"], " ".join(SCOPE)
    account.credentials = seal(token)
    db.add(Audit(workspace=st.workspace,user=st.user,action="Instagram conectat",target=account.id))
    db.commit()
    return back("ok")


def authorize(db, account):
    if not account or account.provider!="instagram" or not account.credentials or account.revoked or account.expires<=now():
        raise PublishError(REAUTHORIZE, RECONNECT)
    data = unseal(account.credentials)
    if account.expires<=now()+7*DAY and data["issued"]<=now()-DAY:
        previous = account.credentials
        try:
            newer = long_token(httpx.get(GRAPH+"/refresh_access_token",params={
                "grant_type":"ig_refresh_token", "access_token":data["access"]},timeout=20))
        except (httpx.HTTPError,ValueError,TypeError,KeyError):
            if account.expires<=now()+600:
                raise PublishError("Instagram nu a putut reînnoi autorizarea. Verifică din nou conexiunea.")
        else:
            db.execute(update(Account).where(Account.id==account.id,Account.credentials==previous,
                Account.revoked.is_(False)).values(credentials=seal(newer),expires=newer["expires"]))
            db.commit()
            db.refresh(account)
            if not account.credentials or account.revoked:
                raise PublishError(REAUTHORIZE, RECONNECT)
            data = unseal(account.credentials)
    return data["access"]


def renew():
    with Session() as db:
        ids = db.scalars(select(Account.id).where(Account.provider=="instagram",
            Account.revoked.is_(False), Account.credentials.is_not(None),
            Account.expires>now(), Account.expires<=now()+7*DAY)).all()
        db.commit()
        for ident in ids:
            try:
                authorize(db, db.get(Account,ident))
            except (PublishError,InvalidToken,KeyError):
                db.rollback()
            db.commit()
    return False


def validate(body, media):
    if not media:
        raise HTTPException(400,"Instagram necesită o fotografie, un carusel sau un Reel.")
    if len(body)>2200:
        raise HTTPException(400,"Descrierea Instagram poate avea maximum 2.200 de caractere.")
    if len(media)>20 or (len(media)>1 and any(m.kind!="image" for m in media)):
        raise HTTPException(400,"Alege până la 20 de fotografii sau un singur Reel MP4.")
    for m in media:
        if m.mime not in ("image/png","image/jpeg","video/mp4"):
            raise HTTPException(400,"Pentru Instagram alege JPG, PNG sau MP4. PDF și GIF nu sunt acceptate.")
        try:
            path = cfg.MEDIA/m.id
            if m.kind=="image":
                with Image.open(path) as img:
                    width,height=img.size
                    if img.getexif().get(274) in (5,6,7,8):
                        width,height=height,width
                    if not 0.8<=width/height<=1.91 or getattr(img,"n_frames",1)!=1:
                        raise HTTPException(400,"Alege o fotografie statică între 4:5 și 1,91:1, de exemplu 1080 × 1350 sau 1080 × 1080.")
            else:
                with av.open(str(path),format="mov",options={"protocol_whitelist":"file","enable_drefs":"0"}) as clip:
                    track=clip.streams.video[0]
                    if (not clip.duration or not 3<=clip.duration/av.time_base<=900
                        or track.codec_context.name not in ("h264","hevc") or track.width>1920
                        or not 23<=float(track.average_rate or 0)<=60
                        or any(a.codec_context.name!="aac" or (a.rate or 0)>48000 or a.channels>2
                               for a in clip.streams.audio)):
                        raise HTTPException(400,"Pentru Reels folosește un MP4 H.264/HEVC de 3 secunde–15 minute, maximum 1920 px lățime, 23–60 fps și sunet AAC.")
        except (OSError,ValueError,TypeError,IndexError):
            raise HTTPException(400,"Nu am putut verifica fișierul pentru Instagram.")


def jpeg(path):
    # Meta downloads a metadata-free JPEG, never the original or its EXIF GPS fields.
    with Image.open(path) as source:
        im = ImageOps.exif_transpose(source)
        im.thumbnail((1440,1800),Image.Resampling.LANCZOS)
        if "A" in im.getbands() or "transparency" in im.info:
            rgba = im.convert("RGBA")
            im = Image.new("RGB",rgba.size,"white")
            im.paste(rgba,mask=rgba.getchannel("A"))
        output = io.BytesIO()
        im.convert("RGB").save(output,format="JPEG",quality=92,optimize=True)
        return output.getvalue()


def media_url(post, item):
    expires = now()+1800
    filename = item.id+(".mp4" if item.kind=="video" else ".jpg")
    signature = digest(f"ig-media/{post.id}/{post.claim}/{filename}/{expires}")
    return f"{cfg.IG_URL}{MEDIA_PATH}{post.id}/{filename}?expires={expires}&sig={signature}"


@router.api_route("/instagram/media/{post_id}/{filename}",methods=["GET","HEAD"],include_in_schema=False)
def fetch_media(post_id: str, filename: str, db: DB, expires: int=0, sig: str=""):
    unavailable = HTTPException(404,"Fișier indisponibil.")
    if (not cfg.IG_URL or expires<=now() or not re.fullmatch(r"[a-f0-9]{64}",sig)
            or not re.fullmatch(r"[a-f0-9]{32}\.(jpg|mp4)",filename)):
        raise unavailable
    post = db.get(Post,post_id)
    if (not post or post.platform!="instagram" or post.status!="PROCESSING" or not post.claim
            or post.deleted or filename[:32] not in post.media or not hmac.compare_digest(sig,
                digest(f"ig-media/{post.id}/{post.claim}/{filename}/{expires}"))):
        raise unavailable
    account = db.get(Account,post.account)
    item = db.get(Media,filename[:32])
    if (not account or account.workspace!=post.workspace or account.provider!="instagram"
            or account.revoked or not account.credentials or not item or item.workspace!=post.workspace):
        raise unavailable
    path = cfg.MEDIA/item.id
    if item.mime=="video/mp4" and filename.endswith(".mp4"):
        return FileResponse(path,media_type="video/mp4")
    if item.mime not in ("image/jpeg","image/png") or not filename.endswith(".jpg"):
        raise unavailable
    return Response(jpeg(path),media_type="image/jpeg")


def graph_result(response, final=False):
    code = response.status_code
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if isinstance(payload,dict) and response.is_success and "error" not in payload:
        return payload
    error = payload.get("error") if isinstance(payload,dict) else None
    number = error.get("code") if isinstance(error,dict) else None
    if code==401 or number in (190,102):
        raise PublishError(REAUTHORIZE, RECONNECT, code)
    if final and (not isinstance(error, dict) or code>=500 or code in (408,409)):
        raise PublishError(UNCERTAIN,UNKNOWN,code)
    if code==429 or number in (4,17,32,613):
        raise PublishError("Instagram a atins limita de solicitări. Reîncearcă mai târziu.",code=code)
    if code==403 or number in (10,200):
        raise PublishError("Verifică drepturile de publicare din aplicația Meta și accesul contului profesional.",code=code)
    raise PublishError("Instagram a respins publicarea." if final else
                       "Instagram nu a putut pregăti fișierul. Verifică formatul și accesul HTTPS public.",code=code)


def wait_ready(containers, token):
    pending = set(containers)
    for attempt in range(6):
        if attempt:
            time.sleep(60)
        for ident in list(pending):
            status = graph_result(httpx.get(api(ident),headers=bearer(token),
                params={"fields":"status_code"},timeout=15)).get("status_code")
            if status=="FINISHED":
                pending.remove(ident)
            elif status=="PUBLISHED":
                raise PublishError(UNCERTAIN, UNKNOWN)
            elif status!="IN_PROGRESS":
                raise PublishError("Instagram nu a procesat fișierul. Verifică formatul și adresa publică.")
        if not pending:
            return
    raise PublishError("Procesarea media Instagram nu s-a încheiat în 5 minute. Postarea nu a fost trimisă.")


def publish(account, post, media, token, before_send):
    if account.provider!="instagram" or not account.urn.startswith("instagram:") or not cfg.IG_URL:
        raise PublishError("Verifică integrarea Instagram și adresa publică.")
    ident = numeric(account.urn.split(":")[1])
    try:
        validate(post.body,media)
    except HTTPException as exc:
        raise PublishError(exc.detail)

    def create(**fields):
        response = httpx.post(api(ident+"/media"),headers=bearer(token),data=fields,timeout=45)
        return numeric(graph_result(response).get("id"))

    children = []
    for item in media:
        fields = {"image_url":media_url(post,item)} if item.kind=="image" else {
            "video_url":media_url(post,item),"media_type":"REELS","share_to_feed":"true"}
        if len(media)>1:
            fields["is_carousel_item"]="true"
        else:
            fields["caption"]=post.body
        children.append(create(**fields))
    wait_ready(children,token)
    container = children[0]
    if len(children)>1:
        container = create(media_type="CAROUSEL",children=",".join(children),caption=post.body)
        wait_ready([container],token)
    before_send()
    try:
        response = httpx.post(api(ident+"/media_publish"),headers=bearer(token),
                              data={"creation_id":container},timeout=45)
        media_id = numeric(graph_result(response,final=True).get("id"))
    except (httpx.HTTPError,ValueError):
        raise PublishError(UNCERTAIN,UNKNOWN)
    # A failed permalink lookup must never cause a successful publication to be retried.
    url = None
    try:
        info = httpx.get(api(media_id),headers=bearer(token),params={"fields":"permalink"},timeout=15)
        link = info.raise_for_status().json().get("permalink")
        if (isinstance(link,str) and urlsplit(link).netloc in ("instagram.com","www.instagram.com")
                and urlsplit(link).scheme=="https" and urlsplit(link).path.startswith(("/p/","/reel/","/tv/"))):
            url = link
    except (httpx.HTTPError,ValueError,AttributeError):
        pass
    return "instagram:media:"+media_id, response.status_code, url


def meta_request(signed_request):
    """Authenticate Meta before trusting any ID. Never accept a raw user id."""
    client, secret = settings()
    try:
        signature, data = signed_request.split(".",1)
        if not re.fullmatch(r"[a-zA-Z0-9_-]+={0,2}",data):
            raise ValueError()
        expected = hmac.digest(secret.encode(), data.encode("ascii"), "sha256")
        if not hmac.compare_digest(base64.urlsafe_b64encode(expected).decode().rstrip("="),signature.rstrip("=")):
            raise ValueError()
        payload = json.loads(base64.urlsafe_b64decode(data+"="*(-len(data)%4)))
        if payload["algorithm"]!="HMAC-SHA256" or str(payload.get("app_id",client))!=client:
            raise ValueError()
        issued = int(payload["issued_at"])
        if issued<=0 or issued>now()+300:
            raise ValueError()
        ident = numeric(payload["user_id"])
        return digest(f"ig-user:{client}:{ident}"),issued
    except (ValueError,TypeError,KeyError,OverflowError):
        raise HTTPException(403,"Semnătura Meta este invalidă.")


def revoke_grants(db, signed_request, erase):
    subject, issued = meta_request(signed_request)
    accounts = db.scalars(select(Account).where(Account.provider=="instagram",
        Account.instagram_subject==subject,Account.connected<=issued).with_for_update()).all()
    for a in accounts:
        a.credentials, a.revoked, a.photo, a.scope = None,True,None,None
        a.name = "Cont deconectat"
        match = (Post.workspace==a.workspace,Post.account==a.id,Post.platform=="instagram")
        db.execute(update(Post).where(*match,Post.status=="SCHEDULED").values(
            status=RECONNECT,error="Acces Instagram retras. Verifică și reprogramează.",revision=Post.revision+1))
        db.execute(delete(State).where(State.workspace==a.workspace,State.target==a.id))
        if erase:
            # Remove data returned by Meta. Draft text and original files were provided
            # by the workspace and are never downloaded from Instagram.
            a.urn, a.instagram_subject = "removed:"+a.id, None
            a.expires, a.connected = 0,0
            ids = select(Post.id).where(*match)
            for ev in db.scalars(select(Event).where(Event.workspace==a.workspace,
                                            Event.payload["id"].as_string().in_(ids))):
                ev.payload = {**ev.payload,"urn":None}
            db.execute(update(Post).where(*match).values(urn=None,url=None))
        db.add(Audit(workspace=a.workspace,target=a.id,
                     action="Date Instagram eliminate" if erase else "Acces Instagram retras"))
    db.commit()


@router.post("/auth/instagram/deauthorize",include_in_schema=False)
def deauthorize(db: DB, signed_request: str=Form(...,max_length=8192)):
    revoke_grants(db,signed_request,False)
    return {"success":True}


@router.post("/auth/instagram/delete",include_in_schema=False)
def delete_data(db: DB, signed_request: str=Form(...,max_length=8192)):
    revoke_grants(db,signed_request,True)
    receipt = secrets.token_hex(16)
    code = receipt + digest("ig-deleted:"+receipt)[:32]
    return {"confirmation_code":code, "url":cfg.IG_URL+"/api/instagram/deletion/"+code}


@router.get("/instagram/deletion/{code}",include_in_schema=False)
def deletion_status(code: str):
    if (not re.fullmatch(r"[a-f0-9]{64}",code) or
            not hmac.compare_digest(digest("ig-deleted:"+code[:32])[:32],code[32:])):
        raise HTTPException(404,"Confirmare invalidă.")
    return PlainTextResponse("Cerere procesată. Datele obținute de ESA prin Instagram pentru această autorizare au fost eliminate. "
        "Conținutul creat în ESA și postările de pe Instagram se gestionează separat.\n\n"
        "Request processed. Instagram data for this authorization has been removed from ESA. "
        "Workspace content and published Instagram posts are managed separately.\n\n"+code)
