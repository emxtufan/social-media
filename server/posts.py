from datetime import datetime
from typing import Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, AwareDatetime
from sqlalchemy import select, update
from .db import (Session, Post, Media, Attempt, Account, Audit, Hook, Event, uid, now, iso)
from .security import Ctx
from .media import describe
from . import linkedin as li
from . import instagram as ig, config as cfg

router = APIRouter(prefix="/api/v1/posts")
EDITABLE = ("DRAFT","CANCELLED","FAILED",li.RECONNECT)
BUSY = "PROCESSING"
Platform = Literal["linkedin","instagram"]

def network(p):
    return "Instagram" if p.platform=="instagram" else "LinkedIn"

def serialize(db,p,items=None):
    if items is None:
        items = {m.id:m for m in db.scalars(select(Media).where(Media.workspace==p.workspace,Media.id.in_(p.media)))}
    return dict(id=p.id,body=p.body,status=p.status,account=p.account,platform=p.platform,created=iso(p.created),
        updated=iso(p.updated),published=iso(p.published),scheduled=iso(p.scheduled),revision=p.revision,
        generated=p.generated,urn=p.urn,external_id=p.urn.split(":")[-1] if p.urn else None,
        url=p.url,error=p.error,media=[describe(items[i]) for i in p.media if i in items])

def emit(db,p):
    for hook in db.scalars(select(Hook).where(Hook.workspace==p.workspace)):
        db.add(Event(workspace=p.workspace,hook=hook.id,payload=dict(id=p.id,status=p.status,platform=p.platform,
            revision=p.revision,at=iso(now()),urn=p.urn)))

@router.get("")
def posts(ctx:Ctx):
    ctx.need()
    rows = ctx.db.scalars(select(Post).where(Post.workspace==ctx.ws,Post.deleted.is_(False))
        .order_by(Post.updated.desc(),Post.id)).all()
    ids = {i for p in rows for i in p.media}
    items = {m.id:m for m in ctx.db.scalars(select(Media).where(Media.workspace==ctx.ws,Media.id.in_(ids)))}
    return [serialize(ctx.db,p,items) for p in rows]

@router.get("/{id}")
def post(id:str,ctx:Ctx):
    return serialize(ctx.db,ctx.need().get(Post,id))

@router.get("/{id}/attempts")
def attempts(id:str,ctx:Ctx):
    ctx.need().get(Post,id)
    return [dict(start=iso(a.started),end=iso(a.finished),status=a.status,code=a.code,detail=a.detail)
        for a in ctx.db.scalars(select(Attempt).where(Attempt.workspace==ctx.ws,Attempt.post==id)
            .order_by(Attempt.started.desc()))]

class Content(BaseModel):
    body:str = Field(default="",max_length=3000)
    account:str|None = None
    platform:Platform = "linkedin"
    media:list[str] = Field(default_factory=list,max_length=20)

class Edit(Content):
    revision:int = Field(ge=1)

class Revision(BaseModel):
    revision:int = Field(ge=1)

class Send(Revision):
    content:Content|None=None

class Schedule(Send):
    when:AwareDatetime

def validate(ctx,data,required=False):
    if data.account:
        a = ctx.get(Account,data.account)
        if a.provider not in ("linkedin","instagram"):
            raise HTTPException(400,"Rețea indisponibilă.")
        if data.platform!=a.provider:
            if not isinstance(data,Content) or "platform" in data.model_fields_set:
                raise HTTPException(400,"Contul ales nu corespunde rețelei postării.")
            data.platform=a.provider
        if required and (not a.credentials or a.revoked or (a.expires<=now() and
                li.unseal(a.credentials).get("refresh_until",0)<=now())):
            raise HTTPException(409,"Reconectează contul "+network(data)+" înainte de publicare.")
    elif required:
        raise HTTPException(400,"Selectează un cont pentru publicare.")
    if required and not data.body.strip() and not data.media:
        raise HTTPException(400,"Scrie un text sau adaugă un fișier.")
    media = [ctx.get(Media,i) for i in data.media]
    if len(set(data.media))!=len(media) or (len(media)>1 and any(m.kind!="image" for m in media)):
        raise HTTPException(400,"Poți atașa până la 20 de imagini, un singur video sau un singur PDF.")
    if required and data.platform=="instagram":
        if cfg.instagram_configuration()[1]!="ready":
            raise HTTPException(503,"Verifică configurarea Instagram pe server.")
        ig.validate(data.body,media)

def create(ctx, data, generated=False):
    validate(ctx,data)
    p = Post(workspace=ctx.ws,author=ctx.user.id,generated=generated,**data.model_dump())
    ctx.db.add(p)
    ctx.db.flush()
    emit(ctx.db,p)
    ctx.audit("Draft generat" if generated else "Draft creat",p.id)
    ctx.db.commit()
    return serialize(ctx.db,p)

@router.post("",status_code=201)
def add(data:Content,ctx:Ctx):
    return create(ctx.need("write"),data)

def change(ctx,p,rev,allowed,action,**values):
    if p.status not in allowed:
        raise HTTPException(409,"Acțiune indisponibilă în starea curentă.")
    res = ctx.db.execute(update(Post).where(Post.id==p.id,Post.workspace==ctx.ws,Post.deleted.is_(False),
        Post.revision==rev,Post.status==p.status).values(revision=rev+1,updated=now(),**values))
    if not res.rowcount:
        raise HTTPException(409,"Postarea s-a modificat deja. Reîncarcă pagina.")
    ctx.db.refresh(p)
    ctx.audit(action,p.id)
    if "status" in values:
        emit(ctx.db,p)
    ctx.db.commit()
    return serialize(ctx.db,p)

@router.patch("/{id}")
def edit(id:str,data:Edit,ctx:Ctx):
    p = ctx.need("write").get(Post,id)
    scheduled = p.status=="SCHEDULED"
    if scheduled:
        ctx.need("publish")
    # Partial edits preserve unspecified fields.
    merged = Content(**{k:getattr(data,k) if k in data.model_fields_set else getattr(p,k) for k in Content.model_fields})
    if merged.account and "account" in data.model_fields_set and "platform" not in data.model_fields_set:
        merged.platform=ctx.get(Account,merged.account).provider
    validate(ctx,merged,scheduled)
    return change(ctx,p,data.revision,EDITABLE+("SCHEDULED",),"Postare modificată",
        status="SCHEDULED" if scheduled else "DRAFT",scheduled=p.scheduled if scheduled else None,
        error=None,**merged.model_dump())

@router.delete("/{id}")
def remove(id:str,revision:int,ctx:Ctx):
    p = ctx.need("write").get(Post,id)
    change(ctx,p,revision,EDITABLE,"Draft șters",deleted=True,body="",media=[])

@router.post("/{id}/duplicate")
def duplicate(id:str,ctx:Ctx):
    p = ctx.need("write").get(Post,id)
    return create(ctx,Content(body=p.body,account=p.account,media=p.media,platform=p.platform))

@router.post("/{id}/schedule")
def schedule(id:str,data:Schedule,ctx:Ctx):
    p = ctx.need("publish").get(Post,id)
    if data.content:
        ctx.need("write")
    validate(ctx,data.content or p,True)
    stamp = int(data.when.timestamp())
    if stamp<=now():
        raise HTTPException(400,"Alege o dată și o oră în viitor.")
    return change(ctx,p,data.revision,EDITABLE+("SCHEDULED",),"Programare confirmată",
                  status="SCHEDULED",scheduled=stamp,error=None,**(data.content.model_dump() if data.content else {}))

@router.post("/{id}/cancel")
def cancel(id:str,data:Revision,ctx:Ctx):
    p = ctx.need("publish").get(Post,id)
    return change(ctx,p,data.revision,("SCHEDULED",),"Programare anulată",status="CANCELLED",scheduled=None)

@router.post("/{id}/publish")
def publish(id:str,data:Send,ctx:Ctx):
    p = ctx.need("publish").get(Post,id)
    if data.content:
        ctx.need("write")
    validate(ctx,data.content or p,True)
    if not claim(ctx.db,p,data.revision,False,ctx.user.id,data.content):
        raise HTTPException(409,"Postarea este deja preluată sau modificată.")
    return serialize(ctx.db,p)

def claim(db,p,revision,scheduled=True,user=None,content=None):
    # Compare and swap is shared by HTTP and workers, even on SQLite.
    ticket = uid()
    condition = (Post.status=="SCHEDULED") & (Post.scheduled<=now()) if scheduled else Post.status.in_(EDITABLE+("SCHEDULED",))
    result = db.execute(update(Post).where(Post.id==p.id,Post.workspace==p.workspace,
        Post.deleted.is_(False),Post.revision==revision,condition).values(status=BUSY,
        updated=now(),claim=ticket,revision=revision+1,error=None,**(content.model_dump() if content else {})))
    if not result.rowcount:
        db.rollback()
        return False
    db.refresh(p)
    db.add(Attempt(id=ticket,workspace=p.workspace,post=p.id,account=p.account,status=BUSY))
    db.add(Audit(workspace=p.workspace,user=user,action="Trimitere "+network(p),target=p.id))
    db.commit()
    return True

def finish(db,p,attempt,status,message=None,code=None,urn=None,url=None):
    values = dict(status=status,updated=now(),claim=None,revision=Post.revision+1,error=message)
    if status=="PUBLISHED":
        if p.platform=="instagram":
            # A signed deletion can arrive while media_publish is in flight.
            identity = db.scalar(select(Account.urn).where(Account.id==p.account,
                Account.workspace==p.workspace).with_for_update())
            if not identity or not identity.startswith("instagram:"):
                urn, url = None, None
        values.update(urn=urn,url=url if p.platform=="instagram" else "https://www.linkedin.com/feed/update/"+urn+"/",published=now())
    updated = db.execute(update(Post).where(Post.id==p.id,Post.status==BUSY,
        Post.claim==attempt.id).values(**values))
    if updated.rowcount:
        attempt.status,attempt.detail,attempt.code,attempt.finished = status,message,code,now()
        db.refresh(p)
        emit(db,p)
        db.add(Audit(workspace=p.workspace,action=network(p)+" · "+status,target=p.id))
        db.commit()

def deliver(db,p):
    attempt = db.get(Attempt,p.claim)
    a = db.scalar(select(Account).where(Account.id==p.account,Account.workspace==p.workspace).with_for_update())
    sending = False
    grant = None
    def before_send():
        nonlocal sending
        db.expire_all()
        if (p.status!=BUSY or p.claim!=attempt.id or not a.credentials or a.revoked or a.expires<=now()
                or a.credentials!=grant or p.account!=a.id or a.provider!=p.platform):
            raise li.PublishError("Autorizare modificată înainte de trimitere. Verifică destinația.")
        db.commit()
        sending = True
    try:
        if not a or a.provider!=p.platform or a.provider not in ("instagram","linkedin"):
            raise li.PublishError("Contul nu corespunde rețelei postării.")
        adapter = ig if p.platform=="instagram" else li
        token = adapter.authorize(db,a)
        grant = a.credentials
        items = {m.id:m for m in db.scalars(select(Media).where(Media.workspace==p.workspace,Media.id.in_(p.media)))}
        db.commit()
        ordered = [items[i] for i in p.media]
        url=None
        if adapter is ig:
            urn,code,url = ig.publish(a,p,ordered,token,before_send)
        else:
            urn,code = li.publish(a,p.body,ordered,token,before_send)
    except li.PublishError as e:
        if e.status==li.RECONNECT and a:
            db.execute(update(Account).where(Account.id==a.id,Account.credentials==(grant or a.credentials)).values(revoked=True))
        finish(db,p,attempt,e.status,str(e),e.code)
    except Exception:
        finish(db,p,attempt,li.UNKNOWN if sending else "FAILED",
               "Verifică rezultatul pe "+network(p)+"." if sending else "Pregătirea postării a eșuat. Verifică fișierele și conexiunea.")
    else:
        finish(db,p,attempt,"PUBLISHED",code=code,urn=urn,url=url)

def work_post(platform=None):
    with Session() as db:
        destination = Post.platform==platform if platform else True
        # A separate atomic transition prevents two workers from sending the same claim.
        stale = db.scalar(select(Post).where(destination,Post.status==BUSY,Post.updated<now()-3600))
        if stale:
            finish(db,stale,db.get(Attempt,stale.claim),li.UNKNOWN,"Proces întrerupt. Verifică pe "+network(stale)+".")
        p = db.scalar(select(Post).where(destination,Post.status=="SCHEDULED",Post.scheduled<=now()).order_by(Post.scheduled))
        if p:
            claim(db,p,p.revision)
        row = db.execute(select(Post,Attempt).join(Attempt,Post.claim==Attempt.id).where(
            destination,Post.status==BUSY,Attempt.status==BUSY,Attempt.detail.is_(None)).order_by(Attempt.started).limit(1)).first()
        if not row:
            return False
        p,a = row
        won = db.execute(update(Attempt).where(Attempt.id==a.id,Attempt.status==BUSY,
            Attempt.detail.is_(None)).values(detail="Trimitere în curs"))
        db.commit()
        if won.rowcount:
            db.refresh(p)
            if p.status==BUSY and p.claim==a.id:
                deliver(db,p)
        return True
