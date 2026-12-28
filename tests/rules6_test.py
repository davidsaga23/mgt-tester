"""Sixth batch of reported cards (nightly run of 2026-12-26): Arcane Signet (issue 6), prepared creatures
(Cheerful Osteomancer, Adventurous Eater), "one or more Dragons deal combat damage" and modes that can't repeat
in a turn (Parapet Thrasher), copies that last until end of turn (Cursed Mirror), abilities used from the graveyard
with a cost reduction (Razorlash Transmogrant), pack tactics (Minion of the Mighty)."""
from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)

CARDS = r"""() => {
  const C = (name, type, cost, p, t, text, colors, kw) => cacheCard({ name, type_line: type, mana_cost: cost, cmc: 3, power: p, toughness: t, oracle_text: text, colors: colors || ['R'], keywords: kw || [], color_identity: colors || ['R'], _t: Date.now() });
  C('Swamp', 'Basic Land — Swamp', '', null, null, '({T}: Add {B}.)', []);
  C('Mountain', 'Basic Land — Mountain', '', null, null, '({T}: Add {R}.)', []);
  C('Island', 'Basic Land — Island', '', null, null, '({T}: Add {U}.)', []);
  C('Grey Bear', 'Creature — Bear', '{1}{G}', '2', '2', '', ['G']);
  C('Big Ogre', 'Creature — Ogre', '{4}{R}', '5', '5', '', ['R']);
  C('Gold Idol', 'Artifact', '{2}', null, null, '', []);
  C('Arcane Signet', 'Artifact', '{2}', null, null, "{T}: Add one mana of any color in your commander's color identity.", []);
  C('Cheerful Osteomancer // Raise Dead', 'Creature — Orc Warlock // Sorcery', '{3}{B} // {B}', '4', '2', "This creature enters prepared. (While it's prepared, you may cast a copy of its spell. Doing so unprepares it.)\n//\nReturn target creature card from your graveyard to your hand.", ['B']);
  C('Adventurous Eater // Have a Bite', 'Creature — Human Warlock // Sorcery', '{2}{B} // {B}', '3', '2', "This creature enters prepared. (While it's prepared, you may cast a copy of its spell. Doing so unprepares it.)\n//\nPut a +1/+1 counter on target creature. You gain 1 life.", ['B']);
  C('Parapet Thrasher', 'Creature — Dragon', '{2}{R}{R}', '4', '3', "Flying\nWhenever one or more Dragons you control deal combat damage to an opponent, choose one that hasn't been chosen this turn —\n• Destroy target artifact that opponent controls.\n• This creature deals 4 damage to each other opponent.\n• Exile the top card of your library. You may play it this turn.", ['R'], ['Flying']);
  C('Whelp Dragon', 'Creature — Dragon', '{1}{R}', '2', '2', 'Flying', ['R'], ['Flying']);
  C('Cursed Mirror', 'Artifact', '{2}{R}', null, null, '{T}: Add {R}.\nAs this artifact enters, you may have it become a copy of any creature on the battlefield until end of turn, except it has haste.', ['R']);
  C('Hasty Ogre Maker', 'Creature — Ogre', '{3}{R}', '3', '3', 'When this creature enters, create a 1/1 red Goblin creature token.', ['R']);
  C('Razorlash Transmogrant', 'Artifact Creature — Zombie', '{1}{B}', '2', '1', "This creature can't block.\n{4}{B}{B}: Return this card from your graveyard to the battlefield with a +1/+1 counter on it. This ability costs {4} less to activate if an opponent controls four or more nonbasic lands.", ['B']);
  C('Rugged Ridge', 'Land', '', null, null, '{T}: Add {R}.', []);
  C("Dragonhawk, Fate's Tempest", 'Legendary Creature — Bird Dragon', '{3}{R}{R}', '5', '5', "Flying\nWhenever Dragonhawk enters or attacks, exile the top X cards of your library, where X is the number of creatures you control with power 4 or greater. You may play those cards until your next end step. At the beginning of your next end step, Dragonhawk deals 2 damage to each opponent for each of those cards that are still exiled.", ['R'], ['Flying']);
}"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: d.accept(d.default_value))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate(CARDS)
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    pg.evaluate("""() => { window.mk = n => ({ name: n, uid: uid(), tapped: false, counters: 0, minus: 0, other: {} });
      window.fresh = (mine, theirs, hand) => { const P = aiGame.player, A = aiGame.ai;
        P.battlefield = (mine || []).map(mk); A.battlefield = (theirs || []).map(mk); P.graveyard = []; A.graveyard = []; P.exile = []; A.exile = []; aiGame.stack = [];
        P.hand = (hand || []).map(mk); A.hand = []; P.life = 40; A.life = 40; P.pool = aiEmptyPool(); A.pool = aiEmptyPool();
        P.library = Array.from({ length: 10 }, () => mk('Swamp')); A.library = Array.from({ length: 10 }, () => mk('Swamp'));
        aiGame.reminders = []; aiGame.mode = null; aiGame.step = 'main1'; aiGame.activePlayer = 'player'; aiGame.choosing = null; aiGame.targeting = null; aiGame.optionalAsk = null; aiGame.modalAsk = null; aiGame.log = []; aiRender(); };
      window.bf = n => aiGame.player.battlefield.find(c => c.name === n);
      window.abf = n => aiGame.ai.battlefield.find(c => c.name === n);
      window.hand = n => aiGame.player.hand.find(c => c.name === n);
      window.lands = (n, k) => Array.from({ length: k }, () => n); }""")

    # Arcane Signet (issue 6): taps for any colour of your commander's identity, and pays for spells by itself
    pg.evaluate("fresh(['Arcane Signet']); aiGame.player.identity = ['B', 'R']")
    r = pg.evaluate("aiManaOptions(bf('Arcane Signet'), 'player').map(o => o.join(''))")
    ok(r == ['B', 'R'], f"Arcane Signet offers the commander's colours, black and red: {r}")
    pg.evaluate("fresh(['Arcane Signet', 'Mountain'], [], ['Grey Bear']); aiGame.player.identity = ['G', 'R']; aiPlayerPlayCard(hand('Grey Bear').uid)"); pg.wait_for_timeout(400)
    r = pg.evaluate("({ bear: !!bf('Grey Bear'), signet: bf('Arcane Signet').tapped })")
    ok(r == {'bear': True, 'signet': True}, f"casting a {{1}}{{G}} creature taps the Signet for green automatically: {r}")
    pg.evaluate("fresh(['Arcane Signet']); aiGame.player.identity = []")
    ok(pg.evaluate("aiManaOptions(bf('Arcane Signet'), 'player').length") == 0, "a colourless commander: the Signet makes no mana (rule 106.7)")

    # Prepared: Cheerful Osteomancer enters prepared, then you cast a copy of Raise Dead from it
    pg.evaluate("fresh(lands('Swamp', 5), [], ['Cheerful Osteomancer // Raise Dead']); aiGame.player.graveyard = [mk('Big Ogre')]; aiPlayerPlayCard(hand('Cheerful Osteomancer // Raise Dead').uid)"); pg.wait_for_timeout(400)
    r = pg.evaluate("({ on: !!bf('Cheerful Osteomancer // Raise Dead'), prep: !!(bf('Cheerful Osteomancer // Raise Dead') || {}).prepared, chip: !!document.querySelector('.ai-chip[title^=\"Prepared\"]') })")
    ok(r == {'on': True, 'prep': True, 'chip': True}, f"Osteomancer enters prepared and shows a Prep chip: {r}")
    pg.evaluate("aiPlayerTap(bf('Cheerful Osteomancer // Raise Dead').uid)"); pg.wait_for_timeout(200)
    ok(pg.query_selector("#aiManaChooser button:has-text('Raise Dead')") is not None, "clicking it offers to cast a copy of Raise Dead")
    pg.screenshot(path="out/prepared.png")
    pg.click("#aiManaChooser button:has-text('Raise Dead')"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.mode") == 'target', "Raise Dead asks for a creature card in your graveyard")
    pg.evaluate("arPickTarget({ type: 'gy', side: 'player', card: aiGame.player.graveyard[0] })"); pg.wait_for_timeout(500)
    r = pg.evaluate("({ hand: aiGame.player.hand.map(c => c.name), gy: aiGame.player.graveyard.map(c => c.name), prep: bf('Cheerful Osteomancer // Raise Dead').prepared, untapped: aiGame.player.battlefield.filter(c => c.name === 'Swamp' && !c.tapped).length, stack: aiGame.stack.length })")
    ok(r == {'hand': ['Big Ogre'], 'gy': [], 'prep': False, 'untapped': 0, 'stack': 0}, f"the copy costs {{B}}, returns Big Ogre, leaves nothing in the graveyard and unprepares it: {r}")
    ok(not pg.evaluate("aiCastSpell('player', aiPrepCopy(bf('Cheerful Osteomancer // Raise Dead')), 'prepared')"), "an unprepared creature can't cast the copy again")
    # Leaving the battlefield ends prepared
    pg.evaluate("fresh(lands('Swamp', 4)); const c = mk('Adventurous Eater // Have a Bite'); aiEnterBattlefield('player', c); aiSheetMove('player', c.uid, 'hand')")
    ok(pg.evaluate("aiGame.player.hand[0].prepared") is False, "back in hand it is no longer prepared")
    # Adventurous Eater: instant? no, a sorcery copy: only in your main phase
    pg.evaluate("fresh(lands('Swamp', 2)); const c = mk('Adventurous Eater // Have a Bite'); aiEnterBattlefield('player', c); aiGame.step = 'combat'")
    ok(not pg.evaluate("aiCastSpell('player', aiPrepCopy(bf('Adventurous Eater // Have a Bite')), 'prepared')"), "Have a Bite is a sorcery: not during combat")
    # The AI uses its prepared spell: Have a Bite on its best creature
    pg.evaluate("""fresh([], ['Big Ogre', ...lands('Swamp', 1)]); const c = mk('Adventurous Eater // Have a Bite'); aiEnterBattlefield('ai', c);
      aiGame.activePlayer = 'ai'; aiGame.ai.hand = []; aiCastLoop(() => {})"""); pg.wait_for_timeout(600)
    r = pg.evaluate("({ ogre: abf('Big Ogre').counters, life: aiGame.ai.life, prep: abf('Adventurous Eater // Have a Bite').prepared })")
    ok(r == {'ogre': 1, 'life': 41, 'prep': False}, f"the AI casts Have a Bite from its prepared Eater: {r}")
    pg.evaluate("aiGame.activePlayer = 'player'")
    # Support check
    r = pg.evaluate("['Cheerful Osteomancer // Raise Dead', 'Adventurous Eater // Have a Bite', 'Arcane Signet'].map(n => aiCoverCard({ name: n, uid: 'cov' }).status)")
    ok(r == ['auto', 'auto', 'auto'], f"support check lists Osteomancer, Eater and Signet as automatic: {r}")

    # Parapet Thrasher: two Dragons hit, one trigger; pick a mode; a second trigger the same turn can't repeat it
    pg.evaluate("fresh(['Parapet Thrasher', 'Whelp Dragon', 'Grey Bear', 'Gold Idol'], ['Gold Idol']); aiGame.player.battlefield.forEach(c => c.summonSick = false); aiGoToCombat(); aiAttackAll(); aiConfirmAttack()"); pg.wait_for_timeout(500)
    r = pg.evaluate("({ life: aiGame.ai.life, rem: aiGame.reminders.map(x => x.name) })")
    ok(r == {'life': 32, 'rem': ['Parapet Thrasher']}, f"two Dragons and a Bear hit for 8, Parapet Thrasher triggers once: {r}")
    pg.evaluate("aiApplyAllReminders()"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.mode") == 'modal' and len(pg.query_selector_all("#arOptional .ai-ab-opt")) == 3, "a menu shows the three modes")
    pg.screenshot(path="out/parapet.png")
    pg.evaluate("arAnswerModal(0)"); pg.wait_for_timeout(300)
    legal = pg.evaluate("aiGame.targeting ? aiAllTargets(aiGame.targeting.action.target.test).map(t => t.side + ':' + (t.card ? t.card.name : '')) : []")
    ok(legal == ['ai:Gold Idol'], f"only the opponent's artifact can be destroyed: {legal}")
    pg.evaluate("arPickTarget({ type: 'perm', side: 'ai', card: abf('Gold Idol') })"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.ai.battlefield.length") == 0, "the AI's Gold Idol is destroyed")
    pg.evaluate("aiGame.ai.battlefield = [mk('Gold Idol')]; aiFireTriggers('group-damage', 'player', { cards: [bf('Parapet Thrasher')], defender: 'ai' }); aiApplyAllReminders()"); pg.wait_for_timeout(300)
    r = pg.evaluate("aiGame.modalAsk ? aiGame.modalAsk.a.modal : []")
    ok(len(r) == 2 and not any('destroy' in m for m in r), f"later the same turn the destroy mode is gone: {r}")
    pg.evaluate("arAnswerModal(1)"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ ex: aiGame.player.exile.map(c => c.name), play: !!(aiGame.player.exile[0] || {}).playable })")
    ok(r == {'ex': ['Swamp'], 'play': True}, f"exile the top card, playable this turn: {r}")
    pg.evaluate("fresh(['Parapet Thrasher', 'Grey Bear']); bf('Grey Bear').summonSick = false; aiGoToCombat(); aiToggleAttacker(bf('Grey Bear').uid); aiConfirmAttack()"); pg.wait_for_timeout(400)
    ok(pg.evaluate("aiGame.reminders.length") == 0, "a non-Dragon hitting does not trigger it")
    pg.evaluate("aiGame.step = 'main2'; aiGame.mode = null")
    pg.evaluate("fresh(['Gold Idol'], ['Parapet Thrasher']); aiGame.activePlayer = 'ai'; aiGame.ai.battlefield.forEach(c => c.summonSick = false); aiGame.turn = 9; aiAICombat()"); pg.wait_for_timeout(800)
    r = pg.evaluate("({ life: aiGame.player.life, idol: !!bf('Gold Idol') })")
    ok(r == {'life': 36, 'idol': False}, f"the AI's Thrasher hits and destroys your artifact: {r}")
    pg.evaluate("aiGame.activePlayer = 'player'; aiGame.mode = null")
    r = pg.evaluate("aiCoverCard({ name: 'Parapet Thrasher', uid: 'cov' })")
    ok(r['status'] == 'auto', f"support check: Parapet Thrasher automatic: {[ (l['status'], l['what']) for l in r['lines']]}")

    # Cursed Mirror: becomes a copy of the AI's Big Ogre with haste until end of turn, then is a mana rock again
    pg.evaluate("fresh(lands('Mountain', 3), ['Big Ogre'], ['Cursed Mirror']); aiPlayerPlayCard(hand('Cursed Mirror').uid)"); pg.wait_for_timeout(400)
    ok(pg.evaluate("arAskOpen() && [...document.querySelectorAll('#arAsk .ask-card b')].map(e => e.textContent).join() === 'Big Ogre'"), "Cursed Mirror shows the creatures it can copy, as pictures")
    pg.click("#arAsk .ask-card"); pg.wait_for_timeout(300)
    r = pg.evaluate("(() => { const m = bf('Cursed Mirror'); return { creature: aiIsCreature(m), pt: aiPT(m), haste: aiHasKw(m, 'haste'), canAttack: aiCanAttack(m), mana: aiManaOptions(m, 'player').length, chip: !!document.querySelector('.ai-chip[title^=\"A copy of Big Ogre\"]') }; })()")
    ok(r == {'creature': True, 'pt': {'power': 5, 'toughness': 5}, 'haste': True, 'canAttack': True, 'mana': 0, 'chip': True}, f"Cursed Mirror is a 5/5 Big Ogre with haste this turn: {r}")
    pg.evaluate("abf('Big Ogre').tapped = true; aiGoToCombat(); aiToggleAttacker(bf('Cursed Mirror').uid); aiConfirmAttack()"); pg.wait_for_timeout(400)
    ok(pg.evaluate("aiGame.ai.life") == 35, f"it attacks for 5: {pg.evaluate('aiGame.ai.life')}")
    pg.evaluate("aiGame.mode = null; aiEndOfTurnCleanup()")
    r = pg.evaluate("(() => { const m = bf('Cursed Mirror'); return { creature: aiIsCreature(m), mana: aiManaOptions(m, 'player').map(o => o.join('')) }; })()")
    ok(r == {'creature': False, 'mana': ['R']}, f"at end of turn it is Cursed Mirror again: {r}")
    # Copying a creature with an enters ability gives that ability (it enters as that creature)
    pg.evaluate("fresh(lands('Mountain', 3), ['Hasty Ogre Maker'], ['Cursed Mirror']); aiPlayerPlayCard(hand('Cursed Mirror').uid); arAskPick(0); aiApplyAllReminders()"); pg.wait_for_timeout(400)
    ok(pg.evaluate("aiGame.player.battlefield.filter(c => c.tokenData).length") == 1, "copying a creature with an enters trigger makes its Goblin for you")
    # The AI's Mirror copies the best creature
    pg.evaluate("fresh(['Grey Bear', 'Big Ogre'], lands('Mountain', 3)); aiGame.activePlayer = 'ai'; aiGame.ai.hand = [mk('Cursed Mirror')]; aiCastLoop(() => {})"); pg.wait_for_timeout(600)
    r = pg.evaluate("(() => { const m = abf('Cursed Mirror'); return m ? { of: m.copyOf, haste: aiHasKw(m, 'haste') } : null; })()")
    ok(r == {'of': 'Big Ogre', 'haste': True}, f"the AI's Mirror copies your Big Ogre: {r}")
    pg.evaluate("aiGame.activePlayer = 'player'")
    ok(pg.evaluate("aiCoverCard({ name: 'Cursed Mirror', uid: 'cov' }).status") == 'auto', "support check: Cursed Mirror automatic")

    # Razorlash Transmogrant: its ability works from the graveyard; {4} cheaper against four nonbasic lands
    pg.evaluate("fresh(lands('Swamp', 6)); aiGame.player.graveyard = [mk('Razorlash Transmogrant')]; aiPlayerCastFromGraveyard(aiGame.player.graveyard[0].uid)"); pg.wait_for_timeout(200)
    ok(pg.query_selector("#aiManaChooser .ai-ab-opt:not([disabled])") is not None, "clicking it in the graveyard offers its ability")
    pg.screenshot(path="out/gy_ability.png")
    pg.click("#aiManaChooser .ai-ab-opt"); pg.wait_for_timeout(500)
    r = pg.evaluate("({ on: !!bf('Razorlash Transmogrant'), pt: bf('Razorlash Transmogrant') && aiPT(bf('Razorlash Transmogrant')), tapped: aiGame.player.battlefield.filter(c => c.tapped).length, gy: aiGame.player.graveyard.length })")
    ok(r == {'on': True, 'pt': {'power': 3, 'toughness': 2}, 'tapped': 6, 'gy': 0}, f"paying {{4}}{{B}}{{B}} returns it with a +1/+1 counter: {r}")
    pg.evaluate("fresh(lands('Swamp', 2), lands('Rugged Ridge', 4)); aiGame.player.graveyard = [mk('Razorlash Transmogrant')]")
    r = pg.evaluate("(() => { const c = aiGame.player.graveyard[0], ab = aiActivatedAbilities(c, 'graveyard')[0]; return { ok: aiCanActivate('player', c, ab).ok, label: aiAbilityCostLabel('player', ab, c) }; })()")
    ok(r == {'ok': True, 'label': '{B}{B}'}, f"against four nonbasic lands it costs only {{B}}{{B}}: {r}")
    pg.evaluate("fresh(lands('Swamp', 2), lands('Rugged Ridge', 3)); aiGame.player.graveyard = [mk('Razorlash Transmogrant')]")
    ok(not pg.evaluate("(() => { const c = aiGame.player.graveyard[0]; return aiCanActivate('player', c, aiActivatedAbilities(c, 'graveyard')[0]).ok; })()"), "three nonbasic lands are not enough for the discount")
    pg.evaluate("fresh(['Razorlash Transmogrant', ...lands('Swamp', 6)])")
    ok(pg.evaluate("aiActivatedAbilities(bf('Razorlash Transmogrant')).length") == 0, "on the battlefield it offers no graveyard ability")
    pg.evaluate("fresh(['Rugged Ridge', 'Rugged Ridge', 'Rugged Ridge', 'Rugged Ridge'], lands('Swamp', 2)); aiGame.activePlayer = 'ai'; aiGame.ai.graveyard = [mk('Razorlash Transmogrant')]; aiAIUseAbilities(() => {})"); pg.wait_for_timeout(500)
    ok(pg.evaluate("!!abf('Razorlash Transmogrant') && abf('Razorlash Transmogrant').counters === 1"), "the AI brings its Transmogrant back for {B}{B}")
    pg.evaluate("aiGame.activePlayer = 'player'")
    ok(pg.evaluate("aiCoverCard({ name: 'Razorlash Transmogrant', uid: 'cov' }).status") == 'auto', "support check: Razorlash Transmogrant automatic")

    # Dragonhawk: X counts creatures with power 4 or greater; cards stay playable until your end step; 2 damage per card left
    pg.evaluate("fresh(['Big Ogre', 'Grey Bear', ...lands('Mountain', 5)], [], [\"Dragonhawk, Fate's Tempest\"]); aiGame.player.library = [mk('Grey Bear'), mk('Swamp'), mk('Big Ogre'), ...lands('Swamp', 5).map(mk)]; aiGame.turn = 3; aiPlayerPlayCard(hand(\"Dragonhawk, Fate's Tempest\").uid)"); pg.wait_for_timeout(400)
    pg.evaluate("aiApplyAllReminders()"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ ex: aiGame.player.exile.map(c => c.name), until: aiGame.player.exile.map(c => c.playable && c.playable.until), delayed: (aiGame.delayed || []).length })")
    ok(r == {'ex': ['Grey Bear', 'Swamp'], 'until': [3, 3], 'delayed': 1}, f"Dragonhawk and Big Ogre have power 4+, so two cards are exiled, playable this turn: {r}")
    pg.evaluate("aiGame.player.landPlayed = false; aiPlayerPlayFromExile(aiGame.player.exile.find(c => c.name === 'Swamp').uid)"); pg.wait_for_timeout(200)
    pg.evaluate("aiFireTriggers('end', 'player', { active: 'player' }); aiFireTriggers('end', 'ai', { active: 'player' })"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ life: aiGame.ai.life, delayed: (aiGame.delayed || []).length })")
    ok(r == {'life': 38, 'delayed': 0}, f"you played the Swamp, so one card is left: 2 damage at your end step: {r}")
    r = pg.evaluate("aiCoverCard({ name: \"Dragonhawk, Fate's Tempest\", uid: 'cov' })")
    ok(r['status'] == 'auto', f"support check: Dragonhawk automatic: {[(l['status'], l['what']) for l in r['lines']]}")

    if errs: print("page errors:", errs)
    b.close()
print("errors", errs)
if bad: print(f"{len(bad)} check(s) failed")
