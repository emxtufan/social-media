"""Exercise the real UI with an isolated, synthetic LinkedIn fixture and NO worker."""
import os
import tempfile
import threading
import time
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from uuid import uuid4
from urllib.parse import urlsplit, parse_qs, urlencode
from unittest.mock import patch
from tests.instagram_browser import exercise_instagram

import uvicorn
from playwright.sync_api import sync_playwright,expect
from alembic import command
from alembic.config import Config

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
    os.environ.update(ESA_DATA=temp,DATABASE_URL="",REDIS_URL="",PRODUCTION="false",
        APP_URL="http://localhost:5194",SESSION_SECRET="",TOKEN_ENCRYPTION_KEY="",
        LINKEDIN_CLIENT_ID="fake",LINKEDIN_CLIENT_SECRET="fake",OLLAMA_URL="",
        LINKEDIN_REDIRECT_URI="",LINKEDIN_ORGANIZATIONS_ENABLED="true",LOCALAPPDATA=temp,
        INSTAGRAM_APP_ID="",INSTAGRAM_APP_SECRET="",INSTAGRAM_PUBLIC_URL="https://ig.example.org",
        LINKEDIN_ORG_CLIENT_ID="",LINKEDIN_ORG_CLIENT_SECRET="")
    from server.main import app
    from server.db import Session,Account,Workspace,now
    from server.linkedin import seal, ORG
    command.upgrade(Config("alembic.ini"),"head")
    service=uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=5194,log_level="error"))
    thread=threading.Thread(target=service.run,daemon=True)
    thread.start()
    for _ in range(100):
        if service.started:
            break
        time.sleep(.05)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chrome",headless=True)
        page=browser.new_page(viewport={"width":1280,"height":850})
        page.set_default_timeout(6000)
        page.on("pageerror",lambda e: print(e))
        page.on("response", lambda r: print(r.status,r.url[:70]) if r.status>=400 else None)
        def click(label):
            page.get_by_text(label,exact=True).first.click()
        try:
            page.goto("http://localhost:5194")
            page.locator("[name=name]").fill("Test UI")
            page.locator("[name=workspace]").fill("ESA Test")
            page.locator("[name=email]").fill("qa@example.org")
            page.locator("[name=password]").fill(uuid4().hex)
            click("Creează contul")
            page.wait_for_selector(".welcome")
            with Session.begin() as db:
                db.add(Account(workspace=db.query(Workspace).one().id,urn="urn:li:person:fake",
                   name="Cont test",credentials=seal(dict(access="test")),expires=now()+7200))
            page.reload()
            page.locator("nav").get_by_text("Conturi conectate").click()
            expect(page.get_by_text("LinkedIn · Profil personal",exact=True)).to_be_visible()
            starts=[]
            page.on("request", lambda r: starts.append(r.post_data_json) if r.url.endswith("/auth/linkedin/start") else None)
            click("Pagină de companie")
            dialog=page.get_by_role("dialog")
            expect(dialog).to_contain_text("Configureaza-Pagini-LinkedIn.cmd")
            expect(dialog).to_contain_text("http://localhost:5194/api/auth/linkedin/callback")
            page.set_viewport_size({"width":390,"height":844})
            assert dialog.evaluate("e => e.scrollWidth <= e.clientWidth")
            page.keyboard.press("Escape")
            page.set_viewport_size({"width":1280,"height":850})
            click("Conectează un cont")
            dialog.get_by_text("Pagină de companie",exact=True).click()
            expect(dialog).to_contain_text("Community Management API")
            page.keyboard.press("Escape")
            assert not starts
            os.environ.update(LINKEDIN_ORG_CLIENT_ID="fake",LINKEDIN_ORG_CLIENT_SECRET="fake")
            page.reload()
            page.route("https://www.linkedin.com/**",lambda route:route.fulfill(status=200,content_type="text/plain",body="QA"))
            click("Pagină de companie")
            page.wait_for_url("https://www.linkedin.com/oauth/v2/authorization?**")
            q=parse_qs(urlsplit(page.url).query)
            assert starts==[{"org":True}] and q["client_id"]==["fake"] and q["scope"]==[ORG]
            assert q["redirect_uri"]==["http://localhost:5194/api/auth/linkedin/callback"]
            page.goto(q["redirect_uri"][0]+"?"+urlencode(dict(state=q["state"][0],error="unauthorized_scope_error")))
            expect(dialog).to_contain_text("LinkedIn a refuzat permisiunile")
            expect(dialog).to_contain_text("w_organization_social")
            page.keyboard.press("Escape")
            click("Pagină de companie")
            page.wait_for_url("https://www.linkedin.com/oauth/v2/authorization?**")
            q=parse_qs(urlsplit(page.url).query)
            assert q["scope"]==[ORG] and q["client_id"]==["fake"]
            token=dict(access="test",scope=ORG,expires=now()+7200)
            with patch("server.linkedin.tokens",return_value=token), patch("server.linkedin.organizations",return_value={"urn:li:organization:4321":"Firma test"}):
                page.goto(q["redirect_uri"][0]+"?"+urlencode(dict(state=q["state"][0],code="qa")))
                page.get_by_label("Firma test").check()
                click("Conectează selecția")
                expect(page.get_by_text("LinkedIn · Pagină de companie",exact=True)).to_be_visible()
                expect(page.get_by_text("LinkedIn · Profil personal",exact=True)).to_be_visible()
            page.locator("nav").get_by_text("Drafturi").click()
            click("Idei ESA")
            page.locator("summary").first.click()
            click("Deschide ca draft")
            expect(page.locator("textarea")).to_have_value(__import__('re').compile("Dacă aceeași"))
            destination=page.get_by_label("Publică în numele")
            expect(destination).to_have_value("")
            expect(page.get_by_text("Programează",exact=True)).to_be_disabled()
            destination.select_option(label="Firma test · Pagină de companie")
            click("Programează")
            expect(dialog).to_contain_text("pagina de companie Firma test")
            local=datetime.now(ZoneInfo("Europe/Bucharest"))+timedelta(hours=1)
            page.locator('[type="datetime-local"]').fill(local.strftime("%Y-%m-%dT%H:%M"))
            click("Confirm programarea")
            page.wait_for_selector(".postrow .SCHEDULED")
            click("Calendar")
            source=page.locator(".day button.SCHEDULED")
            expect(source).to_have_count(1)
            today=source.locator("..")
            target=today.locator("xpath=following-sibling::div[1]")
            source.drag_to(target)
            click("Confirmă mutarea")
            expect(page.locator(".toast")).to_have_text("Postare reprogramată")
            page.locator(".day button.SCHEDULED").click()
            page.locator("textarea").fill("Test schimbare text")
            click("Salvează modificările")
            expect(page.locator(".postlink b")).to_have_text("Test schimbare text")
            page.get_by_title("Anulează programarea").click()
            page.get_by_role('dialog').get_by_role('button',name="Anulează programarea").click()
            page.wait_for_selector(".postrow",state="detached")
            page.locator("nav").get_by_text("Drafturi").click()
            page.locator(".postlink").click()
            click("Publică acum")
            expect(page.get_by_role("dialog")).to_contain_text("Confirm publicarea")
            expect(dialog).to_contain_text("pagina de companie Firma test")
            page.keyboard.press("Escape")
            print("Company OAuth (simulated), page selection, calendar, draft, drag and drop, cancellation, company confirmation OK")
            exercise_instagram(page,app,local)
        except Exception:
            page.screenshot(path=".qa/calendar-fail.png",full_page=True)
            raise
        finally:
            browser.close()
            service.should_exit=True
            thread.join(4)

