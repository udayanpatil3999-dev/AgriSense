"""Run manually with Edge, signed out, using public field samples only."""
from playwright.sync_api import sync_playwright
import json
from pathlib import Path

with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="msedge")
    page=browser.new_page(viewport={"width":1366,"height":900})
    page.set_default_timeout(30000)
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto("https://agrisense-research.streamlit.app/",wait_until="domcontentloaded",timeout=90000)
    print(page.url)
    app=page.frame_locator('iframe[src*="/~/"]')
    app.get_by_text("Field photo",exact=True).wait_for(timeout=90000)
    app.get_by_text("Field photo",exact=True).click()
    app.get_by_role("button",name="Analyse",exact=True).click()
    app.get_by_text("JSON ↓",exact=True).first.wait_for()
    with page.expect_download() as download:
        app.get_by_text("JSON ↓",exact=True).first.click()
    report=json.loads(Path(download.value.path()).read_text(encoding="utf8"))
    assert report["mode"]=="demo" and report["condition"] and "image" not in report
    print(report["condition"],report["mode"])
    app.get_by_role("tab",name="Field guide").click()
    app.get_by_text("33 / 33",exact=True).wait_for()
    app.get_by_role("textbox",name="Search").fill("cotton_healthy")
    app.get_by_role("textbox",name="Search").press("Enter")
    app.get_by_text("1 / 33",exact=True).wait_for()
    app.get_by_role("tab",name="Research").click()
    app.get_by_text("Pending training",exact=True).wait_for()
    assert not errors,errors
    print("Community Cloud smoke passed")
    app.get_by_role("tab",name="Scan a leaf").click()
    app.get_by_text("Drop or choose a photo",exact=True).first.click()
    app.locator('input[type=file]').set_input_files('frontend/assets/Cottonfieldindia.jpg')
    app.get_by_role("button",name="Analyse",exact=True).click(timeout=60000)
    app.get_by_text("JSON ↓",exact=True).first.wait_for()
    for name,tab in [("मराठी","पान तपासा"),("हिन्दी","पत्ती जाँचें"),("English","Scan a leaf")]:
        app.get_by_role("combobox",name="Language").click()
        app.get_by_role("option",name=name,exact=True).click()
        app.get_by_role("tab",name=tab).wait_for()
        app.get_by_text("JSON ↓",exact=True).first.wait_for()
    page.set_viewport_size({"width":375,"height":812})
    app.get_by_role("tab",name="Scan a leaf").wait_for()
    assert not errors,errors
    print("Upload and translation checks passed")
