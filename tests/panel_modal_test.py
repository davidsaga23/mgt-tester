"""Card details opened from a side panel (Ask & suggest) must show above the panel, on tablets and phones,
and so must the short notices (toasts). Reported from a tablet: the card window opened behind the Ask Claude panel."""
from playwright.sync_api import sync_playwright
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)

with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    for name, vp in [('tablet landscape', {'width': 1180, 'height': 820}), ('tablet portrait', {'width': 820, 'height': 1180}), ('phone', {'width': 390, 'height': 844})]:
        pg = b.new_page(viewport=vp, has_touch=True)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1200)
        pg.evaluate("""() => { cacheCard({ name: 'Crux of Fate', type_line: 'Sorcery', mana_cost: '{3}{B}{B}', cmc: 5, oracle_text: 'Choose one.', colors: ['B'], keywords: [], color_identity: ['B'], price_usd: '3.29', _t: Date.now() });
          activateTab('deck'); toggleSuggestPanel(); const d = activeDeck();
          askState = { q: 'flyers', budget: '', loading: false, error: '', deckId: d.id, applied: {}, result: { answer: 'Removal.', dropped: [], suggestions: [ { add: 'Crux of Fate', mana_cost: '{3}{B}{B}', price: 3.29, role: 'wipe', why: 'Wipe.', cut: d.cards[0].name } ] } };
          renderSuggestPanel(); }""")
        pg.wait_for_timeout(400)
        pg.click('.ask-sug img'); pg.wait_for_timeout(600)
        r = pg.evaluate("""() => { const pts = ['modalName', 'modalActions'].map(id => { const rc = document.getElementById(id).getBoundingClientRect(); return [rc.left + rc.width / 2, rc.top + Math.min(8, rc.height / 2)]; });
          return pts.every(([x, y]) => { const el = document.elementFromPoint(x, y); return !!(el && el.closest('#cardModal')); }); }""")
        ok(r, f"{name}: the card details open on top of the Ask Claude panel")
        pg.evaluate("closeModal(); showToast('Added to wishlist')"); pg.wait_for_timeout(400)
        # the notice ignores taps (pointer-events: none), so compare its layer with the panel's
        r = pg.evaluate("""() => { const t = document.getElementById('toast'); return t.classList.contains('show') && +getComputedStyle(t).zIndex > +getComputedStyle(document.getElementById('suggestPanel')).zIndex; }""")
        ok(r, f"{name}: a notice shows above the panel")
        pg.close()
    b.close()
print("errors", errs)
if errs: print("FAIL page errors: " + "; ".join(errs[:3]))
print(f"{len(bad)} failed")
