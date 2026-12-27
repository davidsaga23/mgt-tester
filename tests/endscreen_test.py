"""End screen (Dec 27): crest, stats, MVP and Rematch; the playmat background is set."""
from playwright.sync_api import sync_playwright
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_page(viewport={"width": 1280, "height": 860})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ weave: getComputedStyle(document.documentElement).getPropertyValue('--ar-weave').includes('svg'), circle: getComputedStyle(document.getElementById('arena'), '::after').backgroundImage.includes('svg') })")
    ok(r == {'weave': True, 'circle': True}, f"the playmat cloth and summoning circle are drawn: {r}")
    pg.evaluate("""() => { const P = aiGame.player; const c = P.hand.find(x => !aiIsLand(x)) || P.hand[0]; aiRemove(P.hand, c); P.battlefield.push(c); window.mvpName = c.name;
      aiNoteMvp('player', c, 5); aiNoteMvp('player', c, 4); aiGame.turn = 9; aiGame.player.life -= 13; aiGame.ai.life -= 7; aiGame.ai.life = 0; aiCheckState(); aiRender(); }""")
    pg.wait_for_timeout(400)
    r = pg.evaluate("""({ win: !!document.querySelector('.ar-over.win'), title: document.querySelector('.ov-title')?.textContent,
      stats: [...document.querySelectorAll('.ov-stat')].map(e => e.querySelector('b').textContent + ' ' + e.querySelector('span').textContent),
      mvp: document.querySelector('.ov-mvp b')?.textContent === window.mvpName, why: document.querySelector('.ov-mvp span')?.textContent,
      buttons: [...document.querySelectorAll('.ov-btn')].map(e => e.textContent) })""")
    ok(r['win'] and r['title'] == 'Victory', f"victory shows the crest panel: {r['title']}")
    ok(r['stats'] == ['9 Turns', '40 Life taken from the AI', '13 Life you lost', '0 Spells you cast'], f"stats are counted: {r['stats']}")
    ok(r['mvp'] and r['why'] == '9 combat damage this game', f"the MVP is the card that dealt the most combat damage: {r}")
    ok(r['buttons'] == ['Rematch', 'New game'], f"Rematch and New game buttons: {r['buttons']}")
    pg.evaluate("aiRender()"); pg.wait_for_timeout(100)
    ok(pg.evaluate("!document.querySelector('.ar-over-wrap.intro')"), "the entrance animation plays only once")
    deck = pg.evaluate("aiGame.aiDeckRef")
    pg.click(".ov-btn.primary"); pg.wait_for_timeout(1500)
    r = pg.evaluate("({ fresh: !!aiGame && !aiGame.over && aiGame.turn === 0, same: aiGame && aiGame.aiDeckRef, panel: !!document.querySelector('.ar-over') })")
    ok(r['fresh'] and r['same'] == deck and not r['panel'], f"Rematch starts a new game against the same deck: {r}")
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    pg.evaluate("aiGame.player.life = 0; aiCheckState(); aiRender()"); pg.wait_for_timeout(300)
    ok(pg.evaluate("document.querySelector('.ar-over.lose .ov-title')?.textContent") == 'Defeat', "defeat shows the cracked crest panel")
    b.close()
print("errors", errs)
if errs: print("FAIL page errors: " + "; ".join(errs[:3]))
