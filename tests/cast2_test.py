"""Casting rules from the reported cards: "choose one" modes, extra costs (discard), flashback, casting from the
graveyard, cycling, Equipment, cost reductions that count, and gravestorm (run of 2026-12-24)."""
from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)

CARDS = r"""() => {
  const C = (name, type, cost, p, t, text, colors, kw) => cacheCard({ name, type_line: type, mana_cost: cost, cmc: 3, power: p, toughness: t, oracle_text: text, colors: colors || ['B'], keywords: kw || [], color_identity: colors || ['B'], _t: Date.now() });
  C('Swamp', 'Basic Land — Swamp', '', null, null, '({T}: Add {B}.)', []);
  C('Mountain', 'Basic Land — Mountain', '', null, null, '({T}: Add {R}.)', []);
  C('Plain Zombie', 'Creature — Zombie', '{1}{B}', '2', '2', '');
  C('Grey Bear', 'Creature — Bear', '{1}{G}', '2', '2', '', ['G']);
  C('Big Ogre', 'Creature — Ogre', '{4}{R}', '5', '5', '', ['R']);
  C('Gold Idol', 'Artifact', '{4}', null, null, '', []);
  C('Thrill of Possibility', 'Instant', '{1}{R}', null, null, 'As an additional cost to cast this spell, discard a card.\nDraw two cards.', ['R']);
  C('Unexpected Windfall', 'Instant', '{2}{R}{R}', null, null, "As an additional cost to cast this spell, discard a card.\nDraw two cards and create two Treasure tokens. (They're artifacts with \"{T}, Sacrifice this token: Add one mana of any color.\")", ['R']);
  C('Abrade', 'Instant', '{1}{R}', null, null, 'Choose one —\n• Abrade deals 3 damage to target creature.\n• Destroy target artifact.', ['R']);
  C("Shredder's Revenge", 'Sorcery', '{2}{B}', null, null, 'Choose one —\n• Target player discards two cards.\n• Target player draws two cards and loses 2 life.');
  C('Moan of the Unhallowed', 'Sorcery', '{2}{B}{B}', null, null, 'Create two 2/2 black Zombie creature tokens.\nFlashback {5}{B}{B} (You may cast this card from your graveyard for its flashback cost. Then exile it.)');
  C('Army of the Damned', 'Sorcery', '{5}{B}{B}{B}', null, null, 'Create thirteen tapped 2/2 black Zombie creature tokens.\nFlashback {7}{B}{B}{B} (You may cast this card from your graveyard for its flashback cost. Then exile it.)');
  C('Sever the Bloodline', 'Sorcery', '{3}{B}', null, null, 'Exile target creature and all other creatures with the same name as that creature.\nFlashback {5}{B}{B} (You may cast this card from your graveyard for its flashback cost. Then exile it.)');
  C('Gravecrawler', 'Creature — Zombie', '{B}', '2', '1', "This creature can't block.\nYou may cast this card from your graveyard as long as you control a Zombie.");
  C('Barren Moor', 'Land', '', null, null, 'This land enters tapped.\n{T}: Add {B}.\nCycling {B} ({B}, Discard this card: Draw a card.)', []);
  C('Basilisk Collar', 'Artifact — Equipment', '{1}', null, null, "Equipped creature has deathtouch and lifelink. (Any amount of damage it deals to a creature is enough to destroy it. Damage dealt by this creature also causes you to gain that much life.)\nEquip {2} ({2}: Attach to target creature you control. Equip only as a sorcery.)", []);
  C('Swiftfoot Boots', 'Artifact — Equipment', '{2}', null, null, "Equipped creature has hexproof and haste. (It can't be the target of spells or abilities your opponents control. It can attack and {T} no matter when it came under your control.)\nEquip {1} ({1}: Attach to target creature you control. Equip only as a sorcery.)", []);
  C('Blasphemous Act', 'Sorcery', '{8}{R}', null, null, 'This spell costs {1} less to cast for each creature on the battlefield.\nBlasphemous Act deals 13 damage to each creature.', ['R']);
  C('Ominous Harvest', 'Sorcery', '{B}', null, null, 'Gravestorm (When you cast this spell, copy it for each permanent put into a graveyard from the battlefield this turn.)\nTarget player draws a card and loses 1 life.');
}"""

with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: d.accept())
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate(CARDS)
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    pg.evaluate("""() => { window.mk = n => ({ name: n, uid: uid(), tapped: false, counters: 0, minus: 0, other: {} });
      window.fresh = (mine, theirs, hand) => { const P = aiGame.player, A = aiGame.ai;
        P.battlefield = (mine || []).map(mk); A.battlefield = (theirs || []).map(mk); P.graveyard = []; A.graveyard = []; P.exile = []; A.exile = []; aiGame.stack = [];
        P.hand = (hand || ['Plain Zombie', 'Grey Bear']).map(mk); A.hand = []; P.life = 40; A.life = 40; P.pool = aiEmptyPool(); A.pool = aiEmptyPool();
        P.library = Array.from({ length: 20 }, () => mk('Swamp')); A.library = Array.from({ length: 20 }, () => mk('Swamp'));
        aiGame.leftBf = 0; aiGame.reminders = []; aiGame.mode = null; aiGame.step = 'main1'; aiGame.activePlayer = 'player'; aiGame.choosing = null; aiGame.targeting = null; P.landPlayed = false; aiRender(); };
      window.bf = n => aiGame.player.battlefield.find(c => c.name === n);
      window.hand = n => aiGame.player.hand.find(c => c.name === n);
      window.abf = n => aiGame.ai.battlefield.find(c => c.name === n); }""")
    lands = lambda n, k='Mountain': "[" + ",".join([f"'{k}'"] * n) + "]"

    # Thrill of Possibility: pick the discard, then draw two
    pg.evaluate(f"fresh({lands(2)}, [], ['Thrill of Possibility', 'Grey Bear', 'Plain Zombie']); aiPlayerPlayCard(hand('Thrill of Possibility').uid)"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.mode === 'choose' && aiGame.choosing.zone === 'hand' && !aiGame.choosing.action.choose.test(hand('Thrill of Possibility'))"), "Thrill asks which other card to discard")
    pg.evaluate("arToggleChoose(hand('Grey Bear').uid); arConfirmChoose()"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ hand: aiGame.player.hand.map(c => c.name).sort(), gy: aiGame.player.graveyard.map(c => c.name).sort() })")
    ok(r == {'hand': ['Plain Zombie', 'Swamp', 'Swamp'], 'gy': ['Grey Bear', 'Thrill of Possibility']}, f"Bear discarded, two cards drawn: {r}")
    pg.evaluate(f"fresh({lands(4)}, [], ['Unexpected Windfall'])")
    ok(not pg.evaluate("aiCastSpell('player', hand('Unexpected Windfall'), 'hand')"), "Unexpected Windfall can't be cast with nothing else to discard")
    pg.evaluate(f"fresh({lands(4)}, [], ['Unexpected Windfall', 'Grey Bear']); aiPlayerPlayCard(hand('Unexpected Windfall').uid)"); pg.wait_for_timeout(300)
    ok(pg.evaluate("[aiGame.player.hand.length, aiGame.player.battlefield.filter(c => c.tokenData && c.tokenData.treasure).length]") == [2, 2], "only one card to discard: it's used, then draw two and two Treasures")

    # Modes
    pg.evaluate(f"fresh({lands(2)}, ['Big Ogre', 'Gold Idol'], ['Abrade']); aiPlayerPlayCard(hand('Abrade').uid)"); pg.wait_for_timeout(200)
    ok(len(pg.query_selector_all("#aiManaChooser .ai-ab-opt")) == 2, "Abrade shows its two modes")
    pg.screenshot(path="out/modes.png")
    pg.evaluate("aiPickModeClick(1)"); pg.wait_for_timeout(200)
    legal = pg.evaluate("aiGame.targeting ? aiAllTargets(aiGame.targeting.action.target.test).map(t => t.card ? t.card.name : t.side) : []")
    ok(legal == ['Gold Idol'], f"mode two targets artifacts only: {legal}")
    pg.evaluate("arPickTarget({ type: 'perm', side: 'ai', card: abf('Gold Idol') })"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.ai.battlefield.map(c => c.name)") == ['Big Ogre'], "Abrade destroys the Idol")
    pg.evaluate("fresh([], ['Swamp', 'Swamp', 'Swamp']); aiGame.player.hand = [mk('Grey Bear'), mk('Plain Zombie'), mk('Big Ogre')]; aiGame.ai.hand = [mk(\"Shredder's Revenge\")]; aiGame.activePlayer = 'ai'; aiCastSpell('ai', aiGame.ai.hand[0], 'hand'); aiStackSettle(() => {})"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.player.hand.length") == 1, "the AI picks the discard mode against you")
    pg.evaluate("aiGame.activePlayer = 'player'")

    # Flashback and casting from the graveyard
    pg.evaluate("fresh(['Swamp', 'Swamp', 'Swamp', 'Swamp', 'Swamp', 'Swamp', 'Swamp'], [], []); aiGame.player.graveyard = [mk('Moan of the Unhallowed')]")
    html = pg.evaluate("arZoneActions('player', 'graveyard', aiGame.player.graveyard[0])")
    ok('Flashback' in html, "the graveyard shows a Flashback button")
    pg.evaluate("aiPlayerCastFromGraveyard(aiGame.player.graveyard[0].uid)"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ tokens: aiGame.player.battlefield.filter(c => c.tokenData).length, exile: aiGame.player.exile.map(c => c.name), gy: aiGame.player.graveyard.length, untapped: aiGame.player.battlefield.filter(c => c.name === 'Swamp' && !c.tapped).length })")
    ok(r == {'tokens': 2, 'exile': ['Moan of the Unhallowed'], 'gy': 0, 'untapped': 0}, f"flashback Moan: two Zombies, paid {{5}}{{B}}{{B}}, then exiled: {r}")
    pg.evaluate("fresh(['Swamp', 'Swamp', 'Swamp', 'Swamp', 'Swamp', 'Swamp', 'Swamp', 'Swamp'], [], ['Army of the Damned']); aiPlayerPlayCard(hand('Army of the Damned').uid)"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.player.battlefield.filter(c => c.tokenData && c.tapped).length") == 13, "Army of the Damned: thirteen tapped Zombies")
    pg.evaluate("fresh(['Swamp', 'Swamp', 'Swamp', 'Swamp'], ['Grey Bear', 'Grey Bear', 'Big Ogre'], ['Sever the Bloodline']); aiGame.player.battlefield.push(mk('Grey Bear')); aiPlayerPlayCard(hand('Sever the Bloodline').uid)"); pg.wait_for_timeout(200)
    pg.evaluate("arPickTarget({ type: 'perm', side: 'ai', card: abf('Grey Bear') })"); pg.wait_for_timeout(300)
    ok(pg.evaluate("[aiGame.ai.battlefield.map(c => c.name), !!bf('Grey Bear'), aiGame.ai.exile.length]") == [['Big Ogre'], False, 2], "Sever the Bloodline exiles every Grey Bear, yours too")
    pg.evaluate("fresh(['Swamp'], [], []); aiGame.player.graveyard = [mk('Gravecrawler')]")
    ok(pg.evaluate("arZoneActions('player', 'graveyard', aiGame.player.graveyard[0])").find('Cast') < 0, "Gravecrawler can't be cast from the graveyard without a Zombie")
    pg.evaluate("aiGame.player.battlefield.push(mk('Plain Zombie')); aiPlayerCastFromGraveyard(aiGame.player.graveyard[0].uid)"); pg.wait_for_timeout(300)
    ok(pg.evaluate("!!bf('Gravecrawler') && aiGame.player.graveyard.length === 0"), "with a Zombie, Gravecrawler is cast from the graveyard")

    # Cycling
    pg.evaluate("fresh(['Swamp'], [], ['Barren Moor']); aiPlayerPlayCard(hand('Barren Moor').uid)"); pg.wait_for_timeout(200)
    ok(len(pg.query_selector_all("#aiManaChooser .ai-ab-opt")) == 2, "Barren Moor offers play or cycle")
    pg.click("#aiManaChooser .ai-ab-opt >> nth=1"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ hand: aiGame.player.hand.map(c => c.name), gy: aiGame.player.graveyard.map(c => c.name), tapped: bf('Swamp').tapped })")
    ok(r == {'hand': ['Swamp'], 'gy': ['Barren Moor'], 'tapped': True}, f"cycling: pay {{B}}, discard, draw: {r}")
    pg.evaluate("fresh([], [], ['Barren Moor']); aiPlayerPlayCard(hand('Barren Moor').uid, true)"); pg.wait_for_timeout(200)
    ok(pg.evaluate("!!bf('Barren Moor') && bf('Barren Moor').tapped"), "Barren Moor can still be played as a land (enters tapped)")

    # Equipment
    pg.evaluate("fresh(['Basilisk Collar', 'Grey Bear', 'Swamp', 'Swamp'], ['Big Ogre']); aiPlayerTap(bf('Basilisk Collar').uid)"); pg.wait_for_timeout(200)
    ok(pg.query_selector("#aiManaChooser .ai-ab-opt:not([disabled])") is not None, "Basilisk Collar shows Equip")
    pg.click("#aiManaChooser .ai-ab-opt"); pg.wait_for_timeout(200)
    pg.evaluate("arPickTarget({ type: 'perm', side: 'player', card: bf('Grey Bear') })"); pg.wait_for_timeout(300)
    ok(pg.evaluate("[aiHasKw(bf('Grey Bear'), 'deathtouch'), aiHasKw(bf('Grey Bear'), 'lifelink')]") == [True, True], "the equipped Bear has deathtouch and lifelink")
    pg.screenshot(path="out/equipped.png")
    pg.evaluate("const o = abf('Big Ogre'); const bear = bf('Grey Bear'); aiResolveCombat('player', [bear], new Map([[bear.uid, [o]]]))"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ ogre: aiGame.ai.battlefield.length, life: aiGame.player.life, collar: bf('Basilisk Collar').attachedTo })")
    ok(r['ogre'] == 0 and r['life'] == 42 and not r['collar'], f"blocked by the Ogre: Bear kills it (deathtouch), you gain 2, the Collar falls off when the Bear dies: {r}")
    pg.evaluate("fresh(['Swiftfoot Boots', 'Swamp'], []); const g = mk('Grey Bear'); aiEnterBattlefield('player', g); window._g = g; aiActivate('player', bf('Swiftfoot Boots'), aiActivatedAbilities(bf('Swiftfoot Boots'))[0])"); pg.wait_for_timeout(200)
    pg.evaluate("if (aiGame.mode === 'target') arPickTarget({ type: 'perm', side: 'player', card: _g })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("[aiCanAttack(_g), aiTargetTest('ai', aiParseTarget('target creature'))({ type: 'perm', side: 'player', card: _g })]") == [True, False], "Swiftfoot Boots: a fresh creature can attack and the AI can't target it")
    pg.evaluate("aiGame.step = 'combat'")
    ok(not pg.evaluate("aiCanActivate('player', bf('Swiftfoot Boots'), aiActivatedAbilities(bf('Swiftfoot Boots'))[0]).ok"), "equip only as a sorcery")
    pg.evaluate("fresh([], ['Basilisk Collar', 'Big Ogre', 'Swamp', 'Swamp']); aiGame.activePlayer = 'ai'; aiGame.step = 'main2'; aiAIUseAbilities(() => {})"); pg.wait_for_timeout(300)
    ok(pg.evaluate("abf('Basilisk Collar').attachedTo === abf('Big Ogre').uid"), "the AI equips its Ogre")
    pg.evaluate("aiGame.activePlayer = 'player'")

    # Blasphemous Act costs less per creature; Ominous Harvest copies for each permanent that died this turn
    pg.evaluate("fresh(['Mountain', 'Grey Bear', 'Plain Zombie'], ['Big Ogre', 'Big Ogre', 'Big Ogre', 'Big Ogre', 'Big Ogre', 'Big Ogre'], ['Blasphemous Act']); aiPlayerPlayCard(hand('Blasphemous Act').uid)"); pg.wait_for_timeout(300)
    ok(pg.evaluate("[aiGame.player.battlefield.length, aiGame.ai.battlefield.length]") == [1, 0], "Blasphemous Act costs {R} with eight creatures out and kills them all")
    pg.evaluate("fresh(['Swamp', 'Grey Bear', 'Plain Zombie'], [], ['Ominous Harvest']); aiToGraveyard('player', bf('Grey Bear')); aiToGraveyard('player', bf('Plain Zombie')); aiPlayerPlayCard(hand('Ominous Harvest').uid)"); pg.wait_for_timeout(200)
    pg.evaluate("if (aiGame.mode === 'target') arPickTarget({ type: 'player', side: 'player' })"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ hand: aiGame.player.hand.length, life: aiGame.player.life, gy: aiGame.player.graveyard.filter(c => c.name === 'Ominous Harvest').length })")
    ok(r == {'hand': 3, 'life': 37, 'gy': 1}, f"Ominous Harvest + two copies: draw 3, lose 3, one card in the graveyard: {r}")

    cov = pg.evaluate("['Thrill of Possibility', 'Unexpected Windfall', 'Abrade', \"Shredder's Revenge\", 'Moan of the Unhallowed', 'Army of the Damned', 'Sever the Bloodline', 'Gravecrawler', 'Barren Moor', 'Basilisk Collar', 'Swiftfoot Boots', 'Blasphemous Act', 'Ominous Harvest'].map(n => n + ':' + aiCoverCard({ name: n, uid: 'c' }).status)")
    ok(all(c.endswith(':auto') for c in cov), f"support check shows these as automatic: {cov}")
    b.close()
if bad: print("FAIL " + "; ".join(bad))
print("errors", errs)
