import time
import logging
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError
from starlette.middleware.trustedhost import TrustedHostMiddleware
from urllib.parse import urlsplit
from . import config as cfg, auth, linkedin, instagram, posts, automation, media

for name in ("httpx","httpcore","uvicorn.access","pypdf","sqlalchemy.engine"):
    logging.getLogger(name).setLevel(logging.CRITICAL)

app = FastAPI(title="ESA Social Manager",version="1.0",docs_url="/api/docs",
    openapi_url="/api/openapi.json",redoc_url=None,
    description="REST API pentru spațiul activ. Folosește o cheie ESA Bearer cu permisiunile operației. "
    "Modificările necesită revision. Publicarea este asincronă. Verifică statusul prin GET.")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=[urlsplit(cfg.URL).hostname]+(
    [urlsplit(cfg.IG_URL).hostname] if cfg.IG_URL else [])+(
    [] if cfg.PROD else ["localhost","127.0.0.1","testserver"]))

limits = {}
cache = None
if cfg.REDIS:
    import redis
    cache = redis.Redis.from_url(cfg.REDIS,socket_timeout=2)

def limited(key,threshold):
    minute = int(time.time()/60)
    if cache:
        redis_key = f"esa:{minute}:{key}"
        count,_ = cache.pipeline().incr(redis_key).expire(redis_key,90).execute()
    else:
        if minute not in limits:
            limits.clear()
            limits[minute] = {}
        bucket=limits[minute]
        count=bucket[key]=bucket.get(key,0)+1
    return count>threshold

@app.middleware("http")
async def protect(req:Request,next_call):
    path = req.url.path
    # Keep the application and its administrative API off the public media host.
    meta_event = path in ("/api/auth/instagram/deauthorize","/api/auth/instagram/delete") and req.method=="POST"
    if cfg.IG_URL and req.url.hostname==urlsplit(cfg.IG_URL).hostname!=urlsplit(cfg.URL).hostname:
        public_read = req.method in ("GET","HEAD") and (path==cfg.IG_CALLBACK_PATH
                        or path.startswith(("/api/instagram/media/","/api/instagram/deletion/")))
        if not (public_read or meta_event):
            return JSONResponse({"detail":"Indisponibil."},404)
    if path.startswith("/api/"):
        origin = req.headers.get("origin")
        if req.method not in ("GET","HEAD"):
            if origin and origin!=cfg.URL and not meta_event:
                return JSONResponse({"detail":"Origine neacceptată. Folosește adresa oficială a aplicației."},403)
            if path in ("/api/auth/login","/api/auth/register") and req.headers.get("x-esa")!="1":
                return JSONResponse({"detail":"Cerere invalidă."},403)
            maximum = 501000000 if path=="/api/v1/media/upload" else 16384 if meta_event else 65536
            n = req.headers.get("content-length","0")
            if not n.isdecimal() or int(n)>maximum or req.headers.get("transfer-encoding"):
                return JSONResponse({"detail":"Cerere prea mare sau dimensiune necunoscută."},413)
        host = req.client.host if req.client else "local"
        login = path in ("/api/auth/login","/api/auth/register")
        ai = path=="/api/v1/generate"
        if limited((host,login,ai),12 if login else 8 if ai else 480):
            return JSONResponse({"detail":"Prea multe cereri. Încearcă din nou peste un minut."},429)
    response = await next_call(req)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["Referrer-Policy"]="no-referrer"
    if path.startswith("/api/"):
        response.headers["Cache-Control"]="no-store"
    if not path.startswith("/api/"):
        response.headers["Content-Security-Policy"]=("default-src 'self'; img-src 'self' https://*.licdn.com data: blob:; "
            "style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
    return response

@app.exception_handler(IntegrityError)
async def conflict(req,exc):
    return JSONResponse({"detail":"Înregistrarea există deja sau a fost modificată."},409)

@app.exception_handler(RequestValidationError)
async def invalid(req,exc):
    return JSONResponse({"detail":"Verifică datele introduse și câmpurile obligatorii."},422)

@app.get("/api/health")
def health():
    info = {"ok":True,"app":"esa-social"}
    if not cfg.PROD:
        info["linkedin_configured"] = cfg.linkedin_configuration()[1]=="ready"
        info["linkedin_pages_configured"] = cfg.linkedin_configuration(True)[1]=="ready"
        info["instagram_configured"] = cfg.instagram_configuration()[1]=="ready"
    return info

for module in (auth,linkedin,instagram,posts,media,automation):
    app.include_router(module.router)

if (cfg.ROOT/"dist").is_dir():
    app.mount("/",StaticFiles(directory=cfg.ROOT/"dist",html=True),name="web")
