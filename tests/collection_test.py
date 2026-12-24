"""Whole-collection scan: every deck + inventory is checked and the gaps go out in one bulk request."""
from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs, sent = [], []
def handle(route):
    body = json.loads(route.request.post_data or '{}'); sent.append(body)
    n = len(body.get('cards', []))
    route.fulfill(status=200, content_type='application/json', body=json.dumps({"ok": True, "sent": n, "skipped": 0, "issues": [{"number": 1}]}))
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_context(viewport={"width": 1280, "height": 900}, service_workers="block").new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: d.accept())
    pg.route("**/engine_reports.php*", handle)
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("""() => {
      auth = { token: 'test', user: { id: 1, username: 'tester' } };
      for (let i = 0; i < 7; i++) cacheCard({ name: 'Gap Card ' + i, type_line: 'Artifact', mana_cost: '{2}', cmc: 2, oracle_text: 'You may look at the top card of your library any time.', colors: [], keywords: [], color_identity: [], _t: Date.now() });
      state.inventory = [0,1,2,3,4,5,6].map(i => ({ name: 'Gap Card ' + i, qty: 1 }));
    }""")
    pg.evaluate("aiScanCollection()"); pg.wait_for_timeout(2500)
    groups = pg.evaluate("aiCovLast.map(r => r.deck + ':' + r.cards.length)")
    print("groups", groups)
    pg.screenshot(path="out/collection_scan.png")
    pg.click("text=Send all gaps to Claude"); pg.wait_for_timeout(800)
    print("requests", len(sent), "bulk cards", len(sent[0].get('cards', [])) if sent else 0, "context", sent[0].get('context') if sent else None)
    print("toast", pg.evaluate("document.getElementById('toast').textContent"))
    if not sent or 'cards' not in sent[0] or len(sent[0]['cards']) < 7 or not any(g.startswith('Inventory') for g in groups):
        print("FAIL collection scan did not send the inventory gaps in bulk")
    b.close()
print("errors", errs)
