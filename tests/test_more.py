# Reuse the isolated database and HTTP fixtures from the primary suite.
from tests.test_app import (schema,clean,client,connect,start,callback,draft,resp)
from server import linkedin as li, posts, automation
from server.db import Session, Account, Attempt, Post, now
from sqlalchemy import select
from datetime import datetime,timezone,timedelta
import mcp_esa
import httpx
import pytest

def test_rotate_token(client,monkeypatch):
    a=connect(client,monkeypatch)
    with Session.begin() as db:
        item=db.get(Account,a)
        item.expires=now()-1
        item.credentials=li.seal({"access":"old","refresh":"renew","refresh_until":now()+3600})
    def renew(url,**kw):
        assert kw["data"]["grant_type"]=="refresh_token" and kw["data"]["refresh_token"]=="renew"
        return resp(200,dict(access_token="fresh",expires_in=7200))
    monkeypatch.setattr(httpx,"post",renew)
    with Session() as db:
        assert li.authorize(db,db.get(Account,a))=="fresh"
    with Session() as db:
        assert li.unseal(db.get(Account,a).credentials)["refresh"]=="renew"

def test_wrong_profile_and_missing_scopes(client,monkeypatch):
    state=start(client)
    monkeypatch.setattr(httpx,"post",lambda *a,**kw:resp(200,dict(access_token="val",scope="openid profile",expires_in=7200)))
    assert callback(client,state,code="ok")=="error"
    assert client.get("/api/v1/accounts").json()==[]

def test_atomic_reschedule(client,monkeypatch):
    url=draft(client,connect(client,monkeypatch))
    d=datetime.now(timezone.utc)+timedelta(days=1)
    first=client.post(url+"/schedule",json={"revision":1,"when":d.isoformat()}).json()
    data={"revision":2,"content":{"body":"Alt text","account":first["account"]}}
    assert client.post(url+"/schedule",json={**data,"when":(d-timedelta(days=3)).isoformat()}).status_code==400
    assert client.get(url).json()["body"]==first["body"]
    r=client.post(url+"/schedule",json={**data,"when":(d+timedelta(days=1)).isoformat()})
    assert r.json()["body"]=="Alt text"
    assert r.json()["revision"]==3

def test_crash_recovery(client,monkeypatch):
    url=draft(client,connect(client,monkeypatch))
    client.post(url+"/publish",json={"revision":1})
    with Session.begin() as db:
        db.scalar(select(Post)).updated=now()-3700
        db.scalar(select(Attempt)).detail="Trimitere în curs"
    posts.work_post()
    assert client.get(url).json()["status"]=="UNKNOWN_RESULT"
    assert not posts.work_post()

def test_webhook_sign(client,monkeypatch):
    import hmac,hashlib
    assert client.post("/api/v1/webhooks",json={"url":"http://127.0.0.1"}).status_code==400
    secret=client.post("/api/v1/webhooks",json={"url":"https://hooks.example.org/cb"}).json()["secret"]
    draft(client)
    called=[]
    def send(url,**kw):
        assert hmac.new(secret.encode(),kw["content"],hashlib.sha256).hexdigest()==kw["headers"]["X-ESA-Signature"]
        assert b"body" not in kw["content"] and b"access" not in kw["content"]
        called.append(1)
        return resp()
    monkeypatch.setattr(httpx,"post",send)
    assert automation.work_event()
    assert not automation.work_event()
    assert called==[1]

def test_mcp_no_publishing():
    result=mcp_esa.handle({"jsonrpc":"2.0","id":2,"method":"tools/list"})
    assert {t["name"] for t in result["result"]["tools"]}=={"list_drafts","generate_draft","create_draft"}
    assert "error" in mcp_esa.handle({"id":3,"method":"tools/call","params":{"name":"publish"}})

def test_video_and_document_chunks(monkeypatch,tmp_path):
    from types import SimpleNamespace
    monkeypatch.setattr(li.cfg,"MEDIA",tmp_path)
    (tmp_path/"test").write_bytes(b"abcdefgh")
    uploaded=[]
    def post(url,**kw):
        if "finalizeUpload" in url:
            assert kw["json"]["finalizeUploadRequest"]["uploadedPartIds"]==["1","2"]
            return resp()
        if "videos" in url:
            return resp(200,{"value":{"video":"urn:li:video:a","uploadToken":"id","uploadInstructions":[
                dict(firstByte=i,lastByte=i+3,uploadUrl="https://www.linkedin.com/upload") for i in [0,4]]}})
        return resp(200,{"value":{"document":"urn:li:document:b","uploadUrl":"https://www.linkedin.com/upload"}})
    def put(url,**kw):
        uploaded.append(kw["content"])
        return resp(200,etag=str(len(uploaded)))
    monkeypatch.setattr(httpx,"post",post)
    monkeypatch.setattr(httpx,"put",put)
    monkeypatch.setattr(httpx,"get",lambda *a,**kw:resp(200,{"status":"AVAILABLE"}))
    for kind in ("video","document"):
        media=SimpleNamespace(kind=kind,id="test",size=8)
        assert li.upload(media,"urn:li:person:t","token",False).startswith("urn:li:"+kind)
    assert uploaded==[b"abcd",b"efgh",b"abcdefgh"]
