"""First time in Play vs AI (Dec 28): a beginner precon is preselected for the AI (not a mirror match), a spotlight
tour explains the board once, coach tips appear once each at the right moment, it's remembered with the player's
data, and 'Replay the tutorial' brings it back."""
from playwright.sync_api import sync_playwright
import json, re
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)
LIST = {"ok": True, "decks": [{"code": "C21", "fileName": "LoreholdLegacies_C21", "name": "Lorehold Legacies", "releaseDate": "2021-04-23"},
                              {"code": "SCD", "fileName": "FirstFlight_SCD", "name": "First Flight", "releaseDate": "2022-12-02"}]}
def precons(route):
    u = route.request.url
    if 'list=1' in u: return route.fulfill(body=json.dumps(LIST), content_type='application/json')
    cards = [{"name": "Isperia, Supreme Judge", "qty": 1, "type": "Legendary Creature", "isCommander": True}] + [{"name": "Plains", "qty": 20, "type": "Basic Land"}, {"name": "Island", "qty": 19, "type": "Basic Land"}]
    route.fulfill(body=json.dumps({"ok": True, "deck": {"name": "First Flight", "code": "SCD", "releaseDate": "2022-12-02", "cards": cards}}), content_type='application/json')
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_context(viewport={"width": 1366, "height": 820}, service_workers='block').new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r".*/api/precons\.php.*"), precons)
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.evaluate("localStorage.removeItem('mtg_mtu_seen')"); pg.reload(); pg.wait_for_timeout(1000)
    ok(pg.evaluate("!state.mtu || !state.mtu.tour"), "a new player hasn't seen the match tour")
    pg.evaluate("apiStatus.available = true; activateTab('draw')"); pg.evaluate("aiPickOpponentDeck()"); pg.wait_for_timeout(1200)
    r = pg.evaluate("({ foe: aiFriendDeck && aiFriendDeck.name, sel: aiSelectedDeckId, tip: document.getElementById('aiPreconInfo')?.textContent || '' })")
    ok(r['foe'] == 'First Flight' and r['sel'] == 'precon:FirstFlight_SCD' and 'First game tip' in r['tip'], f"the AI gets a beginner precon instead of a mirror match: {r}")
    pg.evaluate("aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(1100)
    ok(pg.evaluate("!!document.getElementById('mtuTour')"), "after keeping your hand the tour starts")
    seen = []
    for k in range(12):
        t = pg.evaluate("document.querySelector('.mtu-bubble b')?.textContent")
        if not t: break
        seen.append(t)
        if pg.evaluate("!!document.querySelector('.mtu-hole')"):
            inside = pg.evaluate("(() => { const h = document.querySelector('.mtu-hole').getBoundingClientRect(); return h.width > 20 && h.height > 20; })()")
            if not inside: bad.append('a spotlight with no size: ' + t)
        if t == "You're ready": break
        pg.click(".mtu-btns .go"); pg.wait_for_timeout(250)
    ok(seen[0] == 'Welcome to your first match' and 'Your life' in seen and 'Your hand' in seen and 'The big button' in seen and seen[-1] == "You're ready", f"the tour walks through the board: {seen}")
    pg.click(".mtu-btns .go"); pg.wait_for_timeout(600)
    r = pg.evaluate("({ open: !!document.getElementById('mtuTour'), tour: state.mtu.tour, saved: JSON.parse(localStorage.getItem('mtg_state_v2') || '{}').mtu })")
    ok(not r['open'] and r['tour'] and r['saved'] and r['saved']['tour'], f"Start playing closes it and it's saved with your data: {r}")
    # a coach tip at the right moment: a land in hand on your turn
    pg.evaluate("""() => { const P = aiGame.player; if (!P.hand.some(aiIsLand)) P.hand.push(P.library.find(aiIsLand)); P.landPlayed = false; aiGame.step = 'main1'; aiRender(); }"""); pg.wait_for_timeout(400)
    r = pg.evaluate("({ k: document.getElementById('mtuTip')?.dataset.k, text: document.querySelector('#mtuTip p')?.textContent || '' })")
    ok(r['k'] == 'land' and 'one land each turn' in r['text'], f"a tip points at a land in your hand: {r}")
    pg.evaluate("aiPlayerPlayCard(aiGame.player.hand.find(aiIsLand).uid)"); pg.wait_for_timeout(400)
    ok(pg.evaluate("document.getElementById('mtuTip')?.dataset.k !== 'land' && state.mtu.tips.land === true"), "playing the land hides that tip for good")
    if pg.evaluate("!!document.getElementById('mtuTip')"): pg.click("#mtuTip button"); pg.wait_for_timeout(200)
    k2 = pg.evaluate("Object.keys(state.mtu.tips)")
    ok(len(k2) >= 1, f"tips seen are remembered: {k2}")
    # a second match: no tour, no new opponent pick
    pg.evaluate("aiEndGame()"); pg.wait_for_timeout(200); pg.evaluate("aiFriendDeck = null; aiSelectedDeckId = state.decks[0].id; aiPickOpponentDeck()"); pg.wait_for_timeout(500)
    ok(pg.evaluate("!aiFriendDeck"), "the beginner opponent is only preselected the first time")
    pg.evaluate("aiStartGame()"); pg.wait_for_timeout(1300); pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(1100)
    ok(not pg.evaluate("!!document.getElementById('mtuTour')"), "the tour doesn't come back in the next match")
    pg.evaluate("mtuReplay()"); pg.wait_for_timeout(400)
    ok(pg.evaluate("!!document.getElementById('mtuTour') && Object.keys(state.mtu.tips).length === 0"), "Replay the tutorial shows the tour again and resets the tips")
    pg.click(".mtu-skip"); pg.wait_for_timeout(300)
    ok(not pg.evaluate("!!document.getElementById('mtuTour')") and pg.evaluate("state.mtu.tour"), "Skip tour closes it")
    b.close()
print("errors", errs)
if errs: print("FAIL page errors: " + "; ".join(errs[:3]))
