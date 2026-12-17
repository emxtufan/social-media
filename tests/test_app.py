import io
import os
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit, parse_qs

import httpx
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select, update, func
from pypdf import PdfWriter

# Never use an existing installation or real credentials in the test suite.
temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ.update(ESA_DATA=temp.name, DATABASE_URL="", REDIS_URL="", PRODUCTION="false",
    APP_URL="http://localhost:5173", SESSION_SECRET="",TOKEN_ENCRYPTION_KEY="",
    LINKEDIN_REDIRECT_URI="",LINKEDIN_CLIENT_ID="test-id",LINKEDIN_CLIENT_SECRET="test-secret",
    LINKEDIN_ORG_CLIENT_ID="test-org-id",LINKEDIN_ORG_CLIENT_SECRET="test-org-secret",LOCALAPPDATA=temp.name,
    INSTAGRAM_APP_ID="123456",INSTAGRAM_APP_SECRET="fake-ig-secret",INSTAGRAM_PUBLIC_URL="https://ig.example.org",
    INSTAGRAM_API_VERSION="v27.0",
    LINKEDIN_ORGANIZATIONS_ENABLED="true",LINKEDIN_PERSONAL_API="ugc",OLLAMA_URL="http://test.invalid",
    WEBHOOK_HOSTS="hooks.example.org")
if os.getenv("ESA_TEST_PG_PASSWORD"):
    os.environ["DATABASE_URL"]="postgresql+psycopg://esa:"+os.environ["ESA_TEST_PG_PASSWORD"]+"@127.0.0.1:55917/postgres"
from server import linkedin as li, posts, automation
from server.db import Session, Account, Attempt, Post, Automation, State, Base, engine, now, uid
from server.main import app,limits
from server.config import MEDIA

@pytest.fixture(scope="session",autouse=True)
def schema():
    command.upgrade(Config("alembic.ini"),"head")
    yield
    engine.dispose()

@pytest.fixture(autouse=True)
def clean(monkeypatch):
    limits.clear()
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
    def forbidden(*args,**kwargs):
        pytest.fail("Real network forbidden")
    for verb in ("get","put","post"):
        monkeypatch.setattr(httpx,verb,forbidden)

def signup():
    c=TestClient(app,headers={"X-ESA":"1"})
    email=uid()+"@example.org"
    r=c.post("/api/auth/register",json=dict(email=email,password=uid(),name="Ana",workspace="ESA"))
    assert r.status_code==201,r.text
    data=c.get("/api/me").json()
    c.headers["x-csrf-token"]=data["csrf"]
    return c

@pytest.fixture
def client():
    with signup() as c:
        yield c

def start(c,org=False,expected_client=None):
    r=c.post("/api/auth/linkedin/start",json={"org":org})
    url=urlsplit(r.json()["url"])
    assert url.netloc=="www.linkedin.com"
    q=parse_qs(url.query)
    assert q["client_id"]==[expected_client or ("test-org-id" if org else "test-id")]
    assert q["redirect_uri"]==["http://localhost:5173/api/auth/linkedin/callback"]
    assert q["scope"]==[li.ORG if org else li.PERSON]
    assert "secret" not in url.query
    return q["state"][0]

def callback(c,state,**kw):
    r=c.get("/api/auth/linkedin/callback",params=dict(state=state,**kw),follow_redirects=False)
    assert r.status_code==303
    return r.headers["location"].split("=")[-1]

def resp(code=200,data=None,**headers):
    return httpx.Response(code,json=data,headers=headers,request=httpx.Request("GET","https://example.org"))

def connect(c,mp):
    state=start(c)
    with mp.context() as m:
        m.setattr(httpx,"post",lambda *a,**kw:resp(200,dict(access_token="private-token",expires_in=7200)))
        m.setattr(httpx,"get",lambda *a,**kw:resp(200,dict(sub="abcd",name="Ana",picture="https://media.licdn.com/x")))
        assert callback(c,state,code="ok")=="ok"
        assert callback(c,state,code="ok")=="invalid"
    r=c.get("/api/v1/accounts")
    assert "private-token" not in r.text and "credentials" not in r.text
    return r.json()[0]["id"]

def draft(c,a=None):
    r=c.post("/api/v1/posts",json=dict(body="Un text românesc",account=a))
    assert r.status_code==201,r.text
    return "/api/v1/posts/"+r.json()["id"]

def test_oauth_expired_denied_and_session(client):
    state=start(client)
    with signup() as other:
        assert callback(other,state,code="x")=="invalid"
    assert callback(client,state,error="access_denied")=="denied"
    assert callback(client,state,code="x")=="invalid"
    state=start(client)
    with Session.begin() as db:
        db.execute(update(State).values(expires=now()-2))
    assert callback(client,state,code="x")=="invalid"
    state=start(client)
    client.post("/api/workspaces",json={"name":"Test"})
    assert callback(client,state,code="x")=="invalid"

def test_connect_reconnect_disconnect(client,monkeypatch):
    a=connect(client,monkeypatch)
    assert connect(client,monkeypatch)==a
    with Session() as db:
        assert "private-token" not in db.get(Account,a).credentials
        assert db.scalar(select(func.count(Account.id)))==1
    url=draft(client,a)
    future=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
    assert client.post(url+"/schedule",json=dict(when=future,revision=1)).is_success
    assert client.delete("/api/v1/accounts/"+a).is_success
    assert not client.get("/api/v1/accounts").json()
    with Session() as db:
        assert db.get(Account,a).credentials is None
    assert client.get(url).json()["status"]==li.RECONNECT

@pytest.mark.parametrize("app_id,secret",[("test-org-id","test-org-secret"), ("test-id","test-secret")])
def test_org_selection(client,monkeypatch,app_id,secret):
    monkeypatch.setenv("LINKEDIN_ORG_CLIENT_ID",app_id)
    monkeypatch.setenv("LINKEDIN_ORG_CLIENT_SECRET",secret)
    personal=connect(client,monkeypatch)
    assert client.post("/api/auth/linkedin/start",json={"org":True,"account":personal}).status_code==400
    st=start(client,True,app_id)
    def exchange(url, **kw):
        assert kw["data"]["client_id"]==app_id
        assert kw["data"]["client_secret"]==secret
        return resp(200,dict(access_token="t",expires_in=7200,scope="rw_organization_admin,w_organization_social"))
    monkeypatch.setattr(httpx,"post",exchange)
    urn="urn:li:organization:1234"
    monkeypatch.setattr(httpx,"get",lambda url,**kw:resp(200,{"elements":[{"elements":[
        {"organization":urn,"status":{"com.linkedin.organization.Approved":{}}},
        {"organization":"urn:li:organization:567","status":{"Denied":{}}}]}]} if "Authorizations" in url else {"localizedName":"Company"}))
    assert callback(client,st,code="x")=="pages"
    assert [a["id"] for a in client.get("/api/v1/accounts").json()]==[personal]
    path="/api/auth/linkedin/pages"
    assert client.get(path).json()=={urn:"Company"}
    assert client.post(path,json=["other"]).status_code==403
    assert client.post(path,json=[urn]).is_success
    assert client.post(path,json=[urn]).status_code==400
    accounts=client.get("/api/v1/accounts").json()
    assert len(accounts)==2
    page=next(a for a in accounts if a["org"])
    assert page["name"]=="Company" and page["id"]!=personal
    def send(url, **kw):
        assert url==li.API+"/rest/posts"
        assert kw["json"]["author"]==urn
        assert kw["headers"]["Authorization"]=="Bearer t"
        return resp(201, **{"x-restli-id":"urn:li:share:123"})
    monkeypatch.setattr(httpx,"post",send)
    with Session() as db:
        company=db.get(Account,page["id"])
        assert li.publish(company,"Test",[],li.authorize(db,company),lambda:None)==("urn:li:share:123",201)

@pytest.mark.parametrize("enabled,app_id,secret,status",[
    (True,"","",503), (True,"test-id","",503),
    (True,"test-org-id","",503), (False,"test-org-id","test-org-secret",403),
])
def test_pages_never_default_to_personal(client, monkeypatch, enabled, app_id, secret, status):
    monkeypatch.setattr(li.cfg, "ORG", enabled)
    monkeypatch.setenv("LINKEDIN_ORG_CLIENT_ID",app_id)
    monkeypatch.setenv("LINKEDIN_ORG_CLIENT_SECRET",secret)
    response=client.post("/api/auth/linkedin/start",json={"org":True})
    assert response.status_code==status and "url" not in response.json()
    info=client.get("/api/me").json()
    assert info["linkedin"] and not info["org"] and info["org_notice"]==response.json()["detail"]
    with Session() as db:
        assert db.scalar(select(func.count(State.id)))==0
    start(client)

@pytest.mark.parametrize("scope",[li.PERSON,li.PERSON+" r_events rw_events", "rw_organization_admin", "w_organization_social"])
def test_page_rejects_personal_scope(client,monkeypatch,scope):
    st=start(client,True)
    monkeypatch.setattr(httpx,"post",lambda *a,**kw:resp(200,dict(access_token="t",expires_in=7200,scope=scope)))
    assert callback(client,st,code="x")=="page_scope"
    assert client.get("/api/v1/accounts").json()==[]
    assert client.get("/api/auth/linkedin/pages").json()=={}

def test_page_oauth_missing_permissions(client):
    assert callback(client,start(client,True),error="unauthorized_scope_error")=="page_scope"
    assert callback(client,start(client),error="unauthorized_scope_error")=="error"
    assert client.get("/api/v1/accounts").json()==[]

def test_isolation_and_csrf(client,monkeypatch):
    a=connect(client,monkeypatch)
    url=draft(client,a)
    orig=client.get("/api/me").json()["workspace"]
    assert client.post("/api/v1/posts",json={},headers={"x-csrf-token":"wrong"}).status_code==403
    assert client.post("/api/v1/posts",json={},headers={"origin":"https://malicious.test"}).status_code==403
    client.post("/api/workspaces",json=dict(name="Other"))
    assert client.get(url).status_code==404
    assert client.get("/api/v1/accounts").json()==[]
    assert client.post("/api/v1/posts",json={"account":a}).status_code==404
    assert client.post("/api/v1/posts",json={},headers={"x-workspace":orig}).status_code==409
    with signup() as c:
        assert c.post("/api/workspaces/"+orig+"/switch").status_code==403
        assert c.get(url).status_code==404
        assert c.patch(url,json=dict(revision=1,body="x")).status_code==404
        assert c.delete(url+"?revision=1").status_code==404
        assert c.post(url+"/duplicate").status_code==404

def test_roles_and_keys(client):
    with signup() as viewer:
        mail=viewer.get("/api/me").json()["email"]
        assert client.post("/api/members",json=dict(email=mail,role="Viewer")).is_success
        space=client.get("/api/me").json()["workspace"]
        viewer.post("/api/workspaces/"+space+"/switch")
        assert viewer.get("/api/v1/posts").is_success
        assert viewer.post("/api/v1/posts",json={}).status_code==403
        assert viewer.post("/api/auth/linkedin/start",json={}).status_code==403
    path="/api/v1/api-keys"
    key=client.post(path,json=dict(name="local",scopes=["read"],days=1)).json()["key"]
    with TestClient(app,headers={"authorization":"Bearer "+key}) as c:
        assert c.get("/api/v1/posts").is_success
        assert c.post("/api/v1/posts",json={}).status_code==403
        assert c.get(path).status_code==403
        assert key not in client.get(path).text
        client.delete(path+"/"+client.get(path).json()[0]["id"])
        assert c.get("/api/v1/posts").status_code==401

def test_revision_schedule_cancel_and_restart(client,monkeypatch):
    url=draft(client,connect(client,monkeypatch))
    d=datetime.now(timezone(timedelta(hours=2)))+timedelta(days=1)
    def schedule(rev,when):
        return client.post(url+"/schedule",json=dict(when=when.isoformat(),revision=rev))
    assert schedule(1,d-timedelta(days=2)).status_code==400
    assert schedule(1,d).json()["scheduled"].endswith("+00:00")
    assert schedule(1,d).status_code==409
    assert schedule(2,d+timedelta(days=1)).is_success
    assert client.patch(url,json=dict(body="Altă idee",revision=3)).json()["account"]
    assert client.post(url+"/cancel",json={"revision":4}).json()["status"]=="CANCELLED"
    assert schedule(5,d).is_success
    assert not posts.work_post()
    with Session.begin() as db:
        db.execute(update(Post).values(scheduled=now()-1))
    engine.dispose()
    calls=[]
    def send(url,**data):
        calls.append(url)
        assert data["json"]["author"]=="urn:li:person:abcd"
        return resp(201,**{"x-restli-id":"urn:li:share:1000"})
    monkeypatch.setattr(httpx,"post",send)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda _:posts.work_post(),range(4)))
    assert not posts.work_post()
    assert calls==[li.API+"/v2/ugcPosts"]
    p=client.get(url).json()
    assert p["status"]=="PUBLISHED" and p["external_id"]=="1000"
    assert client.post(url+"/publish",json={"revision":p["revision"]}).status_code==409

@pytest.mark.parametrize("code,status",[(400,"FAILED"),(401,li.RECONNECT),(403,"FAILED"),(429,"FAILED"),
    (503,li.UNKNOWN),(201,li.UNKNOWN),(0,li.UNKNOWN)])
def test_send_failures_no_retry(client,monkeypatch,code,status):
    url=draft(client,connect(client,monkeypatch))
    calls=[]
    def send(*a,**kw):
        calls.append(1)
        if not code:
            raise httpx.ReadTimeout("timeout")
        return resp(code)
    monkeypatch.setattr(httpx,"post",send)
    assert client.post(url+"/publish",json={"revision":1}).json()["status"]=="PROCESSING"
    assert client.post(url+"/publish",json={"revision":1}).status_code==409
    posts.work_post()
    posts.work_post()
    assert calls==[1]
    assert client.get(url).json()["status"]==status
    assert len(client.get(url+"/attempts").json())==1

def test_expiry(client,monkeypatch):
    url=draft(client,connect(client,monkeypatch))
    client.post(url+"/publish",json={"revision":1})
    with Session.begin() as db:
        db.execute(update(Account).values(expires=now()-1))
    posts.work_post()
    assert client.get(url).json()["status"]==li.RECONNECT

def test_files_and_rest(client,monkeypatch):
    path="/api/v1/media/upload"
    assert client.post(path,files={"file":("a.png",b"bad","image/png")}).status_code==400
    buf=io.BytesIO()
    Image.new("RGB",(4,3)).save(buf,format="PNG")
    media=client.post(path,files={"file":("a.png",buf.getvalue(),"image/png")}).json()
    assert client.get(media["url"]).content==buf.getvalue()
    pdf=io.BytesIO()
    writer=PdfWriter()
    writer.add_blank_page(width=200,height=100)
    writer.write(pdf)
    doc=client.post(path,files={"file":("a.pdf",pdf.getvalue(),"application/pdf")}).json()
    assert doc["kind"]=="document"
    with signup() as other:
        assert other.get(media["url"]).status_code==404
        assert other.post("/api/v1/posts",json=dict(media=[media["id"]])).status_code==404
    account=connect(client,monkeypatch)
    path=draft(client,account)
    assert client.patch(path,json=dict(revision=1,media=[media["id"],doc["id"]])).status_code==400
    assert client.patch(path,json=dict(revision=1,media=[media["id"]])).is_success
    monkeypatch.setenv("LINKEDIN_PERSONAL_API","rest")
    def send(url,**kw):
        assert kw["headers"]["LinkedIn-Version"] and kw["headers"]["X-Restli-Protocol-Version"]=="2.0.0"
        if "initializeUpload" in url:
            return resp(200,{"value":{"uploadUrl":"https://www.linkedin.com/upload","image":"urn:li:image:test"}})
        assert url.endswith("/rest/posts")
        assert kw["json"]["content"]["media"]["id"]=="urn:li:image:test"
        return resp(201,**{"x-restli-id":"urn:li:ugcPost:1234"})
    monkeypatch.setattr(httpx,"post",send)
    monkeypatch.setattr(httpx,"put",lambda *a,**kw:resp())
    client.post(path+"/publish",json=dict(revision=2))
    posts.work_post()
    assert client.get(path).json()["status"]=="PUBLISHED"

def test_automation_draft_only(client,monkeypatch):
    brief="Automatizarea documentelor"
    monkeypatch.setattr(automation,"generate",lambda *a:"Idee pentru revizuire")
    assert client.post("/api/v1/automations",json=dict(brief=brief,weekdays=[0,2],hour="09:00")).is_success
    with Session.begin() as db:
        db.execute(update(Automation).values(due=now()-10))
    assert automation.work_rule()
    assert not automation.work_rule()
    p=client.get("/api/v1/posts").json()
    assert len(p)==1 and p[0]["generated"] and p[0]["status"]=="DRAFT"
    assert not posts.work_post()
