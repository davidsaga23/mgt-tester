"""'Send this game to Claude' (Dec 28): from the match menu or the end screen, the note, board and full log go to
api/engine_reports.php as one game report."""
from playwright.sync_api import sync_playwright
import json, re
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)
sent = []
def handle(route):
    if route.request.method == 'POST': sent.append(json.loads(route.request.post_data or '{}'))
    route.fulfill(body=json.dumps({"ok": True, "issue_number": 7}), content_type='application/json')
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_context(viewport={"width": 1280, "height": 860}, service_workers="block").new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r".*/api/engine_reports\.php.*"), handle)
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    pg.evaluate("auth = null; aiSendGame()"); pg.wait_for_timeout(200)
    ok(not pg.evaluate("!!document.getElementById('aiReport')"), "signed out: no dialog (a message asks you to sign in)")
    pg.evaluate("auth = { token: 'x', user: { username: 'tester', display_name: 'Tester' } }")
    pg.evaluate("arMenu({ stopPropagation() {} })"); pg.wait_for_timeout(200)
    pg.click("#arMenuPop button:has-text('Send this game to Claude')"); pg.wait_for_timeout(200)
    ok(pg.evaluate("!!document.getElementById('aiReport')"), "the match menu opens the send dialog")
    pg.fill("#aiRepNote", "The AI destroyed my creature on turn 2 for no reason")
    pg.click("#aiRepSend"); pg.wait_for_timeout(500)
    g = (sent[-1] if sent else {}).get('game', {})
    ok(g.get('note', '').startswith('The AI destroyed') and len(g.get('log', [])) >= 2 and 'Battlefield:' in g.get('board', '') and 'Hand:' in g.get('board', ''), f"note, log and board are sent: {list(g.keys())}, {len(g.get('log', []))} lines")
    ok(not any('<' in l for l in g.get('log', [])), "log lines are plain text")
    ok(not pg.evaluate("!!document.getElementById('aiReport')"), "the dialog closes after sending")
    pg.evaluate("aiGame.player.life = 0; aiCheckState(); aiRender()"); pg.wait_for_timeout(300)
    pg.evaluate("document.querySelector('.ov-send').click()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("!!document.getElementById('aiReport')"), "the end screen link opens it too")
    b.close()
print("errors", errs)
if errs: print("FAIL page errors: " + "; ".join(errs[:3]))
