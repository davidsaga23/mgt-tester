"""AI judgement: forced self-harm picks its least valuable permanent (not skipped); board wipes only when the player loses more."""
from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("""() => { const C = (name, type, cost, cmc, p, t, text) => cacheCard({ name, type_line: type, mana_cost: cost, cmc, power: p, toughness: t, oracle_text: text, colors: ['B'], keywords: [], color_identity: ['B'], _t: Date.now() });
      C('Big Brute', 'Creature — Ogre', '{4}{B}', 5, '5', '5', ''); C('Tiny Imp', 'Creature — Imp', '{B}', 1, '1', '1', '');
      C('Wrath Test', 'Sorcery', '{2}{B}{B}', 4, null, null, 'Destroy all creatures.');
      C('Self Purge', 'Sorcery', '{B}', 1, null, null, 'Destroy target creature you control. Draw two cards.'); C('Swamp', 'Basic Land — Swamp', '', 0, null, null, '({T}: Add {B}.)'); }""")
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    setup = """(aiBig, plBig) => { const A = aiGame.ai, P = aiGame.player, mk = n => ({ name: n, uid: uid(), tapped: false, counters: 0 });
      A.battlefield = [mk('Swamp'), mk('Swamp'), mk('Swamp'), mk('Swamp'), ...aiBig.map(mk)]; P.battlefield = plBig.map(mk);
      A.hand = [mk('Wrath Test')]; A.pool = aiEmptyPool(); A.commandZone = []; A.graveyard = []; aiGame.activePlayer = 'ai'; aiGame.step = 'main1'; }"""
    # AI ahead on board: must NOT wipe
    pg.evaluate(f"({setup})(['Big Brute','Big Brute'], ['Tiny Imp'])")
    pg.evaluate("new Promise(ok => aiCastLoop(ok))"); pg.wait_for_timeout(400)
    ahead = pg.evaluate("({ hand: aiGame.ai.hand.map(c => c.name), aiCreatures: aiGame.ai.battlefield.filter(aiIsCreature).length })")
    # AI behind: SHOULD wipe
    pg.evaluate(f"({setup})(['Tiny Imp'], ['Big Brute','Big Brute'])")
    pg.evaluate("new Promise(ok => aiCastLoop(ok))"); pg.wait_for_timeout(600)
    pre = pg.evaluate("({ mode: aiGame.mode, stack: (aiGame.stack||[]).map(i => i.card.name) })"); print("after cast", pre)
    if pre['mode'] == 'priority': pg.evaluate("arResolve()"); pg.wait_for_timeout(500)
    behind = pg.evaluate("({ hand: aiGame.ai.hand.map(c => c.name), plCreatures: aiGame.player.battlefield.filter(aiIsCreature).length, log: aiGame.log.slice(-4).map(l => l.msg) })")
    print("ahead", ahead, "| behind", behind)
    if 'Wrath Test' not in ahead['hand']: bad.append('AI wiped the board while ahead')
    if 'Wrath Test' in behind['hand'] or behind['plCreatures'] != 0: bad.append('AI did not wipe while behind')
    # forced self-harm
    r = pg.evaluate("""() => { const A = aiGame.ai, mk = n => ({ name: n, uid: uid(), tapped: false, counters: 0 });
      A.battlefield = [mk('Big Brute'), mk('Tiny Imp')]; const h0 = A.hand.length;
      const acts = aiParseEffect('ai', mk('Self Purge'), 'destroy target creature you control. draw two cards.', {});
      aiRunActions(acts);
      return { left: A.battlefield.map(c => c.name), drew: A.hand.length - h0, descs: acts.map(a => a.desc) }; }""")
    print("self purge", r)
    if r['left'] != ['Big Brute']: bad.append('AI did not destroy its own least valuable creature')
    if bad: print("FAIL " + "; ".join(bad))
    b.close()
print("errors", errs)
