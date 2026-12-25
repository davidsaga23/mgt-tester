"""Card zoom everywhere (asked 25 Dec 2026): hovering any card picture shows it big (beside it outside the match,
top centre inside the match), clicking a picture with no action of its own opens the card's detail view."""
from playwright.sync_api import sync_playwright
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_context(viewport={"width": 1440, "height": 900}, service_workers='block').new_page(); pg.on("pageerror", lambda e: errs.append(f"{e}"))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1200)
    pg.evaluate("activateTab('deck')"); pg.wait_for_timeout(800)
    # every card picture on the deck page, outside the match
    pics = pg.evaluate("""() => [...document.querySelectorAll('img')].filter(i => i.offsetParent && /cards\\.scryfall\\.io\\/|\\/cards\\/named\\?/.test(i.getAttribute('src') || '') && !i.closest('#arena') && i.getBoundingClientRect().width < 240 && i.getBoundingClientRect().width > 20)
      .map((i, k) => { i.dataset.hovtest = k; const r = i.getBoundingClientRect(); return { k, x: r.left + r.width / 2, y: r.top + r.height / 2, onclick: !!i.closest('[onclick], [data-nav], button, a') }; })""")
    ok(len(pics) > 0, f"the deck page shows card pictures: {len(pics)}")
    if pics:
        pc = pics[0]
        pg.mouse.move(pc['x'], pc['y']); pg.wait_for_timeout(300)
        r = pg.evaluate("""() => { const h = document.querySelector('.ai-card-hover-preview'), hr = h.getBoundingClientRect(), ir = document.querySelector('[data-hovtest="%d"]').getBoundingClientRect();
          return { visible: h.classList.contains('visible'), src: h.querySelector('img').getAttribute('src'), overlaps: !(hr.right <= ir.left || hr.left >= ir.right || hr.bottom <= ir.top || hr.top >= ir.bottom), inView: hr.left >= 0 && hr.right <= innerWidth && hr.top >= 0 && hr.bottom <= innerHeight + 1 }; }""" % pc['k'])
        ok(r['visible'] and r['src'], f"hovering a deck card shows it big: {r}")
        ok(not r['overlaps'] and r['inView'], f"the big card sits beside the hovered card, inside the window: {r}")
        pg.screenshot(path="out/hover_deck.png")
        pg.mouse.move(5, 5); pg.wait_for_timeout(200); pg.mouse.move(6, 6); pg.wait_for_timeout(200)
        ok(not pg.evaluate("document.querySelector('.ai-card-hover-preview').classList.contains('visible')"), "moving away hides it")
        plain = [x for x in pics if not x['onclick']]
        target = plain[0] if plain else pc
        pg.mouse.click(target['x'], target['y']); pg.wait_for_timeout(500)
        ok(pg.evaluate("!!document.querySelector('#cardModal.active, .modal-overlay.active')"), f"clicking a card picture opens the detail view (picture had its own action: {target['onclick']})")
        pg.evaluate("typeof closeModal === 'function' && closeModal()")
    # Any Scryfall picture without a name tag still zooms, and mana symbols don't
    pg.evaluate("""() => { const d = document.createElement('div'); d.id = 'hovProbe'; d.style.cssText = 'position:fixed;left:600px;top:300px;z-index:10000';
      d.innerHTML = '<img id="hp1" src="https://cards.scryfall.io/small/front/a/b/abc.jpg" alt="Sol Ring" style="width:80px;height:110px"><img id="hp2" src="https://svgs.scryfall.io/card-symbols/R.svg" style="width:30px;height:30px">';
      document.body.appendChild(d); }""")
    # The deck page keeps redrawing here (no Scryfall in the test machine), so record what the big card showed
    pg.evaluate("window._shown = []; new MutationObserver(() => { const h = document.querySelector('.ai-card-hover-preview'); if (h.classList.contains('visible')) _shown.push(h.querySelector('img').getAttribute('src')); }).observe(document.querySelector('.ai-card-hover-preview'), { attributes: true })")
    pg.hover("#hp1"); pg.wait_for_timeout(200)
    shown = pg.evaluate("_shown")
    ok(any('Sol%20Ring' in u or 'abc.jpg' in u or 'Sol Ring' in u for u in shown), f"an untagged card picture zooms too: {shown}")
    pg.mouse.move(700, 5); pg.wait_for_timeout(150); pg.evaluate("_shown = []"); pg.hover("#hp2"); pg.wait_for_timeout(200)
    ok(pg.evaluate("_shown") == [], f"mana symbols don't zoom: {pg.evaluate('_shown')}")
    pg.click("#hp1"); pg.wait_for_timeout(400)
    ok(pg.evaluate("!!document.querySelector('.modal-overlay.active')") and 'Sol Ring' in pg.evaluate("document.querySelector('.modal-overlay.active').innerText"), "clicking it opens Sol Ring's detail view")
    pg.evaluate("typeof closeModal === 'function' && closeModal(); document.getElementById('hovProbe').remove()")
    # In the match the big card stays at the top centre
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(500)
    pt = pg.evaluate("""() => { for (const c of document.querySelectorAll('#arena [data-card-name]')) { const r = c.getBoundingClientRect(); if (!r.width) continue;
        for (const [fx, fy] of [[.5, .3], [.5, .5], [.3, .2]]) { const x = r.left + r.width * fx, y = r.top + r.height * fy, e = document.elementFromPoint(x, y);
          if (e && e.closest('[data-card-name]') === c) return { x, y, name: c.dataset.cardName }; } } return null; }""")
    if pt:
        pg.mouse.move(pt['x'], pt['y'] + 40); pg.mouse.move(pt['x'], pt['y']); pg.wait_for_timeout(300)
        r = pg.evaluate("(() => { const h = document.querySelector('.ai-card-hover-preview'), hr = h.getBoundingClientRect(); return { visible: h.classList.contains('visible'), centre: Math.abs(hr.left + hr.width / 2 - innerWidth / 2) < 3, top: Math.round(hr.top) }; })()")
        ok(r['visible'] and r['centre'] and r['top'] <= 12, f"in the match: top centre as before: {r}")
    else: ok(False, "no card to hover in the match")
    b.close()
print("errors", errs)
if errs: print("FAIL page errors: " + "; ".join(errs[:3]))
if bad: print("FAIL " + "; ".join(bad))
