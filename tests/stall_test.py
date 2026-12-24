"""Stall guard: a crash in the AI's end step hands the turn back to the player within ~10 s and sends one report; waiting on your blocks is never treated as a stall."""
from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad, posts = [], [], []
def handle(route):
    posts.append(json.loads(route.request.post_data or '{}'))
    route.fulfill(status=200, content_type='application/json', body=json.dumps({"ok": True}))
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_context(viewport={"width": 1280, "height": 900}, service_workers="block").new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/engine_reports.php*", handle)
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("auth = { token: 't', user: { id: 1 } }; activateTab('draw'); aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    # 1. waiting on the player's blocks must not trip the guard
    pg.evaluate("aiGame.activePlayer = 'ai'; aiGame.step = 'combat'; aiGame.mode = 'block'; aiRender()"); pg.wait_for_timeout(11000)
    if pg.evaluate("aiGame.activePlayer") != 'ai': bad.append('the guard fired while waiting on your blocks')
    # 2. a crash in the AI's end step
    pg.evaluate("""() => { aiGame.mode = null; const orig = window.aiFireTriggers; window.aiFireTriggers = function (ev, ...rest) { if (ev === 'end') { window.aiFireTriggers = orig; aiFireTriggers = orig; throw new Error('Paradox test crash'); } return orig(ev, ...rest); }; aiFireTriggers = window.aiFireTriggers;
      aiGame.activePlayer = 'ai'; setTimeout(() => aiFinishTurn(), 0); }""")
    pg.wait_for_timeout(13000)
    r = pg.evaluate("({ active: aiGame.activePlayer, log: aiGame.log.slice(-6).map(l => l.msg) })")
    print("after stall", json.dumps(r)[:400]); print("reports", len(posts), (posts[0].get('did') or '')[:160] if posts else None)
    if r['active'] != 'player': bad.append('the turn was not handed back after the stall')
    if len(posts) != 1 or 'Paradox test crash' not in posts[0].get('did', ''): bad.append('stall report missing or without the error')
    if bad: print("FAIL " + "; ".join(bad))
    b.close()
print("errors", [e for e in errs if 'Paradox test crash' not in e])
