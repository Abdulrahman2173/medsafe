"""End-to-end browser check: counter (patient + staff) and admin dashboard against a running API.
Env: API, COUNTER_URL, DASH_URL, DEVICE_TOKEN, ADMIN_EMAIL, ADMIN_PW, STAFF_EMAIL, STAFF_PW, OUT"""
import os, sys
from playwright.sync_api import sync_playwright

E = os.environ
OUT = E.get("OUT", "docs/screenshots")
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    # ---- patient counter (tablet) ----
    ctx = b.new_context(viewport={"width": 1100, "height": 800}, locale="ar-EG")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(E["COUNTER_URL"])
    pg.evaluate("t => localStorage.setItem('deviceToken', t)", E["DEVICE_TOKEN"])
    pg.evaluate("() => { localStorage.setItem('mode','patient'); localStorage.setItem('lang','ar'); }")
    pg.goto(E["COUNTER_URL"])
    pg.screenshot(path=f"{OUT}/counter-1-language.png")
    pg.get_by_role("button", name="العربية").first.click()
    pg.wait_for_selector("text=هل تسمح بحفظ")
    pg.screenshot(path=f"{OUT}/counter-2-consent.png")
    pg.get_by_role("button", name="لا، لا تحفظ").click()
    pg.wait_for_selector(".tile")
    assert pg.locator(".tile").count() == 15, "15 buttons"
    pg.locator(".tile").nth(0).click(); pg.locator(".tile").nth(2).click()
    assert pg.locator(".tile.on").count() == 2
    assert pg.evaluate("document.documentElement.dir") == "rtl"
    pg.screenshot(path=f"{OUT}/counter-3-buttons.png")
    pg.get_by_role("button", name="تأكيد").click()
    pg.wait_for_selector(".sum")
    pg.screenshot(path=f"{OUT}/counter-4-summary.png")
    pg.get_by_role("button", name="تأكيد").click()
    pg.wait_for_selector("#replies", state="attached")
    # ---- staff replies ----
    sctx = b.new_context(viewport={"width": 1000, "height": 700})
    sp = sctx.new_page()
    sp.on("pageerror", lambda e: errs.append(str(e)))
    sp.goto(E["COUNTER_URL"])
    sp.evaluate("() => localStorage.setItem('mode','staff')")
    sp.goto(E["COUNTER_URL"])
    sp.get_by_label("Email").fill(E["STAFF_EMAIL"]); sp.get_by_label("Password").fill(E["STAFF_PW"])
    sp.get_by_role("button", name="OK").click()
    sp.wait_for_selector(".card")
    sp.get_by_label("Reply").fill("من فضلك انتظر لحظة")
    sp.screenshot(path=f"{OUT}/counter-5-staff.png")
    sp.get_by_role("button", name="Send").click()
    pg.wait_for_selector(".reply", timeout=8000)   # real-time delivery over WebSocket
    assert "انتظر" in pg.inner_text(".reply")
    pg.screenshot(path=f"{OUT}/counter-6-reply.png")
    # ---- dashboard ----
    dctx = b.new_context(viewport={"width": 1280, "height": 800})
    dp = dctx.new_page()
    dp.on("pageerror", lambda e: errs.append(str(e)))
    dp.goto(E["DASH_URL"] + "/login")
    dp.get_by_label("Email").fill(E["ADMIN_EMAIL"]); dp.get_by_label("Password").fill(E["ADMIN_PW"])
    dp.get_by_role("button", name="Sign in").click()
    dp.wait_for_selector("text=Registered users")
    dp.wait_for_timeout(800)
    dp.screenshot(path=f"{OUT}/dashboard-1-overview.png")
    for path, txt, shot in [("/medications", "Alphaprofen", "2-medications"), ("/audit", "auth.login", "3-audit"), ("/safety", "Safety Analytics", "4-safety"), ("/interactions", "SYNTHETIC", "5-interactions")]:
        dp.get_by_role("link", name={"/medications": "Medication Database", "/audit": "Audit Logs", "/safety": "Safety Analytics", "/interactions": "Interaction Data"}[path]).click()
        dp.wait_for_selector(f"text={txt}")
        dp.wait_for_timeout(500)
        dp.screenshot(path=f"{OUT}/dashboard-{shot}.png")
    b.close()
print("BROWSER E2E OK; page errors:", errs)
sys.exit(1 if errs else 0)
