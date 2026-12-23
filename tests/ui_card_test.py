"""± button sits bottom-left and is always visible; the card pop-up offers 'Send to Claude'."""
from playwright.sync_api import sync_playwright
exec(open('game_test.py').read().split('errors, results')[0])
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    pg.evaluate("""() => { const P = aiGame.player; const c = P.library.find(x => aiIsCreature(x)); aiRemove(P.library, c); aiEnterBattlefield('player', c); aiRender(); }""")
    pg.wait_for_timeout(500)
    r = pg.evaluate("""(() => { const e = document.querySelector('#arena .ar-bf .ar-card .ar-edit'); const card = e.closest('.ar-card').getBoundingClientRect(); const b = e.getBoundingClientRect();
      return { opacity: getComputedStyle(e).opacity, leftEdge: Math.round(b.left - card.left), bottomEdge: Math.round(card.bottom - b.bottom) }; })()""")
    print("edit button", r)
    pg.screenshot(path="out/edit_btn.png")
    pg.click("#arena .ar-bf .ar-card .ar-edit"); pg.wait_for_timeout(300)
    has = pg.query_selector(".cs-report") is not None
    print("sheet has report button", has)
    if r['opacity'] != '1' or r['leftEdge'] > 0 or r['bottomEdge'] > 0 or not has: print("FAIL card UI")
    b.close()
print("errors", errs)
