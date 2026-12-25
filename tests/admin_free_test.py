"""Admin panel: "Make Claude free for everyone" switch and per-player "Make plan free" button."""
from playwright.sync_api import sync_playwright
import json
errs, bad, posts = [], [], []
def ok(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c: bad.append(m)
S = {"free_all": False, "free": False}
def data():
    return {"ok": True, "me": {"id": 1, "username": "david", "display_name": "David", "is_admin": True}, "site_url": "http://x", "invite_valid_days": 30, "invites": [],
            "users": [{"id": 1, "username": "david", "display_name": "David", "created_at": "2026-01-01 00:00:00", "last_login": None, "is_admin": True, "shares": 0, "invite_label": None, "plan_active": False, "plan_until": None, "plan_source": None, "plan_uses": None, "mp_status": None, "mp_email": None, "uses_month": 3, "plan_free": False},
                      {"id": 2, "username": "amigo", "display_name": "Amigo", "created_at": "2026-01-01 00:00:00", "last_login": None, "is_admin": False, "shares": 0, "invite_label": None, "plan_active": False, "plan_until": None, "plan_source": None, "plan_uses": None, "mp_status": None, "mp_email": None, "uses_month": 0, "plan_free": S["free"]}],
            "plan": {"price_mxn": 49, "monthly_uses": 100, "mp_enabled": False, "free_all": S["free_all"]},
            "stats": {"users": 2, "waiting": 0, "used": 0, "shared_decks": 0, "cards_cached": 0, "photo_lookups_24h": 0, "comparisons_24h": 0}}
def handle(route, request=None):
    if route.request.method == "POST":
        b = json.loads(route.request.post_data); posts.append(b)
        if b["action"] == "set_free_all": S["free_all"] = b["on"]
        if b["action"] == "set_free": S["free"] = b["on"]
        return route.fulfill(status=200, content_type="application/json", body='{"ok":true}')
    route.fulfill(status=200, content_type="application/json", body=json.dumps(data()))
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_context(viewport={"width": 390, "height": 844}, service_workers="block").new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: d.accept())
    pg.route("**/admin.php*", handle)
    pg.goto("http://localhost:8787/"); pg.evaluate("localStorage.setItem('mtg_auth', JSON.stringify({ token: 'a'.repeat(64) }))")
    pg.goto("http://localhost:8787/admin/"); pg.wait_for_timeout(1000)
    pg.locator("#freeAllCard button", has_text="Make Claude free for everyone").click(); pg.wait_for_timeout(600)
    ok(posts and posts[-1] == {"action": "set_free_all", "on": True} and pg.locator("#freeAllCard", has_text="Free for everyone").count() == 1, "everyone switch turns on and shows it")
    pg.locator("#freeAllCard button", has_text="End free access").click(); pg.wait_for_timeout(600)
    ok(posts[-1] == {"action": "set_free_all", "on": False}, "and turns off")
    pg.evaluate("setView('people')"); pg.wait_for_timeout(300)
    ok(pg.locator(".item", has_text="David").locator("button", has_text="Make plan free").count() == 0, "no free button on admins")
    pg.locator(".item", has_text="Amigo").locator("button", has_text="Make plan free").click(); pg.wait_for_timeout(600)
    ok(posts[-1] == {"action": "set_free", "user_id": 2, "on": True} and pg.locator(".item", has_text="Amigo").locator("text=Free, no end date, no limit").count() == 1, "per-player free plan")
    b.close()
print("errors", errs)
if bad: print("FAIL " + "; ".join(bad))
