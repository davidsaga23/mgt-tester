"""Opponent's new cards fly in one by one: hidden on the board while flying, then shown in place; tokens skip it; nothing stays hidden."""
from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    for vp in [(1440, 900), (390, 844)]:
        pg = b.new_context(viewport={"width": vp[0], "height": vp[1]}, service_workers="block").new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
        pg.evaluate("activateTab('draw'); aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
        pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
        uids = pg.evaluate("""() => { const A=aiGame.ai; const cs=A.library.filter(c=>!aiIsLand(c)).slice(0,2); cs.forEach(c=>{aiRemove(A.library,c); aiEnterBattlefield('ai',c);}); aiRender(); return cs.map(c=>c.uid); }""")
        pg.wait_for_timeout(250)
        st = pg.evaluate(f"""({{ fly: document.querySelectorAll('#arFxLayer .ar-arrive').length,
            vis: {json.dumps(uids)}.map(u => document.querySelector('.arena .ar-card[data-uid="'+u+'"]')?.style.visibility) }})""")
        print(vp, "mid", st)
        if st['fly'] != 1: bad.append(f'{vp}: expected one card flying, saw {st["fly"]}')
        if st['vis'] != ['hidden', 'hidden']: bad.append(f'{vp}: cards not hidden while waiting')
        pg.wait_for_timeout(1400)
        st2 = pg.evaluate(f"""{json.dumps(uids)}.map(u => document.querySelector('.arena .ar-card[data-uid="'+u+'"]')?.style.visibility)""")
        print(vp, "after first", st2)
        if st2[0] != '' or st2[1] != 'hidden': bad.append(f'{vp}: not one by one {st2}')
        pg.wait_for_timeout(1800)
        end = pg.evaluate("({ hidden: [...document.querySelectorAll('.arena .ar-card')].filter(e=>e.style.visibility==='hidden').length, fly: document.querySelectorAll('#arFxLayer .ar-arrive').length, sparks: document.querySelectorAll('.ar-spark').length })")
        print(vp, "end", end)
        if end['hidden'] or end['fly']: bad.append(f'{vp}: something left hidden or flying')
        pg.close()
    if bad: print("FAIL " + "; ".join(bad))
    b.close()
print("errors", errs)
