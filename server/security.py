import hashlib
import hmac
import secrets
from typing import Annotated
from fastapi import Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from .config import KEY, PROD
from .db import Session, Login, User, Member, Key, Audit, now

COOKIE = "__Host-esa" if PROD else "esa"
AUTH = HTTPBearer(auto_error=False)
SCOPES = {"read", "write", "publish", "generate"}
ADMIN = {"Owner", "Admin"}

def digest(text):
    return hmac.new(KEY, text.encode(), hashlib.sha256).hexdigest()

def password(value, salt=None):
    salt = salt or secrets.token_hex(16)
    hashed = hashlib.scrypt(value.encode(), salt=salt.encode(), n=2**16, r=8, p=2, maxmem=128*1024**2)
    return salt + "." + hashed.hex()

def start_session(db, response: Response, user, workspace):
    token = secrets.token_urlsafe(40)
    ttl = 14 * 86400
    session = Login(id=digest(token), user=user, workspace=workspace, expires=now()+ttl)
    db.add(session)
    response.set_cookie(COOKIE, token, max_age=ttl, httponly=True, secure=PROD, samesite="lax")
    return session

def session_for(db, request):
    login = db.get(Login, digest(request.cookies.get(COOKIE, "")))
    if not login or login.expires <= now():
        raise HTTPException(401, "Autentifică-te din nou.")
    return login

def database():
    with Session() as db:
        yield db

DB = Annotated[Session, Depends(database)]

class Context:
    def __init__(self, db: DB, request: Request,
                 auth: Annotated[HTTPAuthorizationCredentials | None, Depends(AUTH)]):
        self.db = db
        self.login = self.key = None
        if auth:
            key = db.scalar(select(Key).where(Key.digest == digest(auth.credentials), Key.expires > now()))
            if not key:
                raise HTTPException(401, "Cheie invalidă sau expirată.")
            self.key = key
            key.used = now()
            db.commit()
            self.ws, user = key.workspace, key.user
        else:
            self.login = login = session_for(db, request)
            if request.method not in {"GET", "HEAD"} and not hmac.compare_digest(
                    request.headers.get("x-csrf-token", ""), digest("csrf:" + login.id)):
                raise HTTPException(403, "Reîncarcă pagina înainte de a continua.")
            self.ws, user = login.workspace, login.user
        if request.headers.get("x-workspace", self.ws) != self.ws:
            raise HTTPException(409, "Spațiul activ s-a schimbat. Reîncarcă pagina.")
        self.user = db.get(User, user)
        self.role = db.scalar(select(Member.role).where(Member.workspace == self.ws, Member.user == user))
        if not self.role:
            raise HTTPException(403, "Acces retras.")

    def need(self, scope="read"):
        if scope == "admin":
            allowed = self.role in ADMIN and self.login
        elif scope == "session":
            allowed = self.login
        else:
            allowed = (scope == "read" or self.role != "Viewer") and (
                not self.key or scope in self.key.scopes)
        if not allowed:
            raise HTTPException(403, "Nu ai permisiunea necesară.")
        return self

    def get(self, cls, ident):
        obj = self.db.scalar(select(cls).where(cls.id == ident, cls.workspace == self.ws))
        if not obj or getattr(obj, "deleted", False):
            raise HTTPException(404, "Înregistrarea nu există în acest spațiu.")
        return obj

    def audit(self, action, target=None):
        self.db.add(Audit(workspace=self.ws, user=self.user.id, action=action, target=target))

Ctx = Annotated[Context, Depends(Context)]
