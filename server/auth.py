import hmac
import secrets
from typing import Literal
from fastapi import APIRouter, HTTPException, Response, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, delete
from . import config as cfg
from .db import (User, Workspace, Member, Audit, Key, Login, State, Automation, now, iso)
from .security import DB, Ctx, ADMIN, COOKIE, SCOPES, digest, password, start_session

router = APIRouter(prefix="/api")
class Credentials(BaseModel):
    email: str = Field(max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: str = Field(min_length=10, max_length=256)

class Signup(Credentials):
    name: str = Field(min_length=1, max_length=80)
    workspace: str = Field(min_length=1, max_length=80)

def create_workspace(db, user, name):
    if not name.strip():
        raise HTTPException(400, "Introdu numele spațiului.")
    workspace = Workspace(name=name.strip())
    db.add(workspace)
    db.flush()
    db.add(Member(workspace=workspace.id, user=user, role="Owner"))
    db.add(Audit(workspace=workspace.id, user=user, action="Spațiu creat"))
    return workspace.id

def open_session(db, user, ws, response, request):
    old_id = digest(request.cookies.get(COOKIE, ""))
    db.execute(delete(Login).where((Login.id == old_id) | (Login.expires <= now())))
    db.execute(delete(State).where(State.expires <= now()))
    start_session(db, response, user, ws)
    db.add(Audit(workspace=ws, user=user, action="Autentificare"))
    db.commit()
    return {"ok": True}

@router.post("/auth/register", status_code=201)
def register(data: Signup, db: DB, response: Response, request: Request):
    if not data.name.strip():
        raise HTTPException(400, "Completează numele.")
    user = User(name=data.name.strip(), email=data.email.lower(), password=password(data.password))
    db.add(user)
    db.flush()
    return open_session(db, user.id, create_workspace(db, user.id, data.workspace), response, request)

@router.post("/auth/login")
def login(data: Credentials, db: DB, response: Response, request: Request):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    result = password(data.password, user.password.split(".")[0] if user else None)
    if not user or not hmac.compare_digest(result, user.password):
        raise HTTPException(401, "Email sau parolă incorectă.")
    ws = db.scalar(
        select(Member.workspace).where(Member.user == user.id).order_by((Member.role == "Owner").desc()))
    return open_session(db, user.id, ws, response, request)

@router.post("/auth/logout")
def logout(ctx: Ctx, response: Response):
    ctx.need("session")
    ctx.db.delete(ctx.login)
    ctx.db.commit()
    response.delete_cookie(COOKIE, secure=cfg.PROD, httponly=True)

@router.get("/me")
def me(ctx: Ctx):
    ctx.need("session")
    _, state = cfg.linkedin_configuration()
    _, org_state = cfg.linkedin_configuration(True)
    _, ig_state = cfg.instagram_configuration()
    rows = ctx.db.execute(select(Workspace, Member.role).join(Member).where(Member.user == ctx.user.id))
    return dict(id=ctx.user.id, name=ctx.user.name, email=ctx.user.email, role=ctx.role,
                workspace=ctx.ws, workspaces=[dict(id=w.id, name=w.name, role=r) for w,r in rows],
                csrf=digest("csrf:"+ctx.login.id), linkedin=state=="ready", org=org_state=="ready",
                org_notice=cfg.linkedin_message(org_state, True) if org_state!="ready" and ctx.role in ADMIN else None,
                linkedin_callback=cfg.CALLBACK if ctx.role in ADMIN else None,
                instagram=ig_state=="ready",
                instagram_callback=cfg.IG_CALLBACK if ctx.role in ADMIN else None,
                instagram_notice=cfg.instagram_message(ig_state) if ig_state!="ready" and ctx.role in ADMIN else None,
                local_setup=not cfg.PROD,
                linkedin_notice=cfg.linkedin_message(state) if state!="ready" and ctx.role in ADMIN else None,
                timezone=str(cfg.TZ), model=cfg.MODEL if cfg.LLM else None, hooks=bool(cfg.env("WEBHOOK_HOSTS")))

class NewWorkspace(BaseModel):
    name: str = Field(min_length=1, max_length=80)

@router.post("/workspaces")
def workspace(data: NewWorkspace, ctx: Ctx):
    ctx.need("session")
    ctx.login.workspace = create_workspace(ctx.db, ctx.user.id, data.name)
    ctx.db.commit()

@router.post("/workspaces/{id}/switch")
def switch(id: str, ctx: Ctx):
    ctx.need("session")
    if not ctx.db.scalar(select(Member).where(Member.workspace == id, Member.user == ctx.user.id)):
        raise HTTPException(403, "Nu ai acces la acest spațiu.")
    ctx.login.workspace = id
    ctx.db.commit()

@router.get("/members")
def members(ctx: Ctx):
    ctx.need("admin")
    return [dict(id=m.id, name=u.name, email=u.email, role=m.role)
            for m,u in ctx.db.execute(select(Member,User).join(User).where(Member.workspace == ctx.ws))]

class Team(BaseModel):
    email: str = Field(max_length=254)
    role: Literal["Admin","Editor","Viewer"]

@router.post("/members")
def add_member(data: Team, ctx: Ctx):
    ctx.need("admin")
    target = ctx.db.scalar(select(User).where(User.email == data.email.strip().lower()))
    if not target:
        raise HTTPException(404, "Persoana trebuie să își creeze mai întâi un cont ESA.")
    if data.role == "Admin" and ctx.role != "Owner":
        raise HTTPException(403, "Doar proprietarul poate adăuga administratori.")
    ctx.db.add(Member(user=target.id, workspace=ctx.ws, role=data.role))
    ctx.audit("Membru adăugat · "+data.role, target.id)
    ctx.db.commit()

@router.delete("/members/{id}")
def remove_member(id: str, ctx: Ctx):
    target = ctx.need("admin").get(Member, id)
    if target.role == "Owner" or (target.role == "Admin" and ctx.role != "Owner"):
        raise HTTPException(403, "Acest membru este protejat.")
    db = ctx.db
    for cls in (Login, State, Key, Automation):
        db.execute(delete(cls).where(cls.user == target.user, cls.workspace == ctx.ws))
    ctx.audit("Acces retras", target.user)
    db.delete(target)
    db.commit()

@router.get("/audit")
def audit(ctx: Ctx):
    ctx.need("admin")
    rows = ctx.db.execute(select(Audit, User.name).outerjoin(User).where(
        Audit.workspace == ctx.ws).order_by(Audit.created.desc()).limit(40))
    return [dict(action=a.action, time=iso(a.created), name=n or "Sistem") for a,n in rows]

class NewKey(NewWorkspace):
    scopes: list[Literal["read","write","publish","generate"]] = Field(min_length=1)
    days: int = Field(ge=1, le=365)

@router.get("/v1/api-keys")
def keys(ctx: Ctx):
    ctx.need("admin")
    return [dict(id=k.id, name=k.name, scopes=k.scopes, expires=iso(k.expires), used=iso(k.used))
            for k in ctx.db.scalars(select(Key).where(Key.workspace == ctx.ws))]

@router.post("/v1/api-keys")
def create_key(data: NewKey, ctx: Ctx):
    ctx.need("admin")
    raw = "esa_" + secrets.token_urlsafe(36)
    ctx.db.add(Key(workspace=ctx.ws, user=ctx.user.id, name=data.name, scopes=data.scopes,
                   expires=now()+data.days*86400, digest=digest(raw)))
    ctx.audit("Cheie API creată")
    ctx.db.commit()
    return {"key": raw}

@router.delete("/v1/api-keys/{id}")
def revoke(id: str, ctx: Ctx):
    ctx.db.delete(ctx.need("admin").get(Key,id))
    ctx.audit("Cheie API revocată", id)
    ctx.db.commit()
