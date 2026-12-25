"""Every land, stacked pile or single, has a ± button that opens its counters and effects panel."""
from playwright.sync_api import sync_playwright
exec(open('game_test.py').read().split('errors, results')[0])
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    for vp in [(1920,1080),(390,844)]:
        pg = b.new_context(viewport={"width": vp[0], "height": vp[1]}, service_workers="block").new_page()
        errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
        pg.evaluate("activateTab('draw'); aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
        pg.evaluate("""aiGame.starting='player'; aiPlayerKeep(); const P=aiGame.player; [...P.library.filter(c=>c.name==='Swamp').slice(0,4), ...P.library.filter(c=>aiIsLand(c)&&c.name!=='Swamp').slice(0,1)].forEach(c=>{aiRemove(P.library,c); aiEnterBattlefield('player',c);}); aiRender()""")
        pg.wait_for_timeout(400)
        for sel in [".ar-pile .ar-edit", ".ar-card:not(.ar-pile)[data-card-name] .ar-edit"]:
            loc = pg.locator(".arena " + sel)
            n = loc.count()
            if not n: print("FAIL", vp, sel, "no ± button"); continue
            hit = loc.first.evaluate("btn=>{const r=btn.getBoundingClientRect();return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===btn}")
            loc.first.click(); pg.wait_for_timeout(300)
            bad = (not hit) or not pg.evaluate("document.querySelectorAll('.ai-mana-chooser .cs-name').length") or errs
            if bad: print("FAIL", vp, sel)
            print(vp, sel, "hit", hit, "sheet", pg.evaluate("[...document.querySelectorAll('.ai-mana-chooser .cs-name')].map(e=>e.textContent.slice(0,40))"), errs)
            pg.evaluate("document.querySelectorAll('.ai-mana-chooser').forEach(e=>e.remove())")
    b.close()
