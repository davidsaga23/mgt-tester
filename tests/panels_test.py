"""Match panels (Dec 28 feedback): no 'Opponent's turn' tray (the casting animation shows the AI's plays), the AI's
reason sits in the top bar, waiting triggers are one window you swipe through (or hide), and choices like X are
picked in an in-game box instead of the browser's typing box."""
from playwright.sync_api import sync_playwright
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_context(viewport={"width": 1366, "height": 768}, service_workers='block').new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    dialogs = []; pg.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("""() => { cacheCard({ name: 'Grow Hydra', type_line: 'Creature — Hydra', mana_cost: '{X}{G}', cmc: 1, power: '0', toughness: '0', oracle_text: 'This creature enters with X +1/+1 counters on it.', colors: ['G'], keywords: [], color_identity: ['G'] });
      cacheCard({ name: 'Forest', type_line: 'Basic Land — Forest', mana_cost: '', cmc: 0, oracle_text: '({T}: Add {G}.)', colors: [], keywords: [], color_identity: ['G'], produced_mana: ['G'] }); }""")
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1300)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    pg.evaluate("""() => { const c = aiGame.player.library.find(x => !aiIsLand(x));
      aiGame.aiPlays = [{ name: c.name, token: false, note: 'Cast for {2}' }]; aiGame.playsSeen = false;
      aiGame.aiSay = { text: 'Attack with everything while you are at a safe life total.', t: Date.now() };
      aiGame.reminders = ['you gain 1 life.', 'you gain 2 life.', 'you gain 3 life.'].map(t => ({ label: 'Upkeep', name: c.name, text: t, actions: aiParseEffect('player', c, t, {}), src: c, ctx: {} }));
      aiRender(); }""")
    pg.wait_for_timeout(300)
    ok(not pg.evaluate("!!document.querySelector('#arena .ar-reveal')"), "no 'Opponent's turn' tray")
    ok(pg.evaluate("!!document.querySelector('#arena .ar-top .ar-say-slot .ar-ai-say')"), "the AI's reason is in the top bar")
    r = pg.evaluate("({ windows: document.querySelectorAll('#arena .ar-trig-float').length, slides: document.querySelectorAll('#arena .ar-trig-row .ar-trigger').length, n: document.querySelector('#arena .ar-trig-n')?.textContent })")
    ok(r == {'windows': 1, 'slides': 3, 'n': '1 of 3'}, f"one trigger window with three slides: {r}")
    pg.click("#arena .ar-trig-nav button:last-child"); pg.wait_for_timeout(700)
    ok(pg.evaluate("document.querySelector('#arena .ar-trig-n').textContent") == '2 of 3', "the arrow moves to the next trigger")
    pg.evaluate("arLogOpen = true; aiRender()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("getComputedStyle(document.querySelector('#aiLogBox .log-entry')).userSelect") == 'text', "game log text can be selected and copied")
    pg.evaluate("arLogOpen = false; aiRender()")
    life = pg.evaluate("aiGame.player.life")
    pg.evaluate("document.querySelectorAll('#arena .ar-trig-row .ar-trigger')[1].querySelector('button.go').click()"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.player.life") == life + 2 and pg.evaluate("aiGame.reminders.length") == 2, "resolving the shown trigger resolves that one first (+2 life)")
    pg.click("#arena .ar-trig-min"); pg.wait_for_timeout(200)
    ok(pg.evaluate("!document.querySelector('#arena .ar-trig-float') && !!document.querySelector('#arena .ar-trig-pill')"), "the – button tucks the window into a small '2 triggers waiting' button")
    pg.click("#arena .ar-trig-pill"); pg.wait_for_timeout(200)
    ok(pg.evaluate("!!document.querySelector('#arena .ar-trig-float')"), "and tapping it brings the window back")
    pg.evaluate("""() => { const mk = n => ({ name: n, uid: uid(), tapped: false, counters: 0, minus: 0, other: {} }); aiGame.reminders = [];
      aiGame.player.battlefield = [mk('Forest'), mk('Forest'), mk('Forest')]; aiGame.player.hand.push(mk('Grow Hydra')); aiGame.player.identity = ['G']; aiRender(); }""")
    pg.evaluate("aiPlayerPlayCard(aiGame.player.hand.find(c => c.name === 'Grow Hydra').uid)"); pg.wait_for_timeout(300)
    ok(pg.evaluate("arAskOpen() && document.getElementById('arAskNum').value") == '2', "casting an X spell opens a number box (most you can pay: 2)")
    pg.click("#arAsk .ask-num button:first-child"); pg.click("#arAsk .ask-ok"); pg.wait_for_timeout(500)
    r = pg.evaluate("(() => { const h = aiGame.player.battlefield.find(c => c.name === 'Grow Hydra'); return h ? h.counters : null; })()")
    ok(r == 1 and not dialogs, f"X = 1 picked with the − button: the Hydra enters with 1 counter, no browser pop-up: {r} {dialogs}")
    b.close()
print("errors", errs)
if errs: print("FAIL page errors: " + "; ".join(errs[:3]))
