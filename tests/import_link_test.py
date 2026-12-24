"""#import= link opens Import filled in; importing creates the deck with its commander."""
from playwright.sync_api import sync_playwright
import json, base64
exec(open('game_test.py').read().split('errors, results')[0])
lst = "1 Lathliss, Dragon Queen *CMDR*\n1 Sol Ring\n1 Dragon's Hoard\n32 Mountain"
link = "http://localhost:8787/#import=" + base64.b64encode(json.dumps({"name": "Reign of Dragons", "list": lst}).encode()).decode()
errs, bad = [], []
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_page(viewport={"width": 393, "height": 852})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS)
    pg.evaluate("""() => { const C = (n, t) => cacheCard({ name: n, type_line: t, mana_cost: '', cmc: 1, oracle_text: '', colors: ['R'], keywords: [], color_identity: ['R'], _t: Date.now() });
      C('Lathliss, Dragon Queen', 'Legendary Creature — Dragon'); C('Sol Ring', 'Artifact'); C("Dragon's Hoard", 'Artifact'); C('Mountain', 'Basic Land — Mountain'); }""")
    pg.goto(link); pg.wait_for_timeout(1500)
    filled = pg.evaluate("({ text: document.getElementById('importText').value, name: document.getElementById('importName').value, shown: document.getElementById('importPanel').style.display, hash: location.hash })")
    print("filled", json.dumps(filled)[:200])
    if 'Lathliss' not in filled['text'] or filled['name'] != 'Reign of Dragons' or filled['shown'] == 'none' or filled['hash']: bad.append('import panel not filled from the link')
    n0 = pg.evaluate("state.decks.length")
    pg.click("#importBtn"); pg.wait_for_timeout(1500)
    d = pg.evaluate("(() => { const d = state.decks[state.decks.length - 1]; return { n: state.decks.length, name: d.name, count: d.cards.reduce((a, c) => a + (c.qty || 1), 0), cmd: (d.cards.find(c => c.isCommander) || {}).name }; })()")
    print("deck", d)
    if d['n'] != n0 + 1 or d['name'] != 'Reign of Dragons' or d['count'] != 35 or d['cmd'] != 'Lathliss, Dragon Queen': bad.append('imported deck is wrong')
    if bad: print("FAIL " + "; ".join(bad))
    b.close()
print("errors", errs)
