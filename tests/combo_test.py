"""Combo Finder (reported 25 Dec 2026: stuck on "Scanning Commander Spellbook"). Two parts:
1. api/combos.php against a local stand-in for Commander Spellbook that answers like the real one (paginated,
   camelCase, heavy fields): the proxy asks in pages and returns only the slim fields. Skipped if php is missing.
2. The app's panel: results and prerequisites read correctly, and a service that never answers ends in a
   friendly message instead of an endless spinner."""
from playwright.sync_api import sync_playwright
import json, os, shutil, socket, subprocess, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOTAL = 230          # combos the stand-in knows for this deck; the first 3 are complete
seen = []
def variant(i):
    card = lambda n: {'card': {'id': n, 'name': f'Card {n}', 'oracleText': 'x' * 400, 'prices': {'tcgplayer': '1.00'}, 'legalities': {'commander': True}}, 'zoneLocations': ['B'], 'mustBeCommander': False, 'quantity': 1}
    return {'id': f'{i}-{i+1}', 'uses': [card(i), card(i + 1)], 'requires': [], 'produces': [{'feature': {'id': 1, 'name': 'Infinite mana'}, 'quantity': 1}],
            'identity': 'UR', 'easyPrerequisites': 'Both on the battlefield.', 'notablePrerequisites': '', 'description': 'Tap, untap, repeat.',
            'legalities': {'commander': True}, 'prices': {'tcgplayer': '3.00'}, 'notes': 'n' * 500}
class CSB(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        q = parse_qs(urlparse(self.path).query)
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])) or b'{}')
        lim, off = int(q.get('limit', ['1000'])[0]), int(q.get('offset', ['0'])[0])
        seen.append((lim, off, len(body.get('main', []))))
        if body.get('commanders') == [{'card': 'Busy', 'quantity': 1}]:
            self.send_response(429); self.end_headers(); self.wfile.write(b'{}'); return
        ids = list(range(off, min(TOTAL, off + lim)))
        out = {'next': f'http://x/?offset={off + lim}' if off + lim < TOTAL else None, 'previous': None,
               'results': {'identity': 'UR', 'included': [variant(i) for i in ids if i < 3], 'almostIncluded': [variant(i) for i in ids if i >= 3],
                           'includedByChangingCommanders': [], 'almostIncludedByAddingColors': []}}
        data = json.dumps(out).encode()
        self.send_response(200); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)

def free_port():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p

# ---- 1. the PHP proxy ----
if shutil.which('php'):
    cp = free_port(); pp = free_port()
    srv = HTTPServer(('127.0.0.1', cp), CSB); threading.Thread(target=srv.serve_forever, daemon=True).start()
    php = subprocess.Popen(['php', '-S', f'127.0.0.1:{pp}', '-t', ROOT], env={**os.environ, 'CSB_URL': f'http://127.0.0.1:{cp}/find-my-combos'}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)
    try:
        def post(cmd):
            req = urllib.request.Request(f'http://127.0.0.1:{pp}/api/combos.php', data=json.dumps({'commanders': [cmd], 'main': [{'card': cmd, 'quantity': 1}, {'card': 'Sol Ring', 'quantity': 1}]}).encode(), headers={'Content-Type': 'application/json'})
            try:
                with urllib.request.urlopen(req, timeout=30) as r: return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b'{}')
        code, r = post('Lathliss, Dragon Queen')
        ok(code == 200 and len(r['included']) == 3 and len(r['almostIncluded']) == TOTAL - 3 and r['partial'] is False, f"proxy collects every page: {code} {len(r.get('included', []))} complete, {len(r.get('almostIncluded', []))} near misses")
        ok([s[:2] for s in seen] == [(100, 0), (100, 100), (100, 200)], f"asks in pages of 100: {seen}")
        v = r['included'][0]
        ok(v == {'id': '0-1', 'uses': [{'name': 'Card 0', 'zoneLocations': ['B'], 'mustBeCommander': False}, {'name': 'Card 1', 'zoneLocations': ['B'], 'mustBeCommander': False}],
                 'produces': ['Infinite mana'], 'prerequisites': 'Both on the battlefield.', 'description': 'Tap, untap, repeat.', 'identity': 'UR'}, f"each combo is slimmed to what the app shows: {v}")
        code, r = post('Busy')
        ok(code == 429 and 'busy' in r.get('error', ''), f"a rate limit becomes a clear message: {code} {r}")
    finally:
        php.terminate(); srv.shutdown()
else:
    print("skip (php not installed): proxy checks")

# ---- 2. the app ----
SLIM = {'included': [{'id': '1-2', 'uses': [{'name': 'Sol Ring'}, {'name': 'Missing Card'}], 'produces': ['Infinite colorless mana'], 'prerequisites': 'Both on the battlefield.', 'description': 'Tap and untap.', 'identity': 'C'}],
        'almostIncluded': [], 'partial': True}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_context(viewport={"width": 1440, "height": 900}, service_workers='block').new_page(); pg.on("pageerror", lambda e: errs.append(f"{e}"))
    mode = {'m': 'answer'}; held = []
    def handle(route):
        if mode['m'] == 'answer': route.fulfill(status=200, content_type='application/json', body=json.dumps(SLIM))
        else: held.append(route)   # 'hang': never answer, the app's own time limit must end the wait
    pg.route("**/api/combos.php", handle)
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("localStorage.removeItem(COMBO_CACHE_KEY); window.COMBO_TIMEOUT_MS = 1500; activateTab('decks')")
    pg.evaluate("loadCombos(); document.getElementById('comboPanel').classList.add('open')"); pg.wait_for_timeout(800)
    txt = pg.evaluate("document.getElementById('comboPanel').innerText")
    ok('Infinite colorless mana' in txt and '[object Object]' not in txt and 'Both on the battlefield.' in txt, f"results and prerequisites show as text: {txt[:300]!r}")
    ok('slow' in txt, "a partial answer says so")
    pg.screenshot(path="out/combo_panel.png")
    mode['m'] = 'hang'
    pg.evaluate("() => { loadCombos(); }"); pg.wait_for_timeout(300)
    ok('Scanning' in pg.evaluate("document.getElementById('comboPanel').innerText"), "the spinner shows while waiting")
    pg.wait_for_timeout(2000)
    txt = pg.evaluate("document.getElementById('comboPanel').innerText")
    ok('took too long' in txt and 'Retry' in txt, f"a service that never answers ends with a message and Retry: {txt[:200]!r}")
    for r in held:
        try: r.abort()
        except Exception: pass
    b.close()
print("errors", errs)
if errs: print("FAIL page errors: " + "; ".join(errs[:3]))
if bad: print("FAIL " + "; ".join(bad))
