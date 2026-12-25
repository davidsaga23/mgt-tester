"""Top of the library: Thundermane Dragon shows the top card and casts big creatures from it with haste; lands need 'play lands'; the AI uses it too."""
from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)

CARDS = r"""() => {
  const C = (name, type, cost, p, t, text, colors, kw, cmc) => cacheCard({ name, type_line: type, mana_cost: cost, cmc: cmc || 3, power: p, toughness: t, oracle_text: text, colors: colors || ['R'], keywords: kw || [], color_identity: colors || ['R'], _t: Date.now() });
  C('Swamp', 'Basic Land — Swamp', '', null, null, '({T}: Add {B}.)', [], [], 0);
  C('Mountain', 'Basic Land — Mountain', '', null, null, '({T}: Add {R}.)', [], [], 0);
  C('Plain Zombie', 'Creature — Zombie', '{1}{B}', '2', '2', '', ['B'], [], 2);
  C('Grey Bear', 'Creature — Bear', '{1}{G}', '2', '2', '', ['G'], [], 2);
  C('Big Ogre', 'Creature — Ogre', '{4}{R}', '5', '5', '', ['R'], [], 5);
  C('Thundermane Dragon', 'Creature — Dragon', '{3}{R}', '4', '4', 'Flying\nYou may look at the top card of your library any time.\nYou may cast creature spells with power 4 or greater from the top of your library. If you cast a creature spell this way, it gains haste until end of turn.', ['R'], ['Flying'], 4);
  C('Future Glimpse', 'Enchantment', '{3}{U}', null, null, 'Play with the top card of your library revealed.\nYou may play lands and cast spells from the top of your library.', ['U'], [], 4);
}"""

with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: d.accept('zombie') if d.type == 'prompt' else d.accept())
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate(CARDS)
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    pg.evaluate("""() => { window.mk = n => ({ name: n, uid: uid(), tapped: false, counters: 0, minus: 0, other: {} });
      window.fresh = (mine, theirs, hand) => { const P = aiGame.player, A = aiGame.ai;
        P.battlefield = (mine || []).map(mk); A.battlefield = (theirs || []).map(mk); P.graveyard = []; A.graveyard = []; P.exile = []; A.exile = []; aiGame.stack = [];
        P.hand = (hand || ['Plain Zombie', 'Grey Bear']).map(mk); A.hand = []; P.life = 40; A.life = 40; P.pool = aiEmptyPool(); A.pool = aiEmptyPool();
        P.library = Array.from({ length: 20 }, () => mk('Swamp')); A.library = Array.from({ length: 20 }, () => mk('Swamp'));
        aiGame.monarch = null; aiGame.leftBf = 0; aiGame.reminders = []; aiGame.mode = null; aiGame.step = 'main1'; aiGame.activePlayer = 'player'; aiGame.choosing = null; aiGame.targeting = null; aiGame.optionalAsk = null; aiGame.modalAsk = null; P.landPlayed = false; aiRender(); };
      window.bf = n => aiGame.player.battlefield.find(c => c.name === n);
      window.hand = n => aiGame.player.hand.find(c => c.name === n);
      window.abf = n => aiGame.ai.battlefield.find(c => c.name === n); }""")

    M5 = "['Thundermane Dragon','Mountain','Mountain','Mountain','Mountain','Mountain']"
    # 1. no peek without a source
    pg.evaluate(f"fresh(['Mountain']); aiRender()")
    ok(not pg.evaluate("aiTopRules('player').peek"), "no top-card peek without a card that grants it")
    # 2. Thundermane: see the top card, Grey Bear on top can't be cast
    pg.evaluate(f"fresh({M5}, [], []); aiGame.player.library.unshift(mk('Grey Bear')); aiRender()")
    ok(pg.evaluate("aiTopRules('player').peek && !aiTopCastRule('player', aiGame.player.library[0])"), "Thundermane: you see the top card; a 2-power Bear can't be cast from there")
    ok(pg.evaluate("!!document.querySelector('.ar-zpile.z-library img')"), "your library pile shows the top card face up")
    pg.evaluate("arLibrarySheet('player')")
    ok(pg.locator("#arLib .ar-top-row").count() == 1 and pg.locator("#arLib .ar-top-row button").count() == 0, "library panel shows the top card without a Cast button")
    pg.evaluate("document.getElementById('arLib')?.remove()")
    # 3. Big Ogre on top: cast it, gains haste
    pg.evaluate(f"fresh({M5}, [], []); aiGame.player.library.unshift(mk('Big Ogre')); aiRender(); arLibrarySheet('player')")
    ok(pg.locator("#arLib .ar-top-row button", has_text="Cast").count() == 1, "a 5-power Ogre on top gets a Cast button")
    pg.locator("#arLib .ar-top-row button", has_text="Cast").click(); pg.wait_for_timeout(300)
    for _ in range(4):
        pg.evaluate("if ((aiGame.stack||[]).length && typeof aiResolveTop === 'function') aiResolveTop()"); pg.wait_for_timeout(150)
    r = pg.evaluate("({ inLib: aiGame.player.library.some(c => c.name === 'Big Ogre'), where: bf('Big Ogre') ? 'bf' : (aiGame.stack||[]).some(s => (s.card||{}).name === 'Big Ogre') ? 'stack' : 'other', haste: (() => { const c = bf('Big Ogre') || ((aiGame.stack||[]).find(s => (s.card||{}).name === 'Big Ogre')||{}).card; return !!c && aiHasKw(c, 'haste'); })(), log: aiGame.log.slice(-3).map(l => l.msg) })")
    ok(not r['inLib'] and r['where'] in ('bf', 'stack') and r['haste'], f"Ogre cast from the top with haste: {r}")
    # 4. a land on top: Thundermane can't play it, Future Glimpse can
    pg.evaluate(f"fresh({M5}, [], []); aiGame.player.library.unshift(mk('Mountain'))")
    ok(not pg.evaluate("aiTopCastRule('player', aiGame.player.library[0])"), "Thundermane can't play a land from the top")
    pg.evaluate("fresh(['Future Glimpse','Mountain'], [], []); aiGame.player.library.unshift(mk('Mountain')); aiGame.player.landPlayed = false; aiPlayerPlayFromTop()")
    ok(pg.evaluate("aiGame.player.battlefield.filter(c => c.name === 'Mountain').length") == 2, "Future Glimpse lets you play the land on top")
    # 5. the AI casts from the top of its library too
    pg.evaluate("fresh([], ['Thundermane Dragon','Mountain','Mountain','Mountain','Mountain','Mountain'], []); aiGame.ai.library.unshift(mk('Big Ogre')); aiGame.activePlayer = 'ai'; aiGame.step = 'main1'; window._cl = false; aiCastLoop(() => { window._cl = true; })")
    pg.wait_for_timeout(2500)
    for _ in range(4):
        pg.evaluate("if (aiGame.mode === 'priority' && typeof arPass === 'function') arPass()"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ lib: aiGame.ai.library.some(c => c.name === 'Big Ogre'), log: aiGame.log.slice(-4).map(l => l.msg) })")
    ok(not r['lib'], f"the AI casts the Ogre from the top of its library: {r}")
    cov = pg.evaluate("aiCoverCard({ name: 'Thundermane Dragon' }).status || JSON.stringify(aiCoverCard({ name: 'Thundermane Dragon' }))")
    ok(cov == 'auto', f"Thundermane Dragon is marked fully automatic: {cov}")
    b.close()
print("errors", errs)
if bad: print("FAIL " + "; ".join(bad))
