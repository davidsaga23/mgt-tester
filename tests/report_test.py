"""'Send to Claude' reports: modal from a card, trigger reminder button, support-check batch send."""
from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs, sent = [], []
def handle(route):
    body = json.loads(route.request.post_data or '{}'); sent.append(body)
    route.fulfill(status=200, content_type='application/json', body=json.dumps({"ok": True, "issue_number": 7, "merged": len(sent) > 1}))
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_context(viewport={"width": 1280, "height": 900}, service_workers="block").new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: d.accept())
    pg.route("**/engine_reports.php*", handle)
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("auth = { token: 'test', user: { id: 1, username: 'tester' } }")
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    name = pg.evaluate("aiGame.player.hand[0].name")
    # 1. card view button
    pg.evaluate(f"showCard({json.dumps(name)}, 'ai-preview')"); pg.wait_for_timeout(500)
    pg.click("text=Didn't work? Send to Claude"); pg.wait_for_timeout(300)
    pg.fill("#aiRepNote", "It should have drawn a card"); pg.screenshot(path="out/report_modal.png")
    pg.click("#aiRepSend"); pg.wait_for_timeout(600)
    print("after first send:", len(sent), pg.evaluate("document.getElementById('toast').textContent"), pg.evaluate("!!document.getElementById('aiReport')"))
    # 2. reminder button
    pg.evaluate("aiGame.reminders=[{label:'Enters', name: aiGame.player.hand[1].name, text:'you may do a thing', actions:[]}]; aiRender()"); pg.wait_for_timeout(200)
    pg.click(".ar-trigger-btns button.rep"); pg.wait_for_timeout(200); pg.click("#aiRepSend"); pg.wait_for_timeout(400)
    # 3. support check batch
    pg.evaluate("aiShowCoverage([state.decks[0].id])"); pg.wait_for_timeout(1500)
    pg.click("text=Send all gaps to Claude"); pg.wait_for_timeout(1500)
    print("sent", len(sent), json.dumps([{k: (v[:60] if isinstance(v, str) else v) for k, v in s.items()} for s in sent[:3]], indent=1))
    # signed out
    pg.evaluate("auth=null; document.getElementById('aiCov')?.remove(); aiReportCard('X','', 'test')")
    print("signed-out toast:", pg.evaluate("document.getElementById('toast').textContent"))
    b.close()
print("errors", errs)
if len(sent) < 3 or not sent[0].get('note'): print("FAIL report flow")
