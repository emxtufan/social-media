"""Run against the isolated QA server on 5193. Never sends posts."""
from playwright.sync_api import sync_playwright,expect
import uuid
from pathlib import Path
import os

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome",headless=True)
    page = browser.new_page(viewport={"width":1440,"height":920})
    page.set_default_timeout(6000)
    errors=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.on("response", lambda r: print(r.status,r.url[:70]) if r.status>=400 else None)
    def snap(name):
        page.wait_for_timeout(450)
        page.screenshot(path=f".qa/{name}.png",full_page=True)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    def click(label):
        page.get_by_text(label,exact=True).first.click()
    try:
        page.goto("http://localhost:5193")
        page.wait_for_selector("form")
        snap("login")
        email=uuid.uuid4().hex+"@example.org"
        page.locator('[name=name]').fill("Ana Test")
        page.locator('[name=workspace]').fill("ESA Coder Solutions")
        page.locator('[name=email]').fill(email)
        password=uuid.uuid4().hex
        page.locator('[name=password]').fill(password)
        click("Creează contul")
        page.wait_for_selector(".welcome")
        snap("dashboard")
        page.locator("aside").get_by_text("Creează postare").click()
        text="O idee pentru luna viitoare. Test local."
        page.locator("textarea").fill(text)
        expect(page.locator(".posttext").get_by_text(text,exact=True)).to_be_visible()
        page.wait_for_selector(".composer small")
        page.wait_for_timeout(800)
        snap("editor")
        click("Salvează draft")
        page.wait_for_selector(".postrow")
        page.reload()
        page.wait_for_selector(".postrow")
        page.get_by_title("Duplică").click()
        expect(page.locator("textarea")).to_have_value(text)
        page.locator("textarea").fill("Altă idee modificată")
        click("Salvează draft")
        expect(page.locator(".postrow")).to_have_count(2)
        click("Calendar")
        click("Săptămână")
        expect(page.locator(".day")).to_have_count(7)
        click("Conturi conectate")
        click("Conectează un cont")
        expect(page.get_by_role('dialog')).to_be_visible()
        page.get_by_role('dialog').get_by_role("button",name="Profil personal").click()
        expect(page.locator(".toast")).to_contain_text("Configureaza-LinkedIn.cmd")
        page.keyboard.press("Escape")
        page.get_by_title("Mod întunecat").click()
        page.set_viewport_size({"width":390,"height":844})
        page.get_by_title("Meniu",exact=True).click()
        page.locator("nav").get_by_text("Drafturi").click()
        snap("mobile")
        page.locator(".postlink").first.click()
        page.wait_for_selector(".preview")
        snap("mobile-editor")
        page.set_viewport_size({"width":1440,"height":920})
        click("Setări")
        click("Spațiu nou")
        page.locator('[name=name]').fill("Alt spațiu")
        click("Creează spațiul")
        expect(page.locator(".space")).to_contain_text("Alt spațiu")
        expect(page.locator(".postrow")).to_have_count(0)
        page.get_by_title("Ieși din cont").click()
        page.locator('[name=email]').fill(email)
        page.locator('[name=password]').fill(password)
        click("Autentifică-te")
        page.wait_for_selector(".welcome")
        assert not errors, errors
        print("Browser OK")
    except Exception:
        print(errors)
        snap("error")
        raise
    finally:
        browser.close()

