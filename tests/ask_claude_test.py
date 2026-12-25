"""Deck tab, Suggest panel: the Ask Claude tab sends the deck, question and budget, shows checked suggestions,
marks cards you own, and swaps a suggestion into the deck."""
from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad, sent = [], [], []
def ok(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c: bad.append(m)
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    for vp in [(1280, 900), (390, 844)]:
        sent.clear()
        pg = b.new_context(viewport={"width": vp[0], "height": vp[1]}, service_workers="block").new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
        info = pg.evaluate("""() => {
          cacheCard({ name: 'Night Test Drain', type_line: 'Sorcery', mana_cost: '{2}{B}', cmc: 3, oracle_text: 'Each opponent loses 3 life.', colors: ['B'], color_identity: ['B'], keywords: [], _t: Date.now() });
          cacheCard({ name: 'Owned Test Ritual', type_line: 'Instant', mana_cost: '{B}', cmc: 1, oracle_text: 'Add {B}{B}{B}.', colors: ['B'], color_identity: ['B'], keywords: [], _t: Date.now() });
          state.inventory.push({ name: 'Owned Test Ritual', type: 'Instant', qty: 1 });
          const d = activeDeck(); const cut = d.cards.find(c => !c.isCommander && !/Basic/.test(c.type || '')).name;
          return { cut, n: d.cards.length }; }""")
        def handle(route, request=None, info=info):
            if route.request.headers.get('x-app-key') != 'secret1':
                route.fulfill(status=402, content_type='application/json', body=json.dumps({"ok": False, "error": "Claude features need the paid plan.", "code": "plan_required"})); return
            sent.append(json.loads(route.request.post_data))
            route.fulfill(status=200, content_type='application/json', body=json.dumps({"ok": True,
              "answer": "You need more ways to close games. Two cheap drain spells help.",
              "suggestions": [
                {"add": "Night Test Drain", "cut": info['cut'], "why": "Drains each turn you need it.", "role": "threat", "type_line": "Sorcery", "mana_cost": "{2}{B}", "price": 0.5, "over_budget": False},
                {"add": "Owned Test Ritual", "cut": None, "why": "Fast mana.", "role": "ramp", "type_line": "Instant", "mana_cost": "{B}", "price": 9.0, "over_budget": True}],
              "dropped": ["Fake Card (not found)"]}))
        pg.route("**/deck_advice.php*", handle)
        prompts = []
        pg.on("dialog", lambda d: (prompts.append(d.message), d.accept('secret1')))
        pg.evaluate("activateTab('deck'); toggleSuggestPanel()"); pg.wait_for_timeout(500)
        ok(pg.locator("#suggestPanel .suggest-tab.active", has_text="Ask Claude").count() == 1, f"{vp}: Suggest opens on the Ask Claude tab")
        ok(pg.locator("#askQ").is_visible(), f"{vp}: the question box is visible")
        pg.locator(".ask-chip", has_text="I lose to flyers").click()
        ok(pg.locator("#askQ").input_value() == "I lose to flyers", f"{vp}: a quick chip fills the box")
        pg.fill("#askQ", "I lose to flyers, what should I add?"); pg.fill("#askBudget", "5")
        pg.locator(".ask-box button", has_text="Ask Claude").click(); pg.wait_for_timeout(800)
        ok(pg.locator(".plan-needed", has_text="paid plan").count() == 1 and pg.locator(".plan-needed button", has_text="See the Claude plan").count() == 1, f"{vp}: without the plan, it explains and offers the plan")
        pg.locator(".plan-needed button", has_text="I have a passcode").click(); pg.wait_for_timeout(800)
        ok(len(sent) == 1 and sent[0]['question'].startswith('I lose to flyers') and sent[0]['budget'] == 5 and len(sent[0]['deck']['cards']) == info['n'] and any(c['commander'] for c in sent[0]['deck']['cards']), f"{vp}: sends deck, question and budget")
        ok(len(prompts) == 1 and pg.evaluate("localStorage.getItem('mtg_app_key')") == 'secret1', f"{vp}: asks for the passcode once and remembers it")
        ok(pg.locator(".ask-answer").count() == 1 and pg.locator(".ask-sug").count() == 2, f"{vp}: answer and two suggestions shown")
        own = pg.locator(".ask-sug", has_text="Owned Test Ritual")
        ok(own.locator(".ask-tag.own").count() == 1 and own.locator(".ask-tag.over").count() == 1 and own.locator("button", has_text="Wishlist").count() == 0, f"{vp}: owned card marked, over budget flagged, no wishlist button")
        ok(pg.locator("text=Left out after checking").count() == 1, f"{vp}: dropped cards listed")
        pg.locator(".ask-sug", has_text="Night Test Drain").locator("button", has_text="Swap in").click(); pg.wait_for_timeout(500)
        r = pg.evaluate(f"(() => {{ const d = activeDeck(); return {{ has: d.cards.some(c => c.name === 'Night Test Drain'), cutGone: !d.cards.some(c => c.name === {json.dumps(info['cut'])}), n: d.cards.length }}; }})()")
        ok(r['has'] and r['cutGone'] and r['n'] == info['n'], f"{vp}: Swap in replaces the cut card: {r}")
        ok(pg.locator(".ask-sug.done").count() == 1, f"{vp}: swapped suggestion marked done")
        pg.close()
    b.close()
print("errors", errs)
if bad: print("FAIL " + "; ".join(bad))
