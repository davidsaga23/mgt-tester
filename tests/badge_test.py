"""Player badges (Dec 27): round portrait (your profile card art, else your commander's art; the AI's commander art
with a ring coloured by its level), life shield with − / +; and picking a card's art as your profile picture."""
from playwright.sync_api import sync_playwright
import json, re
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)
SEARCH = {"data": [
  {"name": "Lathliss, Dragon Queen", "artist": "Artist One", "image_uris": {"art_crop": "https://cards.scryfall.io/art_crop/front/1/1/lathliss.jpg"}},
  {"name": "Bad Card", "artist": "X", "image_uris": {"art_crop": "https://evil.example.com/x.jpg"}}]}
import base64
PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')  # a 1x1 picture
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); ctx = b.new_context(viewport={"width": 1280, "height": 860}, service_workers='block')
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route(re.compile(r".*api\.scryfall\.com/cards/search.*"), lambda r: r.fulfill(body=json.dumps(SEARCH), content_type='application/json'))
    pg.route(re.compile(r".*(art_crop|evil\.example).*"), lambda r: r.fulfill(body=PNG, content_type='image/png'))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    # the picker (works signed out too: the picture is part of your saved data)
    pg.evaluate("auth = auth || { token: 'x', user: { username: 'tester', display_name: 'Tester' } }; renderProfile()"); pg.wait_for_timeout(300)
    pg.evaluate("document.getElementById('ppSearch').value = 'lathliss'; ppSearch('lathliss')"); pg.wait_for_timeout(500)
    ok(pg.evaluate("document.querySelectorAll('#ppResults .pp-pick').length") == 2, "searching shows card arts to pick")
    pg.evaluate("ppPick(1)")
    ok(pg.evaluate("!state.profile"), "a picture from anywhere but Scryfall's image server is refused")
    pg.evaluate("ppPick(0)")
    r = pg.evaluate("({ p: state.profile, saved: JSON.parse(localStorage.getItem(STORAGE_KEY)).profile, kept: normalizeState(JSON.parse(JSON.stringify(state))).profile })")
    ok(r['p'] and r['p']['avatarCard'] == 'Lathliss, Dragon Queen' and r['saved'] == r['p'] and r['kept'] == r['p'], f"picking saves it with your data: {r['p']}")
    ok(pg.evaluate("!!document.querySelector('.profile-btn .avatar.has-art, .profile-head .avatar.has-art')"), "the sidebar / profile picture shows the art")
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep(); aiGame.levelAtStart='smart'; aiRender()"); pg.wait_for_timeout(500)
    r = pg.evaluate("""({ you: document.querySelector('.ar-hud.you .ar-portrait img')?.getAttribute('src'), ai: document.querySelector('.ar-hud.opp .ar-portrait img')?.getAttribute('src'),
      lvl: document.querySelector('.ar-hud.opp .ar-avatar').className, who: document.querySelector('.ar-hud.opp .ar-who').textContent,
      life: document.querySelector('.ar-hud.you .ar-shield .ar-life').textContent, h: document.querySelector('.ar-hud.opp .ar-portrait').getBoundingClientRect().height })""")
    ok(r['you'] == 'https://cards.scryfall.io/art_crop/front/1/1/lathliss.jpg', f"your badge shows your profile art: {r['you']}")
    ok('art_crop' in (r['ai'] or '') and 'Gisa' in (r['ai'] or ''), f"the AI's badge shows its commander's art: {r['ai']}")
    ok('lvl-smart' in r['lvl'] and r['who'] == 'AI · Smart', f"the AI ring and label follow its level: {r['lvl']} / {r['who']}")
    ok(r['life'] == '40' and r['h'] in (58, 84), f"life sits in the shield and the portrait keeps its size (84, or 58 on shorter screens): {r}")
    pg.evaluate("ppClear()"); pg.evaluate("aiRender()"); pg.wait_for_timeout(200)
    ok('Gisa' in (pg.evaluate("document.querySelector('.ar-hud.you .ar-portrait img')?.getAttribute('src')") or ''), "with no profile picture your badge shows your commander's art")
    pg.evaluate("aiGame.ai.life = 6; aiRender()")
    ok(pg.evaluate("document.querySelector('.ar-hud.opp .ar-avatar').classList.contains('low')"), "10 life or less turns the badge red")
    b.close()
print("errors", errs)
if errs: print("FAIL page errors: " + "; ".join(errs[:3]))
