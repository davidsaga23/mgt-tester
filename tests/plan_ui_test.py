"""Profile → Claude plan box (free, paid, admin, Mercado Pago subscribe), and the Smart opponent stepping aside without the plan."""
from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
def ok(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c: bad.append(m)
ALLOW = {"smart": 60, "smart_plus": 40, "advice": 20, "compare": 5, "explain": 10, "photo": 60}
PLAN = {"signed_in": True, "paid": False, "admin": False, "until": None, "source": None, "used": 0, "allow": ALLOW, "used_by": {k: 0 for k in ALLOW}, "fair": None,
        "price_mxn": 49, "app_paused": False, "mp_enabled": True, "mp_status": None}
state = {"plan": dict(PLAN), "sub": None}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_context(viewport={"width": 390, "height": 844}, service_workers="block").new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    def billing(route, request=None):
        if route.request.method == "POST":
            body = json.loads(route.request.post_data or "{}")
            if body.get("action") == "subscribe":
                state["sub"] = body
                return route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "checkout": "http://localhost:8787/?mpcheckout=1"}))
        route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "plan": state["plan"]}))
    pg.route("**/billing.php*", billing)
    pg.route("**/decks.php*", lambda r, q=None: r.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "shares": []})))
    pg.route("**/ai_opponent.php*", lambda r, q=None: r.fulfill(status=402, content_type="application/json", body=json.dumps({"ok": False, "error": "Claude features need the paid plan.", "code": "plan_required"})))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("auth = { token: 'a'.repeat(64), user: { id: 2, username: 'amigo', display_name: 'Amigo', is_admin: false } }; openProfile()"); pg.wait_for_timeout(800)
    box = pg.locator("#planBox")
    ok("MX$49/month" in box.inner_text() and "60 Smart games, 40 Smart+ games" in box.inner_text() and "classic opponent are free" in box.inner_text() and box.locator("#planEmail").count() == 1,
       f"free: what is free, the price, what the plan includes, and the Mercado Pago email box: {box.inner_text()[:200]}")
    pg.fill("#planEmail", "amigo@example.com"); pg.locator("#planBtn").click(); pg.wait_for_timeout(1200)
    ok(state["sub"] == {"action": "subscribe", "email": "amigo@example.com"} and "mpcheckout=1" in pg.url, f"subscribe sends the email and opens the checkout: {state['sub']} {pg.url}")
    state["plan"] = dict(PLAN, paid=True, until="2027-01-27 23:00:00", source="mercadopago", mp_status="authorized", used=37,
                         used_by=dict(PLAN["used_by"], smart=12, smart_plus=3), fair={"used_mxn": 11.2, "cap_mxn": 32.06, "pct": 34})
    pg.goto("http://localhost:8787/?billing=return"); pg.wait_for_timeout(500)
    pg.evaluate("auth = { token: 'a'.repeat(64), user: { id: 2, username: 'amigo', display_name: 'Amigo', is_admin: false } }; planOnReturn()"); pg.wait_for_timeout(1500)
    pg.wait_for_timeout(800); txt = pg.evaluate("(document.getElementById('planBox')||{}).textContent || ''"); print("box", pg.evaluate("(document.getElementById('planBox')||{}).innerHTML"))
    ok("Active" in txt and "Smart games12 of 60" in txt and "Smart+ games3 of 40" in txt and "Fair use34%" in txt and pg.locator("#planBox button", has_text="Cancel subscription").count() == 1 and "billing=return" not in pg.url, f"back from Mercado Pago: active plan, usage, cancel button: {txt[:140]}")
    state["plan"] = dict(PLAN, admin=True, paid=True, allow=None, used=5)
    pg.evaluate("renderProfile()"); pg.wait_for_timeout(600)
    ok("Unlimited" in pg.locator("#planBox").inner_text(), "admin: unlimited")
    pg.evaluate("closeProfile()")
    # Smart opponent without the plan: classic AI takes over, with a clear message
    pg.evaluate("activateTab('draw'); aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep(); localStorage.setItem('mtg_ai_level','smart'); window._lvl = typeof aiOppLevel === 'function' ? aiOppLevel() : null")
    r = pg.evaluate("""async () => { const orig = window.aiSmartOn; window.aiSmartOn = () => true; aiSmartOn = window.aiSmartOn;
        const res = await aiSmartAsk('main', [{ id: 'pass', action: 'x' }]); return { res, off: !!aiGame.smartOff, toast: (document.getElementById('toast')||{}).textContent || '' }; }""")
    ok(r['res'] is None and r['off'] and 'Claude plan' in r['toast'], f"Smart opponent without the plan steps aside with a message: {r}")
    # Smart+ games used up: the server plays the game as Smart and says so; the first choice of a main phase is flagged
    sent = []
    pg.unroute("**/ai_opponent.php*")
    pg.route("**/ai_opponent.php*", lambda r, q=None: (sent.append(json.loads(r.request.post_data)), r.fulfill(status=200, content_type="application/json",
             body=json.dumps({"ok": True, "choice": "pass", "ids": [], "pairs": [], "why": "Holding up mana.", "downgraded": True}))))
    r = pg.evaluate("""async () => { aiGame.smartOff = false; aiGame.downgradeNoted = false; aiGame.smartMainPhase = null; aiGame.step = 'main1';
        await new Promise(res => aiSmartMain([], res)); await new Promise(res => aiSmartMain([], res));
        return { toast: (document.getElementById('toast')||{}).textContent || '', noted: !!aiGame.downgradeNoted }; }""")
    ok(r['noted'] and 'played as Smart' in r['toast'].replace('plays this game as Smart', 'played as Smart'), f"Smart+ used up: a one-time message that this game plays as Smart: {r}")
    ok([b.get("first") for b in sent] == [True, False], f"the first choice of a main phase is flagged, the next isn't: {[b.get('first') for b in sent]}")
    b.close()
print("errors", errs)
if bad: print("FAIL " + "; ".join(bad))
