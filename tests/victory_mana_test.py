"""Mana counter (left now / spent this turn) and the end-of-game celebration with its fanfare."""
from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox", "--autoplay-policy=no-user-gesture-required"])
    pg = b.new_context(viewport={"width": 1440, "height": 900}, service_workers="block").new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("activateTab('draw'); aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    pg.evaluate("""() => { const P=aiGame.player; P.library.filter(c=>c.name==='Swamp').slice(0,3).forEach(c=>{aiRemove(P.library,c); aiEnterBattlefield('player',c);}); aiRender(); }""")
    t1 = pg.locator(".ar-mana-count").last.inner_text()
    pg.evaluate("""() => { const plan = aiPlanPayment('player', aiParseCost('{1}{B}')); aiApplyPayment('player', plan); aiRender(); }""")
    t2 = pg.evaluate("[...document.querySelectorAll('.ar-mana-count')].map(e=>e.innerText)")
    print("mana", t1, t2)
    if '3 left' not in t1 or not any('1 left' in t and '2 spent' in t for t in t2): bad.append(f'mana counter wrong {t1} {t2}')
    # win
    pg.evaluate("window._ff = null; const f = arMusic.fanfare; arMusic.fanfare = w => { window._ff = w; f(w); }; aiGame.ai.life = 0; aiCheckState(); aiRender()")
    pg.wait_for_timeout(1500)
    pg.screenshot(path="/tmp/victory.jpg", type="jpeg", quality=70)
    r = pg.evaluate("({ fx: !!document.getElementById('arWinFx'), cls: document.getElementById('arWinFx')?.className, ff: window._ff, conf: document.querySelectorAll('.wf-conf').length, over: !!document.querySelector('.ar-over.win') })")
    print("win", r)
    if not (r['fx'] and r['cls'] == 'win' and r['ff'] is True and r['conf'] > 50 and r['over']): bad.append(f'win celebration missing {r}')
    pg.wait_for_timeout(4000)
    if pg.evaluate("!!document.getElementById('arWinFx')"): bad.append('celebration layer not cleaned up')
    if pg.evaluate("arMusic.playing()"): bad.append('match loop restarted after the game ended')
    if bad: print("FAIL " + "; ".join(bad))
    b.close()
print("errors", errs)
