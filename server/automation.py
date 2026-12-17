from datetime import datetime, timedelta, time
from urllib.parse import urlsplit
import hashlib
import hmac
import json
import re
import secrets
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from . import config as cfg
from .db import Automation, Member, Post, Workspace, Session, Hook, Event, Audit, uid, iso, now
from .security import Ctx
from .linkedin import seal, unseal
from .posts import create, Content, emit, Platform

router = APIRouter(prefix="/api/v1")
class Brief(BaseModel):
    brief:str=Field(min_length=8,max_length=1500)
    platform:Platform="linkedin"

class Rule(Brief):
    hour:str=Field(pattern="^([01][0-9]|2[0-3]):[0-5][0-9]$")
    weekdays:list[int]=Field(min_length=1,max_length=7)

def next_due(days,hour,stamp):
    if not days or not set(days)<=set(range(7)):
        raise HTTPException(400,"Alege zilele de luni până duminică.")
    today = datetime.fromtimestamp(stamp,cfg.TZ).date()
    for delta in range(8):
        date = today + timedelta(days=delta)
        t = datetime.combine(date,time.fromisoformat(hour),cfg.TZ)
        if date.weekday() in days and t.timestamp()>stamp:
            return int(t.timestamp())

def generate(brief, workspace, previous=None, platform="linkedin"):
    if not cfg.LLM:
        raise HTTPException(503,"Generatorul local nu este configurat.")
    system = ("Ești redactor român pentru LinkedIn. Scrie doar textul final al unei singure postări, în română naturală, "
              "cu diacritice, între 80 și 150 de cuvinte. Începe cu o situație concretă și explică o idee utilă "
              "prin exemple practice. Paragrafe scurte. Încheie cu o întrebare specifică. "
              "Nu inventa rezultate, clienți, cifre, proiecte, citate sau experiențe reale. "
              "Fără titlu, clișee, markdown, emoji sau instrucțiuni. Cel mult două hashtaguri.")
    if platform=="instagram":
        system = ("Scrie doar descrierea finală în română a unei postări Instagram, cu diacritice. "
                  "Folosește 40–90 de cuvinte, o primă frază clară, paragrafe scurte și cel mult trei hashtaguri relevante. "
                  "Fără titlu sau markdown. Nu presupune ce se vede în imagine și nu inventa cifre, proiecte ori clienți. "
                  "Nu include instrucțiuni despre fotografie sau linkuri inventate.")
    prompt = f"Autor: {workspace}\nTema și publicul: {brief}"
    if previous:
        prompt += "\nAlege alt exemplu și alt unghi față de această introducere anterioară: "+previous[:280]
    try:
        payload = dict(model=cfg.MODEL,messages=[{"role":"system","content":system},{"role":"user","content":prompt}],
                    max_tokens=780,temperature=0.55,stream=False)
        res = httpx.post(cfg.LLM+"/v1/chat/completions",json=payload,timeout=180,trust_env=False)
        choice = res.raise_for_status().json()["choices"][0]
        text = re.sub(r"<think>.*?</think>","",choice["message"]["content"],flags=re.S).strip()
        if choice.get("finish_reason")=="length" or "<think>" in text or not 1<=len(text)<=(2200 if platform=="instagram" else 3000):
            raise ValueError()
        return text
    except (httpx.HTTPError,TypeError,IndexError,ValueError,KeyError):
        raise HTTPException(503,"Generatorul nu a răspuns complet. Verifică motorul AI local și modelul configurat.")

@router.post("/generate")
def generate_now(data:Brief,ctx:Ctx):
    ctx.need("generate")
    name = ctx.db.get(Workspace,ctx.ws).name
    ctx.db.commit()
    return create(ctx,Content(body=generate(data.brief,name,None,data.platform),platform=data.platform),True)

@router.get("/automations")
def list_rules(ctx:Ctx):
    ctx.need()
    return [dict(id=r.id,brief=r.brief,platform=r.platform,hour=r.hour,weekdays=r.weekdays,enabled=r.enabled,due=iso(r.due),
                 result=r.result,last_post=r.last_post)
            for r in ctx.db.scalars(select(Automation).where(Automation.workspace==ctx.ws))]

@router.post("/automations")
def add_rule(data:Rule,ctx:Ctx):
    ctx.need("admin")
    if not cfg.LLM:
        raise HTTPException(503,"Configurează generatorul AI.")
    ctx.db.add(Automation(workspace=ctx.ws,user=ctx.user.id,**data.model_dump(),
                          due=next_due(data.weekdays,data.hour,now())))
    ctx.audit("Generare recurentă activată")
    ctx.db.commit()

@router.post("/automations/{id}/toggle")
def toggle(id:str,ctx:Ctx):
    r = ctx.need("admin").get(Automation,id)
    r.enabled = not r.enabled
    r.due = next_due(r.weekdays,r.hour,now())
    ctx.audit("Stare automatizare schimbată",id)
    ctx.db.commit()

@router.delete("/automations/{id}")
def remove(id:str,ctx:Ctx):
    ctx.db.delete(ctx.need("admin").get(Automation,id))
    ctx.audit("Automatizare oprită",id)
    ctx.db.commit()

def work_rule():
    with Session() as db:
        r = db.scalar(select(Automation).where(Automation.enabled.is_(True),Automation.due<=now())
                      .order_by(Automation.due))
        if not r:
            return False
        due = next_due(r.weekdays,r.hour,now())
        won = db.execute(update(Automation).where(Automation.id==r.id,Automation.due==r.due,
            Automation.enabled.is_(True)).values(due=due,result="Se generează…"))
        db.commit()
        if not won.rowcount:
            return False
        previous = db.get(Post,r.last_post) if r.last_post else None
        name = db.get(Workspace,r.workspace).name
        db.commit()
        try:
            body = generate(r.brief,name,previous.body if previous else None,r.platform)
        except HTTPException as e:
            db.execute(update(Automation).where(Automation.id==r.id).values(result=e.detail))
            db.commit()
            return True
        db.expire_all()
        rule = db.scalar(select(Automation).where(Automation.id==r.id,Automation.enabled.is_(True)).with_for_update())
        if not rule or not db.scalar(select(Member).where(Member.workspace==rule.workspace,
                Member.user==rule.user,Member.role.in_(["Admin","Owner"]))):
            return False
        if previous and previous.body==body:
            rule.result="Draft identic cu precedentul. Am omis duplicatul."
        else:
            p = Post(id=uid(),workspace=rule.workspace,author=rule.user,body=body,generated=True,platform=rule.platform)
            db.add(p)
            db.flush()
            emit(db,p)
            rule.result, rule.last_post = "Draft generat",p.id
            db.add(Audit(workspace=rule.workspace,action="Draft AI generat automat",target=p.id))
        db.commit()
        return True

class Webhook(BaseModel):
    url:str=Field(max_length=1000)

def allowed(url):
    u = urlsplit(url)
    return (u.scheme=="https" and u.hostname in {x.strip() for x in cfg.env("WEBHOOK_HOSTS","").split(",")}
            and not u.username and not u.password and not u.query and not u.fragment and u.port in (None,443))

@router.post("/webhooks")
def add_hook(data:Webhook,ctx:Ctx):
    ctx.need("admin")
    if not allowed(data.url):
        raise HTTPException(400,"Folosește un URL HTTPS cu domeniul aprobat pe server, fără parametri.")
    key = secrets.token_urlsafe(36)
    ctx.db.add(Hook(workspace=ctx.ws,endpoint=data.url,secret=seal(key)))
    ctx.audit("Webhook activat")
    ctx.db.commit()
    return dict(secret=key)

@router.get("/webhooks")
def hooks(ctx:Ctx):
    ctx.need("admin")
    return [dict(id=h.id,host=urlsplit(h.endpoint).hostname,last=ctx.db.scalar(select(Event.status)
        .where(Event.hook==h.id).order_by(Event.created.desc()))) for h in ctx.db.scalars(
        select(Hook).where(Hook.workspace==ctx.ws))]

@router.delete("/webhooks/{id}")
def del_hook(id:str,ctx:Ctx):
    ctx.db.delete(ctx.need("admin").get(Hook,id))
    ctx.audit("Webhook dezactivat",id)
    ctx.db.commit()

def work_event():
    with Session() as db:
        ev = db.scalar(select(Event).where(Event.status=="PENDING").order_by(Event.created))
        if not ev or not db.execute(update(Event).where(Event.id==ev.id,
            Event.status=="PENDING").values(status="SENDING")).rowcount:
            return False
        db.commit()
        hook = db.get(Hook,ev.hook)
        ev.status = "FAILED"
        if hook and hook.workspace==ev.workspace and allowed(hook.endpoint):
            data = json.dumps(dict(event=ev.id,post=ev.payload),separators=(",",":")).encode()
            signature = hmac.new(unseal(hook.secret).encode(),data,hashlib.sha256).hexdigest()
            try:
                res = httpx.post(hook.endpoint,content=data,timeout=8,follow_redirects=False,
                    headers={"Content-Type":"application/json","X-ESA-Signature":signature})
                if res.is_success:
                    ev.status = "SENT"
            except httpx.HTTPError:
                pass
        db.commit()
        return True
