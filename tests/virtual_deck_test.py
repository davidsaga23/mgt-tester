"""Test version of a deck (asked 25 Dec 2026): a Real / Test switch per deck. The test version starts as a copy,
takes wishlist cards only, is used by Power, Mana, Combos, Playtest and the AI match while selected, and never
changes the real deck, the inventory or the wishlist."""
from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_context(viewport={"width": 1440, "height": 900}, service_workers='block').new_page(); pg.on("pageerror", lambda e: errs.append(f"{e}"))
    pg.on("dialog", lambda d: d.accept())
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1200)
    pg.evaluate("""() => {
      cacheCard({ name: 'Coat of Arms', type_line: 'Artifact', mana_cost: '{5}', cmc: 5, oracle_text: 'Each creature gets +1/+1 for each other creature on the battlefield that shares at least one creature type with it.', colors: [], color_identity: [], keywords: [], _t: Date.now() });
      cacheCard({ name: 'Door of Destinies', type_line: 'Artifact', mana_cost: '{4}', cmc: 4, oracle_text: 'As Door of Destinies enters, choose a creature type.', colors: [], color_identity: [], keywords: [], _t: Date.now() });
      state.wishlist = []; addToWishlist('Coat of Arms'); addToWishlist('Door of Destinies'); activateTab('deck'); }""")
    pg.wait_for_timeout(400)
    before = pg.evaluate("JSON.stringify({ deck: activeDeck().cards, inv: state.inventory, wish: state.wishlist.map(w => w.name) })")
    out1 = pg.evaluate("activeDeck().cards.find(c => !c.isCommander && (c.qty || 1) === 1 && c.type !== 'land').name")
    ok(pg.query_selector("#deckViewSwitch .dv-seg") is not None, "the deck page shows a Real / Test switch")
    pg.click("#deckViewSwitch button:has-text('Test version')"); pg.wait_for_timeout(400)
    r = pg.evaluate("({ test: !!deckTest(activeDeck()), n: cardCount(deckTest(activeDeck()).cards), real: cardCount(activeDeck().cards), cls: document.getElementById('tab-deck').classList.contains('test-view'), panel: document.getElementById('testDeckPanel').offsetHeight > 0, list: document.getElementById('deckContent').offsetHeight })")
    ok(r['test'] and r['n'] == r['real'] and r['cls'] and r['panel'] and r['list'] == 0, f"the test version starts as an exact copy and replaces the normal list: {r}")
    ok(pg.evaluate("['suggestBtn','finderBtn','historyBtn','scanDeckBtn'].every(id => document.getElementById(id).offsetParent === null)") and pg.evaluate("document.getElementById('comboBtn').offsetParent !== null"), "editing tools are hidden, Combos stays")
    # swap a single card for a wishlist card
    pg.evaluate(f"testDeckSwapPicker({json.dumps(out1)})"); pg.wait_for_timeout(300)
    opts = pg.evaluate("[...document.querySelectorAll('#testSwapSheet .td-row .td-name')].map(e => e.textContent)")
    ok(opts == ['Coat of Arms', 'Door of Destinies'], f"the swap picker offers wishlist cards only: {opts}")
    pg.screenshot(path="out/test_deck_picker.png")
    pg.click("#testSwapSheet .td-row:has-text('Coat of Arms')"); pg.wait_for_timeout(300)
    names = pg.evaluate("deckTest(activeDeck()).cards.map(c => c.name)")
    ok('Coat of Arms' in names and out1 not in names, f"{out1} out, Coat of Arms in")
    # a basic land pile loses one copy
    sw = pg.evaluate("(() => { const c = deckTest(activeDeck()).cards.find(c => c.name === 'Swamp'); return c ? c.qty : 0; })()")
    if sw:
        pg.evaluate("testDeckSwap('Swamp', 'Door of Destinies')"); pg.wait_for_timeout(200)
        ok(pg.evaluate("deckTest(activeDeck()).cards.find(c => c.name === 'Swamp').qty") == sw - 1 and 'Door of Destinies' in pg.evaluate("deckTest(activeDeck()).cards.map(c => c.name)"), "swapping a Swamp takes one copy out")
    ok(pg.evaluate("cardCount(deckTest(activeDeck()).cards)") == r['n'], "the test version keeps the same card count")
    ok(pg.evaluate("JSON.stringify({ deck: activeDeck().cards, inv: state.inventory, wish: state.wishlist.map(w => w.name) })") == before, "the real deck, inventory and wishlist are unchanged")
    txt = pg.evaluate("document.getElementById('testDeckPanel').innerText")
    ok('Coat of Arms' in txt and 'changes from your real deck (2)' in txt.lower(), "the changes list shows both swaps")
    pg.screenshot(path="out/test_deck.png", full_page=False)
    # tools and games use the test version
    ok(pg.evaluate("viewDeck().isTest && viewDeck().cards.some(c => c.name === 'Coat of Arms')"), "the selected version is the test one")
    ok(pg.evaluate("analyzeManaBase() !== null"), "Mana analysis runs on the test version")
    pg.evaluate("ptStartGame()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("[...pt.library, ...pt.hand].some(c => c.name === 'Coat of Arms') && pt.deckName.endsWith('(test)')"), "Playtest plays the test version")
    pg.evaluate("activateTab('draw'); aiSelectedDeckId = activeDeck().id; aiStartGame()"); pg.wait_for_timeout(1500)
    r2 = pg.evaluate("({ me: [...aiGame.player.library, ...aiGame.player.hand].some(c => c.name === 'Coat of Arms'), ai: [...aiGame.ai.library, ...aiGame.ai.hand].some(c => c.name === 'Coat of Arms') })")
    ok(r2 == {'me': True, 'ai': False}, f"the AI match gives you the test version (the AI's copy of the real deck doesn't get it): {r2}")
    ok(pg.evaluate("aiDeckById(activeDeck().id + ':test').isTest"), "a test version can be looked up by id for the card support check")
    pg.evaluate("aiEndGame()"); pg.wait_for_timeout(300)
    pg.evaluate("activateTab('deck')"); pg.wait_for_timeout(300)
    # undo, switch back, persistence, delete
    pg.evaluate("setDeckView('test'); testDeckUndo(0)"); pg.wait_for_timeout(200)
    names = pg.evaluate("deckTest(activeDeck()).cards.map(c => c.name)")
    ok('Coat of Arms' not in names and out1 in names and len(pg.evaluate("deckTest(activeDeck()).swaps")) == (1 if sw else 0), "Undo puts the original card back")
    pg.click("#deckViewSwitch button:has-text('Real deck')"); pg.wait_for_timeout(300)
    ok(not pg.evaluate("viewDeck().isTest") and pg.evaluate("document.getElementById('deckContent').offsetHeight") > 0, "Real deck shows the normal deck again")
    pg.reload(); pg.wait_for_timeout(1200)
    ok(pg.evaluate("!!deckTest(activeDeck()) && !viewDeck().isTest"), "the test version is saved, and the app opens on the real deck")
    pg.evaluate("activateTab('deck'); setDeckView('test'); testDeckDelete()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("!deckTest(activeDeck()) && !viewDeck().isTest") and pg.evaluate("JSON.stringify(activeDeck().cards)") == json.dumps(json.loads(before)['deck'], separators=(',', ':'), ensure_ascii=False), "deleting the test version leaves the real deck exactly as it was")
    b.close()
print("errors", errs)
if errs: print("FAIL page errors: " + "; ".join(errs[:3]))
if bad: print("FAIL " + "; ".join(bad))
