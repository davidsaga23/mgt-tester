"""When the AI's card makes you sacrifice, you choose what (rule 701.21a). Before Dec 28 the app picked your weakest
permanent for you. A spell pauses for your pick; an AI trigger (nothing waits for it) asks with a numbered list."""
from playwright.sync_api import sync_playwright
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)
CARDS = r"""() => {
  const C = (name, type, cost, p, t, text, colors) => cacheCard({ name, type_line: type, mana_cost: cost, cmc: 2, power: p, toughness: t, oracle_text: text, colors: colors || ['B'], keywords: [], color_identity: colors || ['B'], _t: Date.now() });
  C('Grey Bear', 'Creature — Bear', '{1}{G}', '2', '2', '', ['G']);
  C('Big Ogre', 'Creature — Ogre', '{4}{R}', '5', '5', '', ['R']);
  C('Edict Test', 'Sorcery', '{B}', null, null, 'Each opponent sacrifices a creature.');
  C('Edict Beast', 'Creature — Horror', '{2}{B}', '2', '2', 'When this creature enters, each opponent sacrifices a creature.');
}"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_page(viewport={"width": 1280, "height": 860})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate(CARDS)
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    pg.evaluate("""() => { window.mk = n => ({ name: n, uid: uid(), tapped: false, counters: 0, minus: 0, other: {} });
      window.fresh = mine => { aiGame.player.battlefield = mine.map(mk); aiGame.ai.battlefield = []; aiGame.player.graveyard = []; aiGame.stack = []; aiGame.mode = null; aiGame.choosing = null; aiRender(); };
      window.names = () => aiGame.player.battlefield.map(c => c.name); }""")
    # 1) the AI's spell: the stack waits while you choose
    pg.evaluate("""() => { fresh(['Grey Bear', 'Big Ogre']); window._done = false; const c = mk('Edict Test');
      aiGame.stack.push({ side: 'ai', card: c, acts: aiParseEffect('ai', c, 'Each opponent sacrifices a creature.', {}) }); aiResolveTop(() => { window._done = true; }); }""")
    pg.wait_for_timeout(200)
    r = pg.evaluate("({ mode: aiGame.mode, done: window._done, bf: names(), hint: document.querySelector('.ar-hint, #arHint')?.textContent || '' })")
    ok(r['mode'] == 'choose' and not r['done'] and len(r['bf']) == 2, f"the AI's edict pauses for you to choose: {r}")
    pg.evaluate("arToggleChoose(aiGame.player.battlefield.find(c => c.name === 'Big Ogre').uid); arConfirmChoose()"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ bf: names(), gy: aiGame.player.graveyard.map(c => c.name), done: window._done })")
    ok(r == {'bf': ['Grey Bear'], 'gy': ['Big Ogre'], 'done': True}, f"you sacrificed the one you picked (not the weakest), then the spell finished: {r}")
    # 2) an AI trigger: asked right away with a numbered list (weakest first)
    pg.evaluate("fresh(['Grey Bear', 'Big Ogre']); aiEnterBattlefield('ai', mk('Edict Beast'))"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ open: arAskOpen(), cards: [...document.querySelectorAll('#arAsk .ask-card b')].map(e => e.textContent), bf: names() })")
    ok(r['open'] and r['cards'] == ['Grey Bear', 'Big Ogre'] and len(r['bf']) == 2, f"an AI trigger shows your creatures to pick from (weakest first): {r}")
    pg.click("#arAsk .ask-card:has-text('Big Ogre')"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ bf: names(), open: arAskOpen(), mode: aiGame.mode })")
    ok(r == {'bf': ['Grey Bear'], 'open': False, 'mode': None}, f"tapping a card sacrifices your pick: {r}")
    # 3) only one candidate: nothing to choose, no question
    pg.evaluate("fresh(['Grey Bear']); aiEnterBattlefield('ai', mk('Edict Beast'))"); pg.wait_for_timeout(200)
    ok(pg.evaluate("names().length === 0 && !arAskOpen()"), "with a single creature it just goes, no question")
    # 4) the AI still picks its own sacrifices itself
    pg.evaluate("""() => { fresh([]); aiGame.ai.battlefield = [mk('Grey Bear'), mk('Big Ogre')]; const c = mk('Edict Test');
      aiRunActions(aiParseEffect('player', c, 'Each opponent sacrifices a creature.', {})); }""")
    ok(pg.evaluate("aiGame.ai.battlefield.map(c => c.name)") == ['Big Ogre'], "your edict: the AI gives up its weakest creature")
    b.close()
print("errors", errs)
if errs: print("FAIL page errors: " + "; ".join(errs[:3]))
