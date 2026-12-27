"""A card the AI plays flies in big over the board. It must never stay stuck on screen (reported Dec 27: a big
Phyrexian Arena left over the Playtest page): leaving the match clears it, and a safety timer lands it even if
the animation never finishes (screen asleep, app in the background)."""
from playwright.sync_api import sync_playwright
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)
def start(pg):
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(500)
def ai_plays(pg):
    # The AI puts a card onto the battlefield; the next render queues its arrival animation
    pg.evaluate("""() => { const A = aiGame.ai, c = A.hand.find(x => !aiIsLand(x)) || A.hand[0]; aiRemove(A.hand, c); A.battlefield.push(c); aiRender(); }""")
ghosts = "document.querySelectorAll('#arFxLayer .ar-arrive').length"
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_page(viewport={"width": 1280, "height": 860})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    start(pg)
    ai_plays(pg); pg.wait_for_timeout(250)
    ok(pg.evaluate(ghosts) == 1, "the AI's new card flies in over the board")
    pg.evaluate("aiEndGame()"); pg.wait_for_timeout(100)
    ok(pg.evaluate(ghosts) == 0 and not pg.evaluate("arArrive.busy"), "ending the match mid-flight clears the flying card")
    pg.wait_for_timeout(1600)
    ok(pg.evaluate(ghosts) == 0, "nothing comes back after the match is closed")

    start(pg)
    ai_plays(pg); pg.wait_for_timeout(250)
    pg.evaluate("arShow(false)"); pg.wait_for_timeout(100)
    ok(pg.evaluate(ghosts) == 0, "going back to the app (match keeps going) clears the flying card")
    pg.evaluate("arShow(true); aiRender()"); pg.wait_for_timeout(300)
    ok(pg.evaluate("[...document.querySelectorAll('.arena .ar-bf.opp .ar-card')].every(e => e.style.visibility !== 'hidden')"), "back in the match, the AI's card is shown in its place")
    pg.evaluate("aiEndGame()"); pg.wait_for_timeout(200)

    # Animations that never finish (as on a sleeping screen): the safety timer still lands the card
    start(pg)
    pg.evaluate("""() => { window._realAnimate = Element.prototype.animate; Element.prototype.animate = function (k, o) { const a = window._realAnimate.call(this, k, o); a.pause(); return a; }; }""")
    ai_plays(pg); pg.wait_for_timeout(400)
    ok(pg.evaluate(ghosts) == 1, "with frozen animations the card is held big")
    pg.wait_for_timeout(3000)
    ok(pg.evaluate(ghosts) == 0, "after 3 seconds the safety timer removes it anyway")
    ok(pg.evaluate("[...document.querySelectorAll('.arena .ar-bf.opp .ar-card')].every(e => e.style.visibility !== 'hidden') && !arArrive.busy"), "and the card shows in its spot, ready for the next one")
    pg.evaluate("() => { Element.prototype.animate = window._realAnimate; }")
    b.close()
print("errors", errs)
if errs: print("FAIL page errors: " + "; ".join(errs[:3]))
