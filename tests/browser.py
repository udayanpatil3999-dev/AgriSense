import os
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
 b=pw.chromium.launch(channel="msedge")
 p=b.new_page(viewport={"width":375,"height":800})
 p.set_default_timeout(40000)
 errors=[]
 p.on("pageerror",lambda e:errors.append(str(e)))
 p.on("console",lambda msg:print(msg.text[:120]) if msg.type=="error" else None)
 p.goto(os.getenv("SITE","http://127.0.0.1:8011"),timeout=90000)
 p.wait_for_selector("#state:has-text('Connected')")
 for a in p.locator("nav a").all(): a.click()
 assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
 p.click("#sample");p.click("#go")
 p.wait_for_timeout(700)
 print(p.inner_text("#message"),errors)
 p.wait_for_selector("#report")
 for lang in ["hi","mr","en"]:
    p.select_option("#lang",lang);p.wait_for_selector("html[lang="+lang+"]")
    assert p.is_visible("#preview") and p.is_visible("#report")
 p.set_viewport_size({"width":1366,"height":900})
 with p.expect_download():p.click("#json")
 if os.getenv("SITE"):
    print("Public report downloaded")
 else:
    p.fill("#feedback input","Demo test")
    p.click("#feedback button")
    p.wait_for_selector("#feedback output:has-text('Recorded')")
 p.select_option("#filter","Cotton")
 assert p.locator("#cards details").count()==16
 p.fill("#q","healthy")
 assert p.locator("#cards details").count()==1
 p.click("#help summary[data-t=settings]")
 for k in ["disconnect","test","connect","reset"]:
    p.click("#"+k)
    if k!="disconnect":p.wait_for_selector("#check:has-text('Connected')")
 p.reload();p.wait_for_timeout(1500);print(p.url,p.inner_text("#log")[:70],errors);p.wait_for_selector("#log pre")
 p.on("dialog",lambda d:d.accept())
 p.click("#delete")
 if os.getenv("SITE"):
    assert not errors,errors
    print("Live QA passed")
    quit()
 p.goto("http://127.0.0.1:8511")
 p.get_by_text("Two crops in focus",exact=True).first.wait_for(timeout=15000)
 assert not errors,errors
 print("Browser smoke passed")



