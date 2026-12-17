"""Isolated test data only. tests.test_app forbids unmocked outbound requests."""
import io
import base64
import hmac
import json
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit, parse_qs

import av
import httpx
import pytest
from PIL import Image
from sqlalchemy import select, update
from fastapi.testclient import TestClient

from tests.test_app import schema, clean, client, signup, resp, connect, callback, start, app
from server import config as cfg, instagram as ig, linkedin as li, posts, automation
from server.db import Account, Automation, Event, Hook, Session, Post, now

START = "/api/auth/instagram/start"
CALLBACK = "https://ig.example.org/api/auth/instagram/callback"
POSTS = "/api/v1/posts"
USER = "1789001"


def begin(c, account=None):
    r=c.post(START,json={"account":account})
    assert r.is_success and "fake-ig-secret" not in r.text
    u=urlsplit(r.json()["url"])
    assert u.netloc=="www.instagram.com" and u.path=="/oauth/authorize"
    q=parse_qs(u.query)
    assert q["client_id"]==["123456"] and q["redirect_uri"]==[CALLBACK]
    assert q["scope"]==[",".join(ig.SCOPE)] and q["response_type"]==["code"]
    return q["state"][0]


def handoff(state,**params):
    with TestClient(app) as public:
        r=public.get(CALLBACK,params=dict(state=state,**params),follow_redirects=False)
        assert r.status_code==303
        assert "test-grant" not in r.headers["location"]
        # TestClient's cookie is scoped to testserver. Verify the destination, then
        # use its local path on the same host as the test login.
        location=r.headers["location"]
        assert location.startswith("http://localhost:5173/")
        return location.removeprefix("http://localhost:5173")


def complete(c, ticket):
    r=c.get(ticket,follow_redirects=False)
    assert r.status_code==303
    return r.headers["location"].split("=")[-1]


def login(c,mp,account=None,ident=USER,scope=",".join(ig.SCOPE),expected="ig_ok"):
    state=begin(c,account)
    ticket=handoff(state,code="test-grant")
    def exchange(url,files,**kw):
        assert url=="https://api.instagram.com/oauth/access_token"
        assert files["code"]==(None,"test-grant") and files["redirect_uri"]==(None,CALLBACK)
        assert files["client_secret"]==(None,"fake-ig-secret")
        return resp(200,dict(data=[dict(access_token="short-token",user_id="777",permissions=scope)]))
    def profile(url,**kw):
        if url.endswith("/access_token"):
            assert kw["params"]["grant_type"]=="ig_exchange_token"
            return resp(200,dict(access_token="ig-private-token",expires_in=60*ig.DAY))
        assert url==ig.api("me") and kw["headers"]==ig.bearer("ig-private-token")
        return resp(200,dict(user_id=ident,username="Studio.Test"))
    with mp.context() as m:
        m.setattr(httpx,"post",exchange)
        m.setattr(httpx,"get",profile)
        assert complete(c,ticket)==expected
        assert complete(c,ticket)=="ig_invalid"
    response=c.get("/api/v1/accounts")
    assert "private-token" not in response.text and "short-token" not in response.text
    if expected=="ig_ok":
        a=next(a for a in response.json() if a["provider"]=="instagram")
        assert a["name"]=="@Studio.Test" and a["active"] and not a["org"]
        return a["id"]


def upload(c, size=(480,480)):
    buf=io.BytesIO()
    Image.new("RGBA",size,(64,148,128,100)).save(buf,format="PNG")
    r=c.post("/api/v1/media/upload",files={"file":("a.png",buf.getvalue(),"image/png")})
    assert r.is_success
    return r.json()["id"]


def draft(c,account,media,body="Text de test"):
    r=c.post(POSTS,json=dict(body=body,account=account,media=media))
    assert r.status_code==201 and r.json()["platform"]=="instagram"
    return POSTS+"/"+r.json()["id"]


def test_settings_and_roles(client,monkeypatch):
    cfg_response=client.get("/api/me")
    assert cfg_response.json()["instagram_callback"]==CALLBACK
    assert "fake-ig-secret" not in cfg_response.text
    assert client.get("https://ig.example.org/api/me").status_code==404
    assert client.get(CALLBACK).json()=={"service":"esa-instagram","callback":"reachable"}
    assert client.get("https://ig.example.org/").status_code==404
    with signup() as other:
        email=other.get("/api/me").json()["email"]
        client.post("/api/members",json=dict(email=email,role="Editor"))
        other.post("/api/workspaces/"+cfg_response.json()["workspace"]+"/switch")
        assert other.post(START,json={}).status_code==403
    monkeypatch.setattr(cfg,"IG_URL","")
    assert client.post(START,json={}).status_code==503
    for url in ["http://localhost:5173","https://127.0.0.1","https://foo.local","https://user@a.example","https://a.example/p?q"]:
        assert not cfg.public_origin(url)
    assert cfg.public_origin("https://social.example.org/")=="https://social.example.org"


def test_session_and_provider_isolation(client,monkeypatch):
    personal=connect(client,monkeypatch)
    assert client.post(START,json={"account":personal}).status_code==400
    state=begin(client)
    assert callback(client,state,code="x")=="invalid"
    assert callback(client,"instagram:"+state,code="x")=="invalid"
    assert handoff(start(client),code="test-grant").endswith("ig_invalid")
    ticket=handoff(state,error="access_denied")
    with signup() as other:
        assert complete(other,ticket)=="ig_invalid"
    assert complete(client,ticket)=="ig_denied"
    assert complete(client,ticket)=="ig_invalid"
    login(client,monkeypatch,scope="instagram_business_basic",expected="ig_scope")
    a=login(client,monkeypatch)
    assert client.post("/api/auth/linkedin/start",json={"account":a}).status_code==400
    assert login(client,monkeypatch,a)==a
    login(client,monkeypatch,a,ident="22222",expected="ig_wrong")
    with Session() as db:
        item=db.get(Account,a)
        assert item.urn=="instagram:"+USER and "ig-private-token" not in item.credentials
    assert len(client.get("/api/v1/accounts").json())==2


def signed(ident="777",secret=b"fake-ig-secret",when=None):
    payload=json.dumps(dict(algorithm="HMAC-SHA256",app_id="123456",user_id=ident,issued_at=when or now())).encode()
    data=base64.urlsafe_b64encode(payload).rstrip(b"=")
    signature=base64.urlsafe_b64encode(hmac.digest(secret,data,"sha256")).rstrip(b"=")
    return {"signed_request":(signature+b"."+data).decode()}


def test_meta_signed_callbacks(client,monkeypatch):
    a=login(client,monkeypatch)
    p=draft(client,a,[upload(client)])
    future=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
    client.post(p+"/schedule",json=dict(revision=1,when=future)).raise_for_status()
    with Session.begin() as db:
        ws=db.get(Account,a).workspace
        hook=Hook(workspace=ws,endpoint="https://hooks.example.org/cb",secret="test")
        db.add(hook)
        db.flush()
        db.add(Event(workspace=ws,hook=hook.id,payload={"id":p.split("/")[-1],"urn":"instagram:media:12"}))
    revoke=CALLBACK.replace("callback","deauthorize")
    erase=CALLBACK.replace("callback","delete")
    with TestClient(app) as public:
        assert public.post(erase,data=signed(secret=b"bad")).status_code==403
        assert public.post(erase,data={"signed_request":"malformed"}).status_code==403
        assert public.post(revoke,data=signed(ident="778")).is_success
        assert public.post(revoke,data=signed(when=now()-300)).is_success
        assert client.get(p).json()["status"]=="SCHEDULED"
        assert public.post(revoke,data=signed()).is_success
        assert client.get(p).json()["status"]==li.RECONNECT
        assert not client.get("/api/v1/accounts").json()
        ack=public.post(erase,data=signed()).json()
        assert ack["confirmation_code"].isalnum() and ack["url"].endswith(ack["confirmation_code"])
        assert "Request processed" in public.get(ack["url"]).text
        assert public.get(ack["url"]+"1").status_code==404
        assert public.post(erase,data=signed()).is_success
    with Session() as db:
        account=db.get(Account,a)
        assert not account.credentials and not account.instagram_subject and account.urn.startswith("removed:")
        assert db.scalar(select(Event)).payload["urn"] is None
        assert db.get(Post,p.split("/")[-1]).body=="Text de test"


def test_meta_deletion_during_publication(client,monkeypatch):
    a=login(client,monkeypatch)
    path=draft(client,a,[upload(client)])
    client.post(path+"/publish",json=dict(revision=1)).raise_for_status()
    def publish(account,post,media,token,before_send):
        before_send()
        with TestClient(app) as public:
            public.post(CALLBACK.replace("callback","delete"),data=signed()).raise_for_status()
        return "instagram:media:12",200,"https://www.instagram.com/p/test/"
    monkeypatch.setattr(ig,"publish",publish)
    assert posts.work_post("instagram")
    result=client.get(path).json()
    assert result["status"]=="PUBLISHED" and not result["url"] and not result["external_id"]
    assert not posts.work_post("instagram")


def test_draft_and_validation(client,monkeypatch):
    a=login(client,monkeypatch)
    path=draft(client,a,[])
    assert client.post(path+"/publish",json={"revision":1}).status_code==400
    wrong=client.post(POSTS,json=dict(account=a,platform="linkedin",body="wrong"))
    assert wrong.status_code==400
    for size,body in [((600,200),"Test"),((480,480),"x"*2201)]:
        path=draft(client,a,[upload(client,size)],body)
        assert client.post(path+"/publish",json={"revision":1}).status_code==400
    path=draft(client,a,[upload(client)])
    future=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
    assert client.post(path+"/schedule",json=dict(revision=1,when=future)).is_success
    assert client.patch(path,json=dict(revision=2,media=[])).status_code==400
    assert client.delete("/api/v1/accounts/"+a).is_success
    assert client.get(path).json()["status"]==li.RECONNECT
    assert not posts.work_post()


@pytest.mark.parametrize("kind",["image","carousel","reel"])
def test_worker_official_api(client,monkeypatch,kind):
    a=login(client,monkeypatch)
    if kind=="reel":
        buf=io.BytesIO()
        with av.open(buf,"w",format="mp4") as clip:
            stream=clip.add_stream("libx264",rate=24)
            stream.width,stream.height,stream.pix_fmt=320,480,"yuv420p"
            for i in range(80):
                frame=av.VideoFrame(320,480,format="yuv420p")
                for plane in frame.planes:
                    plane.update(__import__("os").urandom(plane.buffer_size))
                clip.mux(stream.encode(frame))
            clip.mux(stream.encode())
        r=client.post("/api/v1/media/upload",files={"file":("reel.mp4",buf.getvalue(),"video/mp4")})
        assert r.is_success
        ids=[r.json()["id"]]
    else:
        ids=[upload(client) for _ in range(2 if kind=="carousel" else 1)]
    path=draft(client,a,ids)
    if kind=="carousel":
        future=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
        assert client.post(path+"/schedule",json=dict(revision=1,when=future)).is_success
        with Session.begin() as db:
            db.execute(update(Post).values(scheduled=now()-2))
    else:
        assert client.post(path+"/publish",json=dict(revision=1)).is_success
    sent,urls=[],[]
    def send(url,data,headers,**kw):
        assert headers==ig.bearer("ig-private-token")
        if url==ig.api(USER+"/media_publish"):
            assert data=={"creation_id":"103" if kind=="carousel" else "101"}
            sent.append("published")
            return resp(200,{"id":"987"})
        assert url==ig.api(USER+"/media")
        sent.append(data)
        if data.get("media_type")=="CAROUSEL":
            assert data["children"]=="101,102" and data["caption"]=="Text de test"
        else:
            if kind=="reel":
                assert data["media_type"]=="REELS" and data["share_to_feed"]=="true"
            if kind=="carousel":
                assert data["is_carousel_item"]=="true" and "caption" not in data
            u=data.get("image_url") or data["video_url"]
            assert u.startswith("https://ig.example.org/api/instagram/media/") and "token" not in u
            urls.append(u)
            with TestClient(app) as public:
                assert public.get(u+"x").status_code==404
                assert public.get(u.replace("expires=","expires=1&old=")).status_code==404
                r=public.get(u)
                assert r.status_code==200 and r.headers["cache-control"]=="no-store"
                if kind!="reel":
                    assert Image.open(io.BytesIO(r.content)).format=="JPEG"
                else:
                    assert r.content==buf.getvalue()
                    assert public.get(u,headers={"Range":"bytes=0-1023"}).status_code==206
        return resp(200,{"id":str(100+len(sent))})
    def read(url,params,**kw):
        if params["fields"]=="permalink":
            assert url==ig.api("987")
            return resp(200,dict(permalink="https://www.instagram.com/p/test/"))
        assert params["fields"]=="status_code"
        return resp(200,dict(status_code="FINISHED"))
    monkeypatch.setattr(httpx,"get",read)
    monkeypatch.setattr(httpx,"post",send)
    assert not posts.work_post("linkedin")
    assert posts.work_post("instagram")
    assert not posts.work_post()
    p=client.get(path).json()
    assert p["status"]=="PUBLISHED" and p["external_id"]=="987" and p["url"]=="https://www.instagram.com/p/test/"
    assert sent.count("published")==1
    assert client.get(urls[0]).status_code==404


@pytest.mark.parametrize("mode,expected",[("timeout",li.UNKNOWN),("missing_id",li.UNKNOWN),("expired",li.RECONNECT),
                                          ("error","FAILED"),("permalink","PUBLISHED")])
def test_failure_handling(client,monkeypatch,mode,expected):
    a=login(client,monkeypatch)
    path=draft(client,a,[upload(client)])
    client.post(path+"/publish",json=dict(revision=1))
    publish=[]
    def send(url,**kw):
        if mode=="expired":
            return resp(400,{"error":{"code":190,"message":"privileged"}})
        if url.endswith("/media_publish"):
            publish.append(1)
            if mode=="timeout":
                raise httpx.ReadTimeout("uncertain")
            if mode=="missing_id":
                return resp(200,{})
        return resp(200,{"id":"101"})
    def read(url,params,**kw):
        if params["fields"]=="permalink":
            raise httpx.ReadTimeout("timeout")
        return resp(200,dict(status_code="ERROR" if mode=="error" else "FINISHED"))
    monkeypatch.setattr(httpx,"post",send)
    monkeypatch.setattr(httpx,"get",read)
    assert posts.work_post() and not posts.work_post()
    r=client.get(path)
    assert r.json()["status"]==expected and "privileged" not in r.text and not r.json()["url"]
    assert len(publish)==(0 if mode in ("error","expired") else 1)


def test_refresh_and_ai(client,monkeypatch):
    a=login(client,monkeypatch)
    with Session.begin() as db:
        obj=db.get(Account,a)
        obj.expires=now()+3600
        obj.credentials=li.seal({"issued":now()-2*ig.DAY,"access":"old"})
    def renew(url,params,**kw):
        assert url==ig.GRAPH+"/refresh_access_token" and params["grant_type"]=="ig_refresh_token"
        return resp(200,dict(access_token="renewed",expires_in=60*ig.DAY))
    monkeypatch.setattr(httpx,"get",renew)
    ig.renew()
    with Session() as db:
        assert ig.authorize(db,db.get(Account,a))=="renewed"
    def llm(url,json,**kw):
        assert "Instagram" in json["messages"][0]["content"]
        return resp(200,{"choices":[{"message":{"content":"Un draft pentru revizuire"}}]})
    monkeypatch.setattr(httpx,"post",llm)
    instructions=dict(platform="instagram",brief="Prezentarea unei aplicații web")
    p=client.post("/api/v1/generate",json=instructions).json()
    assert p["platform"]=="instagram" and p["account"] is None
    assert client.post(POSTS+"/"+p["id"]+"/duplicate").json()["platform"]=="instagram"
    assert client.post("/api/v1/automations",json=dict(**instructions,hour="09:00",weekdays=[1])).is_success
    with Session.begin() as db:
        db.execute(update(Automation).values(due=now()-1))
    assert automation.work_rule()
    assert {p["platform"] for p in client.get(POSTS).json()}=={"instagram"}
    assert not posts.work_post()
