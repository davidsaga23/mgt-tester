"""Game records: a finished match is sent once with winner, reason, decks, commanders and log; leaving early after turn 3 is recorded as unfinished; the picker shows your record."""
from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad, posts = [], [], []
def handle(route):
    if route.request.method == 'POST':
        posts.append(json.loads(route.request.post_data or '{}'))
        route.fulfill(status=200, content_type='application/json', body=json.dumps({"ok": True, "id": len(posts)}))
    else:
        route.fulfill(status=200, content_type='application/json', body=json.dumps({"ok": True, "mine": {"classic": {"won": 2, "lost": 3, "other": 0}, "smart": {"won": 1, "lost": 0, "other": 0}}}))
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_context(viewport={"width": 1280, "height": 900}, service_workers="block").new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/ai_games.php*", handle)
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("auth = { token: 't', user: { id: 1 } }; activateTab('draw'); aiPickOpponentDeck()"); pg.wait_for_timeout(600)
    rec = pg.evaluate("document.getElementById('aiRecStats').textContent")
    print("record line:", rec)
    if 'Classic 2 won, 3 lost' not in rec: bad.append('picker record line missing')
    pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    pg.evaluate("aiGame.turn = 6; aiGame.ai.cmdDamage['Test Commander'] = 21; aiCheckState(); aiCheckState(); aiRender()"); pg.wait_for_timeout(500)
    print("posts after win:", len(posts), json.dumps({k: v for k, v in posts[0].items() if k != 'log'}) if posts else None, len(posts[0].get('log', [])) if posts else 0)
    if len(posts) != 1 or posts[0]['winner'] != 'player' or '21' not in posts[0]['reason'] or not posts[0]['log']: bad.append('finished match not recorded once correctly')
    pg.evaluate("aiEndGame()"); pg.wait_for_timeout(300)
    if len(posts) != 1: bad.append('a finished match was recorded twice')
    # leaving early after turn 3
    pg.evaluate("activateTab('draw'); aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep(); aiGame.turn = 4"); pg.wait_for_timeout(300)
    pg.evaluate("aiEndGame()"); pg.wait_for_timeout(400)
    print("posts after leaving:", len(posts), posts[-1].get('winner'), posts[-1].get('reason'))
    if len(posts) != 2 or posts[-1]['winner'] != 'none': bad.append('leaving early was not recorded as unfinished')
    if bad: print("FAIL " + "; ".join(bad))
    b.close()
print("errors", errs)
