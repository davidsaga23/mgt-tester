from playwright.sync_api import sync_playwright
exec(open('game_test.py').read().split('errors, results')[0])
errs=[]
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"]); pg=b.new_page(viewport={"width":1440,"height":900})
    pg.on("pageerror",lambda e: errs.append(f"{e}"))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    pg.evaluate("const P=aiGame.player; P.graveyard=P.hand.splice(0,3); aiRender(); arShowZone('player','graveyard')"); pg.wait_for_timeout(300)
    pg.hover("#arZone .ar-zone-card img"); pg.wait_for_timeout(300)
    r = pg.evaluate("(()=>{const h=document.querySelector('.ai-card-hover-preview');const b=h.getBoundingClientRect();return {visible:h.classList.contains('visible'), cx:Math.round(b.left+b.width/2), top:Math.round(b.top), w:Math.round(b.width), z:getComputedStyle(h).zIndex}})()")
    print("hover:", r)
    pg.click("#arZone .ar-zone-card img"); pg.wait_for_timeout(500)
    print("modal on top:", pg.evaluate("(()=>{const m=document.querySelector('.modal-overlay.active');return m? getComputedStyle(m).zIndex : 'none'})()"))
    pg.evaluate("showToast('Not enough mana: Ghoulcaller Gisa costs {6}{B}{B}, you have 5 available')")
    print("toast imgs:", pg.evaluate("document.querySelectorAll('#toast img.mana').length"))
    b.close()
print("errors", errs)
