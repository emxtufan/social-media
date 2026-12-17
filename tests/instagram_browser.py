"""Run by tests.calendar_browser with temporary data and no worker."""
import os
import io
from PIL import Image
from datetime import datetime
from urllib.parse import urlsplit, parse_qs
from unittest.mock import patch
from fastapi.testclient import TestClient
from playwright.sync_api import expect


def exercise_instagram(page,app,local):
    def click(label):
        page.get_by_text(label,exact=True).first.click()
    dialog=page.get_by_role("dialog")
    destination=page.get_by_label("Publică în numele")
    page.locator("nav").get_by_text("Conturi conectate").click()
    click("Configurează Instagram")
    expect(dialog).to_contain_text("Configureaza-Instagram.cmd")
    expect(dialog).to_contain_text("https://ig.example.org/api/auth/instagram/callback")
    if os.getenv("ESA_QA_SNAPSHOTS"):
        page.screenshot(path=".qa/ig-setup.png")
    click("Pregătește un draft Instagram")
    expect(destination).to_have_value("ig-draft")
    page.locator("textarea").fill("Test Instagram cu două imagini")
    click("Salvează draft")
    page.get_by_text("Test Instagram cu două imagini",exact=True).first.click()
    expect(destination).to_have_value("ig-draft")
    expect(page.get_by_text("Publică acum",exact=True)).to_be_disabled()
    os.environ.update(INSTAGRAM_APP_ID="5555",INSTAGRAM_APP_SECRET="test-ig-secret")
    page.locator("nav").get_by_text("Conturi conectate").click()
    page.reload()
    page.route("https://www.instagram.com/**",lambda route:route.fulfill(status=200,content_type="text/plain",body="QA"))
    click("Conectează Instagram")
    page.wait_for_url("https://www.instagram.com/oauth/authorize?**")
    q=parse_qs(urlsplit(page.url).query)
    assert q["client_id"]==["5555"] and "instagram_business_content_publish" in q["scope"][0]
    assert q["redirect_uri"]==["https://ig.example.org/api/auth/instagram/callback"]
    with TestClient(app) as public:
        bounce=public.get(q["redirect_uri"][0],params=dict(state=q["state"][0],code="test"),follow_redirects=False)
        assert bounce.status_code==303 and bounce.headers["location"].startswith("http://localhost:5194/")
    token=dict(access="test",issued=int(datetime.now().timestamp()),expires=int(datetime.now().timestamp())+7*86400)
    with patch("server.instagram.exchange",return_value=("instagram:333","@firma_test",token)):
        page.goto(bounce.headers["location"])
        expect(page.get_by_text("Instagram · Cont profesional",exact=True)).to_be_visible()
    page.locator("nav").get_by_text("Drafturi").click()
    page.get_by_text("Test Instagram cu două imagini",exact=True).first.click()
    destination.select_option(label="@firma_test · Instagram")
    expect(page.get_by_text("Publică acum",exact=True)).to_be_disabled()
    expect(page.get_by_title("PDF",exact=True)).to_have_count(0)
    uploads=[]
    for i,color in enumerate(["#3b5972","#91714d"]):
        b=io.BytesIO()
        Image.new("RGB",(400,400),color).save(b,format="PNG")
        uploads.append({"name":f"test{i}.png","mimeType":"image/png","buffer":b.getvalue()})
    with page.expect_file_chooser() as picker:
        page.get_by_title("Imagini",exact=True).click()
    picker.value.set_files(uploads)
    expect(page.locator(".ig-count")).to_have_text("1 / 2")
    page.get_by_title("Imaginea următoare").click()
    expect(page.locator(".ig-count")).to_have_text("2 / 2")
    if os.getenv("ESA_QA_SNAPSHOTS"):
        page.screenshot(path=".qa/ig-editor.png")
    page.set_viewport_size({"width":390,"height":844})
    expect(page.locator(".ig-frame")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    if os.getenv("ESA_QA_SNAPSHOTS"):
        page.screenshot(path=".qa/ig-mobile.png",full_page=True)
    page.set_viewport_size({"width":1280,"height":850})
    page.locator("textarea").fill("x"*2201)
    expect(page.get_by_text("Publică acum",exact=True)).to_be_disabled()
    page.locator("textarea").fill("Test Instagram cu două imagini")
    click("Programează")
    expect(dialog).to_contain_text("contul Instagram @firma_test")
    page.locator('[type="datetime-local"]').fill(local.strftime("%Y-%m-%dT%H:%M"))
    click("Confirm programarea")
    page.wait_for_selector(".postrow .SCHEDULED")
    expect(page.locator(".postrow .instagram-icon")).to_have_count(1)
    print("Instagram setup, disconnected draft, OAuth (simulated), carousel, mobile, limits and scheduling OK")
