"""Official OAuth, organization discovery, uploads and single-attempt publishing."""
import json
import re
import secrets
import time
from urllib.parse import urlencode, urlsplit, quote
import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import select, delete, update
from . import config as cfg
from .db import Account, State, Post, now, iso, uid, Member, Audit
from .security import Ctx, DB, digest, session_for, ADMIN

router = APIRouter(prefix="/api")
API = "https://api.linkedin.com"
AUTH = "https://www.linkedin.com/oauth/v2/"
PERSON = "openid profile w_member_social"
ORG = "rw_organization_admin w_organization_social"
RECONNECT = "REQUIRES_RECONNECTION"
UNKNOWN = "UNKNOWN_RESULT"

class MissingScope(ValueError):
    pass

def seal(value):
    return cfg.CIPHER.encrypt(json.dumps(value).encode()).decode()

def unseal(value):
    return json.loads(cfg.CIPHER.decrypt(value.encode()))

def headers(token, rest=True):
    return {"Authorization": "Bearer " + token, "X-Restli-Protocol-Version": "2.0.0",
            **({"LinkedIn-Version": cfg.VERSION} if rest else {})}

def tokens(grant, org, previous=None):
    client, secret = cfg.linkedin_keys(org)
    if not client or not secret:
        raise ValueError("configuration")
    data = httpx.post(AUTH + "accessToken", data=dict(
        client_id=client, client_secret=secret, **grant), timeout=20).raise_for_status().json()
    expected = ORG if org else PERSON
    scope = (data.get("scope") or expected).replace(",", " ")
    if not set(expected.split()) <= set(scope.split()):
        raise MissingScope("scope")
    if not data["access_token"]:
        raise ValueError("access_token")
    result = dict(access=data["access_token"], expires=now()+int(data["expires_in"]), scope=scope)
    if data.get("refresh_token"):
        result.update(refresh=data["refresh_token"],
                      refresh_until=now()+int(data.get("refresh_token_expires_in",0)))
    elif previous:
        result.update(refresh=previous["refresh"], refresh_until=previous["refresh_until"])
    return result

def organizations(token):
    path = ("/rest/organizationAuthorizations?bq=authorizationActionsAndImpersonator"
            "&authorizationActions=List((authorizationAction:(organizationContentAuthorizationAction:"
            "(actionType:ORGANIC_SHARE_CREATE))))")
    h = headers(token)
    grants = httpx.get(API+path, headers=h, timeout=20).raise_for_status().json()
    pages = {}
    for group in grants["elements"]:
        for row in group.get("elements", []):
            urn = row["organization"]
            if "com.linkedin.organization.Approved" not in row["status"] or not re.fullmatch(r"urn:li:organization:\d+",urn):
                continue
            org = httpx.get(API+"/rest/organizations/"+urn.split(":")[-1],headers=h,timeout=10)
            pages[urn] = org.json().get("localizedName",urn) if org.is_success else urn
    return pages

class Connect(BaseModel):
    org: bool = False
    account: str | None = None

@router.post("/auth/linkedin/start")
def start(data: Connect, ctx: Ctx):
    ctx.need("admin")
    if data.org and not cfg.ORG:
        raise HTTPException(403,cfg.linkedin_message("disabled", True))
    if data.account:
        target=ctx.get(Account,data.account)
        if target.provider!="linkedin" or target.org != data.org:
            raise HTTPException(400,"Tip de cont incorect.")
    (client, secret), state = cfg.linkedin_configuration(data.org)
    if not client or not secret:
        raise HTTPException(503,cfg.linkedin_message(state, data.org))
    raw = secrets.token_urlsafe(40)
    ctx.db.execute(delete(State).where(State.expires <= now()))
    ctx.db.add(State(id=digest(raw), user=ctx.user.id, workspace=ctx.ws, session=ctx.login.id,
                     expires=now()+600, org=data.org, target=data.account))
    ctx.db.commit()
    return {"url": AUTH + "authorization?" + urlencode(dict(response_type="code",client_id=client,
            redirect_uri=cfg.CALLBACK,scope=ORG if data.org else PERSON,state=raw))}

def save(db, st, urn, name, photo, token):
    if not urn.startswith("urn:li:organization:" if st.org else "urn:li:person:"):
        raise ValueError("wrong author type")
    account = db.scalar(select(Account).where(Account.workspace==st.workspace,Account.provider=="linkedin",Account.urn==urn))
    if (account and account.org != st.org) or (st.target and (not account or account.id != st.target)):
        raise ValueError("wrong account")
    if not account:
        account = Account(id=uid(),workspace=st.workspace,urn=urn,org=st.org)
        db.add(account)
    account.name, account.photo, account.revoked = name, photo, False
    account.connected, account.expires, account.scope = now(),token["expires"],token["scope"]
    account.credentials = seal(token)
    db.add(Audit(workspace=st.workspace,user=st.user,action="LinkedIn conectat",target=account.id))

def back(result):
    return RedirectResponse(cfg.URL + "/#/accounts?result=" + result,303)

@router.get("/auth/linkedin/callback")
def callback(db: DB, request: Request, state: str="", code: str="", error: str=""):
    try:
        login = session_for(db, request)
    except HTTPException:
        return back("invalid")
    # Consume atomically, before contacting the provider. A replay cannot exchange a second code.
    st = db.scalar(delete(State).where(State.id==digest(state),State.session==login.id,
        State.user==login.user,State.workspace==login.workspace,State.expires>now(),
        State.pending.is_(None)).returning(State))
    db.commit()
    if not st or db.scalar(select(Member.role).where(Member.user==login.user,
            Member.workspace==login.workspace)) not in ADMIN:
        return back("invalid")
    if error or not code:
        if error in ("user_cancelled_login","user_cancelled_authorize","access_denied"):
            return back("denied")
        if st.org and error in ("unauthorized_scope_error", "invalid_scope", "insufficient_scope"):
            return back("page_scope")
        return back("page_error" if st.org else "error")
    try:
        token = tokens(dict(grant_type="authorization_code",code=code,redirect_uri=cfg.CALLBACK),st.org)
        if st.org:
            pages = organizations(token["access"])
            if st.target:
                account = db.get(Account, st.target)
                pages = {k:v for k,v in pages.items() if account and k == account.urn}
            if not pages:
                return back("empty")
            db.execute(delete(State).where(State.session==login.id,State.pending.is_not(None)))
            db.add(State(id=digest(secrets.token_hex(32)),workspace=st.workspace,user=st.user,
                         session=login.id,org=True,expires=now()+600,target=st.target,
                         pending=seal(dict(pages=pages,token=token))))
            db.commit()
            return back("pages")
        info = httpx.get(API+"/v2/userinfo", headers={"Authorization":"Bearer "+token["access"]},
                         timeout=15).raise_for_status().json()
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", info["sub"]):
            raise ValueError("sub")
        photo = info.get("picture") or ""
        if urlsplit(photo).scheme!="https" or not (urlsplit(photo).hostname or "").endswith(".licdn.com"):
            photo = None
        save(db,st,"urn:li:person:"+info["sub"],info.get("name") or info.get("given_name") or "LinkedIn",photo,token)
        db.commit()
        return back("ok")
    except MissingScope:
        return back("page_scope" if st.org else "error")
    except (httpx.HTTPError,ValueError,TypeError,KeyError):
        return back("page_error" if st.org else "error")

def pending(ctx):
    ctx.need("admin")
    return (State.workspace==ctx.ws,State.user==ctx.user.id,State.session==ctx.login.id,
            State.expires>now(),State.pending.is_not(None))

@router.get("/auth/linkedin/pages")
def pages(ctx: Ctx):
    st = ctx.db.scalar(select(State).where(*pending(ctx)))
    return unseal(st.pending)["pages"] if st else {}

@router.post("/auth/linkedin/pages")
def select_pages(urns: list[str], ctx: Ctx):
    st = ctx.db.scalar(delete(State).where(*pending(ctx)).returning(State))
    if not st:
        raise HTTPException(400,"Reia conectarea.")
    data = unseal(st.pending)
    if not urns or not set(urns) <= data["pages"].keys():
        raise HTTPException(403,"Pagină neautorizată.")
    for urn in set(urns):
        save(ctx.db,st,urn,data["pages"][urn],None,data["token"])
    ctx.db.commit()

@router.get("/v1/accounts")
def accounts(ctx: Ctx):
    ctx.need()
    return [dict(id=a.id,name=a.name,photo=a.photo,org=a.org,provider=a.provider,
        connected=iso(a.connected),expires=iso(a.expires),scope=a.scope,
        active=bool(not a.revoked and a.expires>now()))
        for a in ctx.db.scalars(select(Account).where(Account.workspace==ctx.ws,Account.credentials.is_not(None)))]

@router.delete("/v1/accounts/{id}")
def disconnect(id: str, ctx: Ctx):
    a = ctx.need("admin").get(Account,id)
    a.credentials, a.revoked, a.name, a.photo, a.scope = None,True,"Cont deconectat",None,None
    ctx.db.execute(update(Post).where(Post.workspace==ctx.ws,Post.account==id,Post.status=="SCHEDULED")
        .values(status=RECONNECT,error="Cont deconectat. Verifică și reprogramează.",revision=Post.revision+1))
    ctx.db.execute(delete(State).where(State.workspace==ctx.ws))
    ctx.audit("Instagram deconectat" if a.provider=="instagram" else "LinkedIn deconectat",id)
    ctx.db.commit()

class PublishError(Exception):
    def __init__(self, message, status="FAILED", code=None):
        super().__init__(message)
        self.status, self.code = status, code

def authorize(db, account):
    if not account or not account.credentials or account.revoked:
        raise PublishError("Reconectează contul LinkedIn.",RECONNECT)
    data = unseal(account.credentials)
    if account.expires <= now()+30:
        if not data.get("refresh") or data["refresh_until"] <= now():
            raise PublishError("Autorizare expirată. Reconectează contul.",RECONNECT)
        try:
            data = tokens(dict(grant_type="refresh_token",refresh_token=data["refresh"]),account.org,data)
        except (httpx.HTTPError,KeyError,ValueError,TypeError):
            raise PublishError("Reînnoirea autorizării a eșuat. Reconectează contul.", RECONNECT)
        account.credentials, account.expires, account.scope = seal(data), data["expires"], data["scope"]
        db.commit()
    return data["access"]

def check(response, final=False):
    code = response.status_code
    if not final and response.is_success:
        return response
    if final and code == 201:
        return response
    if code == 401:
        raise PublishError("LinkedIn a respins autorizarea. Reconectează contul.",RECONNECT,code)
    if final and (code>=500 or code in (408,409) or code<400):
        raise PublishError("Verifică postarea în LinkedIn înainte de orice nouă încercare.",UNKNOWN,code)
    messages = {400:"Verifică textul și atașamentele.",403:"Lipsesc permisiunile pentru acest tip de postare.",
                422:"Conținut invalid sau duplicat. Verifică LinkedIn.",429:"Limita LinkedIn a fost atinsă. Reîncearcă mai târziu."}
    raise PublishError(messages.get(code, "LinkedIn a respins cererea.") + f" (HTTP {code})","FAILED",code)

def put(url, token, content, video=False):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not (parsed.hostname or "").endswith((".linkedin.com",".licdn.com")):
        raise PublishError("Adresă de încărcare invalidă.")
    h = {"Content-Type":"application/octet-stream"} if video else {"Authorization":"Bearer "+token}
    return check(httpx.put(url,headers=h,content=content,timeout=120))

def upload(media, owner, token, ugc):
    path = cfg.MEDIA / media.id
    if ugc:
        init = {"registerUploadRequest":{"owner":owner,"recipes":["urn:li:digitalmediaRecipe:feedshare-image"],
            "serviceRelationships":[{"relationshipType":"OWNER","identifier":"urn:li:userGeneratedContent"}]}}
        result = check(httpx.post(API+"/v2/assets?action=registerUpload",headers=headers(token,False),
                                  json=init,timeout=30)).json()["value"]
        url = result["uploadMechanism"]["com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest"]["uploadUrl"]
        put(url,token,path.read_bytes())
        return result["asset"]
    resource = API+"/rest/"+media.kind+"s"
    payload = {"owner":owner}
    h = headers(token)
    if media.kind=="video":
        payload.update(fileSizeBytes=media.size,uploadCaptions=False,uploadThumbnail=False)
    info = check(httpx.post(resource+"?action=initializeUpload", headers=h,
                 json={"initializeUploadRequest":payload}, timeout=30)).json()["value"]
    urn = info[media.kind]
    with path.open("rb") as f:
        if media.kind=="video":
            parts = []
            for part in info["uploadInstructions"]:
                f.seek(part["firstByte"])
                buf = f.read(part["lastByte"]-part["firstByte"]+1)
                parts.append(put(part["uploadUrl"],token,buf,True).headers["etag"].strip('"'))
            check(httpx.post(resource+"?action=finalizeUpload",headers=h,timeout=30,
                json={"finalizeUploadRequest":dict(video=urn,uploadToken=info.get("uploadToken",""),uploadedPartIds=parts)}))
        else:
            put(info["uploadUrl"],token,f.read())
    if media.kind != "image":
        for _ in range(45):
            res = httpx.get(resource+"/"+quote(urn,safe=""),headers=h,timeout=10)
            if res.status_code==403:
                break  # Write-only grant. Final Posts response remains authoritative.
            status = check(res).json()["status"]
            if status=="AVAILABLE":
                break
            if status not in ("PROCESSING","WAITING_UPLOAD"):
                raise PublishError("Fișierul nu a putut fi procesat de LinkedIn.")
            time.sleep(2)
        else:
            raise PublishError("Procesarea media nu s-a încheiat. Postarea nu a fost trimisă.")
    return urn

def publish(account, body, media, token, before_send):
    if not account.urn.startswith("urn:li:organization:" if account.org else "urn:li:person:"):
        raise PublishError("Identitatea LinkedIn nu corespunde tipului de cont.", RECONNECT)
    ugc = (not account.org and cfg.env("LINKEDIN_PERSONAL_API","ugc")=="ugc"
           and (not media or (len(media)==1 and media[0].kind=="image")))
    ids = [upload(m,account.urn,token,ugc) for m in media]
    if ugc:
        share = dict(shareCommentary={"text":body},shareMediaCategory="IMAGE" if ids else "NONE")
        if ids:
            share["media"] = [dict(status="READY",media=ids[0])]
        payload = dict(author=account.urn,lifecycleState="PUBLISHED",
            specificContent={"com.linkedin.ugc.ShareContent":share},visibility={"com.linkedin.ugc.MemberNetworkVisibility":"PUBLIC"})
        path = "/v2/ugcPosts"
    else:
        text = re.sub(r"([\\|{}@\[\]()<>*~_])",r"\\\1",body)
        payload = dict(author=account.urn,commentary=text,visibility="PUBLIC",lifecycleState="PUBLISHED",
            distribution=dict(feedDistribution="MAIN_FEED",targetEntities=[],thirdPartyDistributionChannels=[]),
            isReshareDisabledByAuthor=False)
        if len(ids)>1:
            payload["content"] = {"multiImage":{"images":[{"id":i} for i in ids]}}
        elif ids:
            payload["content"] = {"media":{"id":ids[0],"title":media[0].name[:100]}}
        path = "/rest/posts"
    before_send()
    try:
        res = check(httpx.post(API+path,headers=headers(token,not ugc),json=payload,timeout=45),True)
    except httpx.HTTPError:
        raise PublishError("Răspuns incert. Verifică în LinkedIn. Trimiterea nu se repetă automat.",UNKNOWN)
    urn = res.headers.get("x-restli-id","")
    if not re.fullmatch(r"urn:li:(share|ugcPost):\d+",urn):
        raise PublishError("LinkedIn nu a returnat un identificator verificabil.",UNKNOWN,res.status_code)
    return urn,res.status_code
