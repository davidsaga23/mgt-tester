"""Changing life by hand (reported Dec 27: "no way to increment life"): the − / + buttons are visible without
hovering, holding one keeps counting, and tapping the number lets you type a total."""
from playwright.sync_api import sync_playwright
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    for name, kw in [('desktop', dict(viewport={"width": 1280, "height": 860})), ('tablet', dict(viewport={"width": 1180, "height": 820}, is_mobile=True, has_touch=True))]:
        pg = b.new_page(**kw)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        dialogs = []
        def on_dialog(d):
            dialogs.append(d.message); d.accept('25')
        pg.on("dialog", on_dialog)
        pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
        pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
        pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(400)
        op = pg.evaluate("Math.min(...[...document.querySelectorAll('.ar-hud.you .ar-life-btn')].map(e => +getComputedStyle(e).opacity))")
        ok(op >= 0.7, f"{name}: the life buttons can be seen without hovering (opacity {op})")
        plus = ".ar-hud.you .ar-life-btn.plus"
        if name == 'desktop':
            pg.click(plus); pg.wait_for_timeout(200)
        else:
            pg.tap(plus); pg.wait_for_timeout(200)
        ok(pg.evaluate("aiGame.player.life") == 41 and not dialogs, f"{name}: one press of + gives 1 life, no pop-up: {pg.evaluate('aiGame.player.life')} {dialogs}")
        box = pg.locator(".ar-hud.opp .ar-life-btn.minus").bounding_box()
        pg.mouse.move(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2); pg.mouse.down(); pg.wait_for_timeout(1300); pg.mouse.up(); pg.wait_for_timeout(300)
        lost = 40 - pg.evaluate("aiGame.ai.life")
        after = pg.evaluate("aiGame.ai.life"); pg.wait_for_timeout(400)
        ok(lost >= 6 and pg.evaluate("aiGame.ai.life") == after and not dialogs, f"{name}: holding − keeps counting down ({lost} life), and stops on release")
        pg.click(".ar-hud.you .ar-life"); pg.wait_for_timeout(300)
        ok(pg.evaluate("arAskOpen() && !!document.getElementById('arAskNum')"), f"{name}: tapping the number opens the life total box")
        pg.fill("#arAskNum", "25"); pg.click("#arAsk .ask-ok"); pg.wait_for_timeout(300)
        ok(pg.evaluate("aiGame.player.life") == 25 and not dialogs, f"{name}: you set an exact total, no browser pop-up: {pg.evaluate('aiGame.player.life')}")
        pg.close()
    b.close()
print("errors", errs)
if errs: print("FAIL page errors: " + "; ".join(errs[:3]))
