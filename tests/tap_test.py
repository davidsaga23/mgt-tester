"""Touch: one tap on your permanent taps it (after a short wait), two quick taps open its details instead.
The AI's reveal tray shows mana symbols instead of {B}-style codes."""
from playwright.sync_api import sync_playwright
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_context(viewport={"width": 393, "height": 852}, is_mobile=True, has_touch=True).new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/card-symbols/**", lambda r: r.fulfill(status=200, content_type="image/svg+xml", body='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="5"/></svg>'))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    pg.evaluate("""() => { const P = aiGame.player; const c = P.library.find(x => aiIsLand(x) && !/^(swamp|island|forest|mountain|plains)$/i.test(x.name)) || P.library.find(aiIsLand); aiRemove(P.library, c); aiEnterBattlefield('player', c); c.tapped = false; aiRender(); }""")
    pg.wait_for_timeout(300)
    sel = "#arena .ar-bf .ar-card"
    uid = pg.evaluate(f"document.querySelector('{sel}').dataset.uid")
    pg.tap(f"{sel}[data-uid='{uid}']"); pg.wait_for_timeout(450)
    single = pg.evaluate(f"({{tapped: aiGame.player.battlefield.find(c=>c.uid==='{uid}').tapped, modal: !!document.querySelector('.modal-overlay.active')}})")
    pg.evaluate(f"aiGame.player.battlefield.find(c=>c.uid==='{uid}').tapped=false; aiGame.player.pool={{}}; aiRender()"); pg.wait_for_timeout(300)
    # Two real taps on the same spot 80 ms apart (pg.tap would wait for the card's animation to settle between them,
    # which can take longer than the double-tap window on a slow machine)
    bb = pg.locator(f"{sel}[data-uid='{uid}']").bounding_box(); cx, cy = bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] / 2
    pg.touchscreen.tap(cx, cy); pg.wait_for_timeout(80); pg.touchscreen.tap(cx, cy); pg.wait_for_timeout(500)
    double = pg.evaluate(f"({{tapped: aiGame.player.battlefield.find(c=>c.uid==='{uid}').tapped, modal: !!document.querySelector('.modal-overlay.active')}})")
    print("single tap", single, "| double tap", double)
    if not single['tapped'] or single['modal']: bad.append('single tap should tap without opening details')
    if double['tapped'] or not double['modal']: bad.append('double tap should open details without tapping')
    # Mana symbols in the AI's plays show as symbols, not {W} codes (the opponent's-turn tray was replaced by the
    # casting animation on Dec 28, so this checks the game log, which shows the same lines)
    pg.evaluate("closeModal(); aiLogEntry('AI cast Galea, Kindler of Hope for {1}{W}{U}{G}'); arLogOpen = true; aiRender()"); pg.wait_for_timeout(600)
    raw = pg.evaluate("[...document.querySelectorAll('#aiLogBox .log-entry')].slice(-1).map(e=>e.innerHTML).join(' ')")
    pg.screenshot(path="out/reveal_symbols.png")
    print("log", raw[:160])
    txt = pg.evaluate("[...document.querySelectorAll('#aiLogBox .log-entry')].slice(-1).map(e=>e.innerText).join(' ')")
    if '{' in txt or not ('img' in raw or 'mana-fb' in raw): bad.append('the game log still shows {W} codes')
    if bad: print("FAIL " + "; ".join(bad))
    b.close()
print("errors", errs)
