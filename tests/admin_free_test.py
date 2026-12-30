"""Admin panel: "Make Claude free for everyone" switch, per-player "Make plan free" button, and the Claude costs card
(this month's real cost by feature and model, top players, the app-wide monthly limit, what the plan includes)."""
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
                      {"id": 2, "username": "amigo", "display_name": "Amigo", "created_at": "2026-01-01 00:00:00", "last_login": None, "is_admin": False, "shares": 0, "invite_label": None, "plan_active": False, "plan_until": None, "plan_source": None, "plan_uses": None, "mp_status": None, "mp_email": None, "uses_month": 0, "cost_month_mxn": 34.5, "plan_free": S["free"]}],
            "plan": {"price_mxn": 99, "allow": {"smart": 60, "smart_plus": 40, "advice": 20, "compare": 5, "explain": 10, "photo": 60}, "mp_enabled": False, "free_all": S["free_all"]},
            "costs": {"month": "2026-12", "total_mxn": 123.45, "total_usd": 6.2, "paused": False, "limit_mxn": 0, "net_per_sub_mxn": 76.7, "fair_cap_mxn": 69.03, "fx_mxn": 19.9,
                      "by_feature": [{"name": "smart_plus", "calls": 300, "in_tok": 600000, "out_tok": 27000, "mxn": 100.0}, {"name": "smart", "calls": 900, "in_tok": 1800000, "out_tok": 81000, "mxn": 23.45}],
                      "by_model": [{"name": "claude-sonnet-5-6", "calls": 200, "in_tok": 400000, "out_tok": 18000, "mxn": 95.0}],
                      "top_users": [{"id": 2, "name": "Amigo", "uses": 30, "mxn": 34.5}]},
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
    card = pg.locator("#costCard").inner_text()
    ok("MX$123.45" in card and "Smart+ games" in card and "claude-sonnet-5-6" in card and "Amigo" in card and "50%" in card and "MX$69.03" in card,
       f"costs card: total, by feature, by model, top player with share of the fair-use ceiling: {card[:200]}")
    pg.fill("#limitMxn", "500"); pg.locator("#costCard button", has_text="Save").first.click(); pg.wait_for_timeout(500)
    ok(posts[-1] == {"action": "set_claude_limit", "mxn": 500}, f"saving the monthly limit: {posts[-1]}")
    pg.fill("[data-allow='smart_plus']", "20"); pg.locator("#costCard button", has_text="Save allowances").click(); pg.wait_for_timeout(500)
    ok(posts[-1].get("action") == "set_allowances" and posts[-1]["allow"]["smart_plus"] == 20 and posts[-1]["allow"]["smart"] == 60, f"saving what the plan includes: {posts[-1]}")
    pg.evaluate("setView('people')"); pg.wait_for_timeout(300)
    ok(pg.locator(".item", has_text="Amigo").locator("text=costing MX$34.50").count() == 1, "each player's cost this month")
    ok(pg.locator(".item", has_text="David").locator("button", has_text="Make plan free").count() == 0, "no free button on admins")
    pg.locator(".item", has_text="Amigo").locator("button", has_text="Make plan free").click(); pg.wait_for_timeout(600)
    ok(posts[-1] == {"action": "set_free", "user_id": 2, "on": True} and pg.locator(".item", has_text="Amigo").locator("text=Free, no end date, no limit").count() == 1, "per-player free plan")
    b.close()
print("errors", errs)
if bad: print("FAIL " + "; ".join(bad))
