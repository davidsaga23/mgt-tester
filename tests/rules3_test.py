"""Third round of reported cards: kicker, choosing a creature type, playing cards from exile, "choose one" triggers,
life-gain and sacrifice triggers, graveyard triggers, Kalitas, Chaos Warp and more (run of 2026-12-24)."""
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
  C('Red Whelp', 'Creature — Dragon', '{2}{R}', '2', '2', 'Flying', ['R'], ['Flying']);
  C('Gold Idol', 'Artifact', '{4}', null, null, '', []);
  C('Kalitas, Traitor of Ghet', 'Legendary Creature — Vampire Warrior', '{2}{B}{B}', '3', '4', 'Lifelink\nIf a nontoken creature an opponent controls would die, instead exile that card and create a 2/2 black Zombie creature token.\n{2}{B}, Sacrifice another Vampire or Zombie: Put two +1/+1 counters on Kalitas.', ['B'], ['Lifelink']);
  C('Smothering Abomination', 'Creature — Eldrazi', '{2}{B}{B}', '4', '3', 'Devoid (This card has no color.)\nFlying\nAt the beginning of your upkeep, sacrifice a creature.\nWhenever you sacrifice a creature, draw a card.', [], ['Devoid', 'Flying']);
  C('Veinwitch Coven', 'Creature — Vampire Warlock', '{4}{B}', '3', '4', 'Menace\nWhenever you gain life, you may pay {B}. If you do, return target creature card from your graveyard to your hand.', ['B'], ['Menace']);
  C('Vat of Rebirth', 'Artifact', '{2}{B}', null, null, 'Whenever another artifact or creature you control is put into a graveyard from the battlefield, put an oil counter on this artifact.\n{2}{B}, {T}, Remove four oil counters from this artifact: Return target creature card from your graveyard to the battlefield. Activate only as a sorcery.', []);
  C('Patchwork Banner', 'Artifact', '{3}', null, null, 'As this artifact enters, choose a creature type.\nCreatures you control of the chosen type get +1/+1.\n{T}: Add one mana of any color.', []);
  C("Herald's Horn", 'Artifact', '{3}', null, null, 'As this artifact enters, choose a creature type.\nCreature spells you cast of the chosen type cost {1} less to cast.\nAt the beginning of your upkeep, look at the top card of your library. If it\'s a creature card of the chosen type, you may reveal it and put it into your hand.', []);
  C('Josu Vess, Lich Knight', 'Legendary Creature — Zombie Knight', '{2}{B}{B}', '4', '5', 'Kicker {5}{B} (You may pay an additional {5}{B} as you cast this spell.)\nMenace\nWhen Josu Vess enters, if he was kicked, create eight 2/2 black Zombie Knight creature tokens with menace.', ['B'], ['Kicker', 'Menace']);
  C('Anger', 'Creature — Incarnation', '{3}{R}', '2', '2', 'Haste\nAs long as this card is in your graveyard and you control a Mountain, creatures you control have haste.', ['R'], ['Haste']);
  C('Nogi, Draco-Zealot', 'Legendary Creature — Kobold Shaman', '{1}{R}{R}', '3', '3', 'Dragon spells you cast cost {1} less to cast.\nWhenever Nogi attacks, if you control three or more Dragons, until end of turn, Nogi becomes a Dragon with base power and toughness 5/5 and gains flying.', ['R']);
  C('Sarkhan, Dragon Ascendant', 'Legendary Creature — Human Druid', '{1}{R}', '2', '2', 'When Sarkhan enters, you may behold a Dragon. If you do, create a Treasure token. (To behold a Dragon, choose a Dragon you control or reveal a Dragon card from your hand.)\nWhenever a Dragon you control enters, put a +1/+1 counter on Sarkhan. Until end of turn, Sarkhan becomes a Dragon in addition to his other types and gains flying.', ['R']);
  C('Spit Flame', 'Instant', '{2}{R}', null, null, 'Spit Flame deals 4 damage to target creature.\nWhenever a Dragon you control enters, you may pay {R}. If you do, return this card from your graveyard to your hand.', ['R']);
  C("Chandra's Ignition", 'Sorcery', '{3}{R}{R}', null, null, 'Target creature you control deals damage equal to its power to each other creature and each opponent.', ['R']);
  C('Atsushi, the Blazing Sky', 'Legendary Creature — Dragon Spirit', '{2}{R}{R}', '4', '4', 'Flying, trample\nWhen Atsushi dies, choose one —\n• Exile the top two cards of your library. Until the end of your next turn, you may play those cards.\n• Create three Treasure tokens.', ['R'], ['Flying', 'Trample']);
  C('Chaos Warp', 'Instant', '{2}{R}', null, null, 'The owner of target permanent shuffles it into their library, then reveals the top card of their library. If it\'s a permanent card, they put it onto the battlefield.', ['R']);
  C('Count on Luck', 'Enchantment', '{R}{R}', null, null, 'At the beginning of your upkeep, exile the top card of your library. You may play that card this turn.', ['R']);
  C('Goldlust Triad', 'Creature — Dragon', '{3}{R}{R}', '4', '4', 'Flying\nMyriad\nWhenever this creature deals combat damage to a player, create a Treasure token.', ['R'], ['Flying', 'Myriad']);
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

    # Kalitas: your creatures that would die are exiled and the AI gets a Zombie
    pg.evaluate("fresh(['Grey Bear', 'Plain Zombie'], ['Kalitas, Traitor of Ghet']); aiToGraveyard('player', bf('Grey Bear'))")
    r = pg.evaluate("({ gy: aiGame.player.graveyard.length, exile: aiGame.player.exile.map(c => c.name), aiTokens: aiGame.ai.battlefield.filter(c => c.tokenData).length })")
    ok(r == {'gy': 0, 'exile': ['Grey Bear'], 'aiTokens': 1}, f"Kalitas exiles your dying Bear and the AI gets a Zombie: {r}")
    pg.evaluate("aiToGraveyard('ai', aiGame.ai.battlefield.find(c => c.tokenData))")
    ok(pg.evaluate("aiGame.player.battlefield.filter(c => c.tokenData).length") == 0, "Kalitas doesn't touch the AI's own creatures")

    # Smothering Abomination: upkeep sacrifice, then draw for the sacrifice
    pg.evaluate("fresh([], ['Smothering Abomination', 'Grey Bear']); window._h = aiGame.ai.hand.length; aiFireTriggers('upkeep', 'ai', { active: 'ai' })"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ bf: aiGame.ai.battlefield.map(c => c.name), drew: aiGame.ai.hand.length - _h })")
    ok(r == {'bf': ['Smothering Abomination'], 'drew': 1}, f"Smothering Abomination: the AI sacrifices its weaker Bear and draws: {r}")

    # Veinwitch Coven: gaining life lets you pay {B} to return a creature card
    pg.evaluate("fresh(['Veinwitch Coven', 'Swamp']); aiGame.player.graveyard = [mk('Big Ogre')]; aiRunActions(aiParseEffect('player', mk('Swamp'), 'you gain 2 life.', {})); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    pg.evaluate("if (aiGame.mode === 'optional') arAnswerOptional(true)"); pg.wait_for_timeout(200)
    pg.evaluate("if (aiGame.mode === 'target') arPickTarget({ type: 'gy', side: 'player', card: aiGame.player.graveyard[0] })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.hand.some(c => c.name === 'Big Ogre') && bf('Swamp').tapped"), "Veinwitch Coven returns the Ogre for {B} when you gain life")

    # Vat of Rebirth: oil counters from artifacts and creatures going to the graveyard, then reanimate
    pg.evaluate("fresh(['Vat of Rebirth', 'Gold Idol', 'Grey Bear', 'Plain Zombie', 'Swamp', 'Swamp', 'Swamp']); const t = aiMakeToken('player', AI_TOKEN_PRESETS.zombie, 1)[0]; ['Gold Idol', 'Grey Bear', 'Plain Zombie'].forEach(n => aiToGraveyard('player', bf(n))); aiToGraveyard('player', t); aiApplyAllReminders()"); pg.wait_for_timeout(300)
    ok(pg.evaluate("(bf('Vat of Rebirth').other || {}).oil") == 4, "Vat of Rebirth: four oil counters (artifact, two creatures, a token)")
    pg.evaluate("aiActivate('player', bf('Vat of Rebirth'), aiActivatedAbilities(bf('Vat of Rebirth'))[0])"); pg.wait_for_timeout(200)
    pg.evaluate("if (aiGame.mode === 'target') arPickTarget({ type: 'gy', side: 'player', card: aiGame.player.graveyard.find(c => c.name === 'Grey Bear') })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("!!bf('Grey Bear') && !(bf('Vat of Rebirth').other || {}).oil"), "Vat of Rebirth returns the Bear to the battlefield")

    # Chosen creature type
    pg.evaluate("fresh(['Plain Zombie', 'Grey Bear']); aiEnterBattlefield('player', mk('Patchwork Banner'))")
    ok(pg.evaluate("[bf('Patchwork Banner').chosenType, aiPT(bf('Plain Zombie')).power, aiPT(bf('Grey Bear')).power]") == ['zombie', 3, 2], "Patchwork Banner: Zombie chosen, Zombies get +1/+1")
    pg.evaluate("fresh([]); aiEnterBattlefield('player', mk(\"Herald's Horn\")); aiGame.player.library.unshift(mk('Plain Zombie'))")
    ok(pg.evaluate("aiCostAdjust('player', mk('Plain Zombie')).delta") == -1 and pg.evaluate("aiCostAdjust('player', mk('Grey Bear')).delta") == 0, "Herald's Horn: Zombies cost 1 less, Bears don't")
    pg.evaluate("aiFireTriggers('upkeep', 'player', { active: 'player' }); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.hand.some(c => c.name === 'Plain Zombie')"), "Herald's Horn puts the Zombie on top into your hand")

    # Kicker
    nine = "['Swamp','Swamp','Swamp','Swamp','Swamp','Swamp','Swamp','Swamp','Swamp','Swamp']"
    pg.evaluate(f"fresh({nine}, [], ['Josu Vess, Lich Knight']); aiPlayerPlayCard(hand('Josu Vess, Lich Knight').uid)"); pg.wait_for_timeout(200)
    ok(len(pg.query_selector_all("#aiManaChooser .ai-ab-opt")) == 2, "Josu Vess asks whether to kick")
    pg.evaluate("aiKickerClick(true)"); pg.wait_for_timeout(300); pg.evaluate("aiApplyAllReminders()"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.player.battlefield.filter(c => c.tokenData && aiHasKw(c, 'menace')).length") == 8, "kicked Josu Vess makes eight Zombie Knights with menace")
    pg.evaluate("fresh(['Swamp','Swamp','Swamp','Swamp'], [], ['Josu Vess, Lich Knight']); aiPlayerPlayCard(hand('Josu Vess, Lich Knight').uid)"); pg.wait_for_timeout(300); pg.evaluate("aiApplyAllReminders()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("!!bf('Josu Vess, Lich Knight') && aiGame.player.battlefield.filter(c => c.tokenData).length === 0"), "without enough mana it's cast unkicked and makes no tokens")

    # Anger in the graveyard; Nogi; Sarkhan; Spit Flame
    pg.evaluate("fresh(['Mountain']); aiGame.player.graveyard = [mk('Anger')]; const g = mk('Grey Bear'); aiEnterBattlefield('player', g); window._g = g")
    ok(pg.evaluate("aiCanAttack(_g)"), "Anger in your graveyard with a Mountain: new creatures can attack")
    pg.evaluate("aiGame.player.battlefield = aiGame.player.battlefield.filter(c => c.name !== 'Mountain')")
    ok(not pg.evaluate("aiCanAttack(_g)"), "no Mountain, no haste")
    pg.evaluate("fresh(['Nogi, Draco-Zealot', 'Red Whelp', 'Red Whelp', 'Red Whelp']); aiFireTriggers('attacks', 'player', { card: bf('Nogi, Draco-Zealot') }); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("[aiPT(bf('Nogi, Draco-Zealot')).power, aiHasKw(bf('Nogi, Draco-Zealot'), 'flying'), aiMatchesDesc(bf('Nogi, Draco-Zealot'), 'dragon', null)]") == [5, True, True], "Nogi becomes a 5/5 flying Dragon")
    pg.evaluate("aiEndOfTurnCleanup()")
    ok(pg.evaluate("aiPT(bf('Nogi, Draco-Zealot')).power") == 3, "and goes back at end of turn")
    pg.evaluate("fresh([], [], ['Red Whelp']); aiEnterBattlefield('player', mk('Sarkhan, Dragon Ascendant')); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    pg.evaluate("if (aiGame.mode === 'optional') arAnswerOptional(true)"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.battlefield.filter(c => c.tokenData && c.tokenData.treasure).length") == 1, "Sarkhan: behold the Dragon in hand, get a Treasure")
    pg.evaluate("aiEnterBattlefield('player', mk('Red Whelp')); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("[bf('Sarkhan, Dragon Ascendant').counters, aiHasKw(bf('Sarkhan, Dragon Ascendant'), 'flying')]") == [1, True], "a Dragon enters: Sarkhan gets a counter and flies")
    pg.evaluate("fresh(['Mountain']); aiGame.player.graveyard = [mk('Spit Flame')]; aiEnterBattlefield('player', mk('Red Whelp')); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    pg.evaluate("if (aiGame.mode === 'optional') arAnswerOptional(true)"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.hand.some(c => c.name === 'Spit Flame') && bf('Mountain').tapped"), "Spit Flame returns from the graveyard for {R} when a Dragon enters")

    # Chandra's Ignition, Atsushi's modes, Chaos Warp
    pg.evaluate("fresh(['Big Ogre', 'Grey Bear', 'Mountain', 'Mountain', 'Mountain', 'Mountain', 'Mountain'], ['Big Ogre'], [\"Chandra's Ignition\"]); aiPlayerPlayCard(hand(\"Chandra's Ignition\").uid)"); pg.wait_for_timeout(200)
    pg.evaluate("if (aiGame.mode === 'target') arPickTarget({ type: 'perm', side: 'player', card: bf('Big Ogre') })"); pg.wait_for_timeout(300)
    ok(pg.evaluate("[!!bf('Big Ogre'), !!bf('Grey Bear'), aiGame.ai.battlefield.length, aiGame.ai.life]") == [True, False, 0, 35], "Chandra's Ignition: the Ogre deals 5 to each other creature and to the AI")
    pg.evaluate("fresh(['Atsushi, the Blazing Sky']); aiToGraveyard('player', bf('Atsushi, the Blazing Sky')); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.mode") == 'modal', "Atsushi dies: you choose a mode")
    pg.evaluate("arAnswerModal(1)"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.battlefield.filter(c => c.tokenData && c.tokenData.treasure).length") == 3, "three Treasures")
    pg.evaluate("fresh([], ['Atsushi, the Blazing Sky']); aiGame.ai.library = [mk('Big Ogre'), mk('Grey Bear'), mk('Swamp')]; aiToGraveyard('ai', abf('Atsushi, the Blazing Sky'))"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.ai.exile.length + aiGame.ai.battlefield.filter(c => c.tokenData).length") > 0, "the AI's Atsushi picks a mode by itself")
    pg.evaluate("fresh(['Mountain', 'Mountain', 'Mountain'], ['Big Ogre'], ['Chaos Warp']); aiGame.ai.library = [mk('Swamp')]; aiPlayerPlayCard(hand('Chaos Warp').uid)"); pg.wait_for_timeout(200)
    pg.evaluate("if (aiGame.mode === 'target') arPickTarget({ type: 'perm', side: 'ai', card: abf('Big Ogre') })"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ bf: aiGame.ai.battlefield.map(c => c.name).sort(), lib: aiGame.ai.library.length })")
    ok(r['bf'] in (['Swamp'], ['Big Ogre']) and r['lib'] == 1, f"Chaos Warp shuffles the Ogre away and a revealed permanent card enters: {r}")

    # Count on Luck: play the exiled card this turn only
    pg.evaluate("fresh(['Count on Luck']); aiGame.player.library = [mk('Mountain'), mk('Swamp')]; aiFireTriggers('upkeep', 'player', { active: 'player' }); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    html = pg.evaluate("arZoneActions('player', 'exile', aiGame.player.exile[0])")
    ok('Play' in html, "the exiled Mountain shows a Play button")
    pg.evaluate("aiPlayerPlayFromExile(aiGame.player.exile[0].uid)"); pg.wait_for_timeout(200)
    ok(pg.evaluate("!!bf('Mountain') && aiGame.player.landPlayed"), "you play the Mountain from exile as your land for the turn")
    pg.evaluate("fresh(['Count on Luck']); aiGame.player.library = [mk('Grey Bear')]; aiFireTriggers('upkeep', 'player', { active: 'player' }); aiApplyAllReminders(); aiGame.turn += 1"); pg.wait_for_timeout(200)
    ok('Cast' not in pg.evaluate("arZoneActions('player', 'exile', aiGame.player.exile[0])"), "next turn it can't be played any more")

    cov = pg.evaluate("['Kalitas, Traitor of Ghet', 'Smothering Abomination', 'Veinwitch Coven', 'Vat of Rebirth', 'Patchwork Banner', \"Herald's Horn\", 'Josu Vess, Lich Knight', 'Anger', 'Nogi, Draco-Zealot', 'Sarkhan, Dragon Ascendant', 'Spit Flame', \"Chandra's Ignition\", 'Atsushi, the Blazing Sky', 'Chaos Warp', 'Count on Luck', 'Goldlust Triad'].map(n => n + ':' + aiCoverCard({ name: n, uid: 'c' }).status)")
    ok(all(c.endswith(':auto') for c in cov), f"support check shows these as automatic: {cov}")
    b.close()
if bad: print("FAIL " + "; ".join(bad))
print("errors", errs)
