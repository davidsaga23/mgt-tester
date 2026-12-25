"""Fifth batch of reported cards (nightly run of 2026-12-25): extra combat phases and dethrone (Hellkite Charger,
Scourge of the Throne), Treasure mana feedback (Rapacious Dragon), "pay any amount" and kept red mana (Leyline Tyrant),
ward and "becomes the target" (Forum Necroscribe, Zul Ashur, Thunderbreak Regent), spells that target a creature,
casting a card from the graveyard this turn (Zul Ashur), hideaway (Spinerock Knoll)."""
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
  C('Grey Bear', 'Creature — Bear', '{1}{G}', '2', '2', '', ['G']);
  C('Big Ogre', 'Creature — Ogre', '{4}{R}', '5', '5', '', ['R']);
  C('Hellkite Charger', 'Creature — Dragon', '{4}{R}{R}', '5', '5', 'Flying, haste\nWhenever this creature attacks, you may pay {5}{R}{R}. If you do, untap all attacking creatures and after this phase, there is an additional combat phase.', ['R'], ['Flying', 'Haste']);
  C('Scourge of the Throne', 'Creature — Dragon', '{4}{R}{R}', '5', '5', 'Flying\nDethrone (Whenever this creature attacks the player with the most life or tied for most life, put a +1/+1 counter on it.)\nWhenever this creature attacks for the first time each turn, if it\'s attacking the player with the most life or tied for most life, untap all attacking creatures. After this phase, there is an additional combat phase.', ['R'], ['Flying', 'Dethrone']);
  C('Leyline Tyrant', 'Creature — Dragon', '{2}{R}{R}', '4', '4', "Flying\nYou don't lose unspent red mana as steps and phases end.\nWhen this creature dies, you may pay any amount of {R}. When you do, it deals that much damage to any target.", ['R'], ['Flying']);
  C('Plain Zombie', 'Creature — Zombie', '{1}{B}', '2', '2', '', ['B']);
  C('Kill Spell', 'Instant', '{1}{B}', null, null, 'Destroy target creature.', ['B']);
  C('Burn Bear', 'Sorcery', '{1}{R}', null, null, 'Burn Bear deals 3 damage to target creature.', ['R']);
  C('Draw Two', 'Sorcery', '{2}{U}', null, null, 'Draw two cards.', ['U']);
  C('Forum Necroscribe', 'Creature — Troll Warlock', '{5}{B}', '5', '4', 'Ward—Discard a card.\nRepartee — Whenever you cast an instant or sorcery spell that targets a creature, return target creature card from your graveyard to the battlefield.', ['B']);
  C('Zul Ashur, Lich Lord', 'Legendary Creature — Zombie Warlock', '{1}{B}', '1', '2', 'Ward—Pay 2 life. (Whenever this creature becomes the target of a spell or ability an opponent controls, counter it unless that player pays 2 life.)\n{T}: You may cast target Zombie creature card from your graveyard this turn.', ['B']);
  C('Thunderbreak Regent', 'Creature — Dragon', '{2}{R}{R}', '4', '4', 'Flying\nWhenever a Dragon you control becomes the target of a spell or ability an opponent controls, this creature deals 3 damage to that player.', ['R'], ['Flying']);
  C('Spinerock Knoll', 'Land', '', null, null, 'Hideaway 4 (When this land enters, look at the top four cards of your library, exile one face down, then put the rest on the bottom in a random order.)\nThis land enters tapped.\n{T}: Add {R}.\n{R}, {T}: You may play the exiled card without paying its mana cost if an opponent was dealt 7 or more damage this turn.', []);
  C('Rapacious Dragon', 'Creature — Dragon', '{4}{R}', '3', '3', 'Flying\nWhen this creature enters, create two Treasure tokens. (They\'re artifacts with "{T}, Sacrifice this token: Add one mana of any color.")', ['R'], ['Flying']);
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
      window.fresh = (mine, theirs, lib) => { const P = aiGame.player, A = aiGame.ai;
        P.battlefield = (mine || []).map(mk); A.battlefield = (theirs || []).map(mk); P.graveyard = []; A.graveyard = []; P.exile = []; A.exile = []; aiGame.stack = [];
        P.hand = []; A.hand = []; P.life = 40; A.life = 40; P.pool = aiEmptyPool(); A.pool = aiEmptyPool();
        P.library = (lib || []).map(mk).concat(Array.from({ length: 10 }, () => mk('Swamp'))); A.library = (lib || []).map(mk).concat(Array.from({ length: 10 }, () => mk('Swamp')));
        aiGame.reminders = []; aiGame.mode = null; aiGame.step = 'main1'; aiGame.activePlayer = 'player'; aiGame.choosing = null; aiGame.targeting = null; aiGame.optionalAsk = null; aiGame.log = []; aiRender(); };
      window.bf = n => aiGame.player.battlefield.find(c => c.name === n);
      window.abf = n => aiGame.ai.battlefield.find(c => c.name === n);
      window.lands = (n, k) => Array.from({ length: k }, () => n); }""")


    # Hellkite Charger: pay {5}{R}{R} after the first combat, attackers untap and a second combat starts
    pg.evaluate("fresh(['Hellkite Charger', 'Grey Bear', ...lands('Mountain', 7)]); aiGame.player.battlefield.forEach(c => c.summonSick = false); aiGoToCombat(); aiAttackAll(); aiConfirmAttack()"); pg.wait_for_timeout(400)
    r = pg.evaluate("({ life: aiGame.ai.life, rem: aiGame.reminders.length, step: aiGame.step })")
    ok(r == {'life': 33, 'rem': 1, 'step': 'main2'}, f"first combat deals 7 and the Charger's trigger waits: {r}")
    pg.evaluate("aiApplyAllReminders()"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.mode") == 'optional', "the Charger asks whether to pay {5}{R}{R}")
    pg.evaluate("arAnswerOptional(true)"); pg.wait_for_timeout(400)
    r = pg.evaluate("({ mode: aiGame.mode, step: aiGame.step, tapped: [bf('Hellkite Charger').tapped, bf('Grey Bear').tapped], lands: aiGame.player.battlefield.filter(c => c.name === 'Mountain' && c.tapped).length })")
    ok(r == {'mode': 'attack', 'step': 'combat', 'tapped': [False, False], 'lands': 7}, f"paying untaps the attackers and opens an additional combat: {r}")
    pg.screenshot(path="out/extra_combat.png")
    pg.evaluate("aiAttackAll(); aiConfirmAttack()"); pg.wait_for_timeout(400)
    r = pg.evaluate("({ life: aiGame.ai.life, mode: aiGame.mode, step: aiGame.step, extra: aiGame.extraCombats })")
    ok(r == {'life': 26, 'mode': None, 'step': 'main2', 'extra': 0}, f"second combat deals 7 more, then main 2: {r}")
    pg.evaluate("aiApplyAllReminders()"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.mode") is None and pg.evaluate("aiGame.step") == 'main2', "no mana left: the second trigger does nothing")
    pg.evaluate("fresh(['Hellkite Charger', ...lands('Mountain', 7)]); bf('Hellkite Charger').summonSick = false; aiGoToCombat(); aiAttackAll(); aiConfirmAttack(); aiApplyAllReminders()"); pg.wait_for_timeout(300)
    pg.evaluate("arAnswerOptional(false)"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.mode") is None and pg.evaluate("bf('Hellkite Charger').tapped"), "declining keeps one combat")

    # Scourge of the Throne on the AI's side: dethrone counter, untap and a second combat when tied for most life
    pg.evaluate("""fresh([], ['Scourge of the Throne', 'Big Ogre']); aiGame.activePlayer = 'ai'; aiGame.ai.battlefield.forEach(c => c.summonSick = false); aiGame.turn = 5;
      aiGame.ai.hand = []; aiAICombat()"""); pg.wait_for_timeout(800)
    r = pg.evaluate("({ life: aiGame.player.life, counters: (abf('Scourge of the Throne') || {}).counters, log: aiGame.log.map(l => l.msg).filter(m => /Additional combat/.test(m)).length })")
    ok(r == {'life': 18, 'counters': 1, 'log': 1}, f"AI Scourge: 6 + 5, then 6 + 5 in the extra combat (you now have less life, so no second dethrone counter), one extra combat only: {r}")
    pg.evaluate("""fresh([], ['Scourge of the Throne', 'Big Ogre']); aiGame.player.life = 20; aiGame.activePlayer = 'ai'; aiGame.ai.battlefield.forEach(c => c.summonSick = false); aiGame.turn = 7;
      aiGame.ai.hand = []; aiAICombat()"""); pg.wait_for_timeout(800)
    r = pg.evaluate("({ life: aiGame.player.life, counters: (abf('Scourge of the Throne') || {}).counters })")
    ok(r == {'life': 10, 'counters': 0}, f"attacking a player with less life: no counter, no extra combat: {r}")

    # Rapacious Dragon (issue 5): two Treasures; a Treasure gives one mana of the colour you pick and says where it went
    pg.evaluate("fresh(lands('Mountain', 5)); aiGame.player.battlefield.forEach(c => aiAddMana(c.uid, 0)); aiGame.player.hand = [mk('Rapacious Dragon')]; aiPlayerPlayCard(aiGame.player.hand[0].uid)"); pg.wait_for_timeout(600)
    pg.evaluate("aiApplyAllReminders()"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.player.battlefield.filter(c => c.name === 'Treasure').length") == 2, "Rapacious Dragon makes two Treasures")
    pg.evaluate("aiPlayerTap(bf('Treasure').uid)"); pg.wait_for_timeout(200)
    ok(pg.query_selector("#aiManaChooser") is not None, "clicking a Treasure asks for a colour")
    pg.click("#aiManaChooser button:has-text('G')"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ G: aiGame.player.pool.G, treasures: aiGame.player.battlefield.filter(c => c.name === 'Treasure').length, toast: (document.querySelector('.toast, #toast') || {}).textContent || '', pool: !!document.querySelector('.ar-pool') })")
    ok(r['G'] == 1 and r['treasures'] == 1 and 'mana pool' in r['toast'] and r['pool'], f"the Treasure is sacrificed, {{G}} is in the pool and a message says where: {r}")
    pg.evaluate("bf('Rapacious Dragon').summonSick = false; aiPlayerTap(bf('Rapacious Dragon').uid)"); pg.wait_for_timeout(100)
    first = pg.evaluate("bf('Rapacious Dragon').tapped")
    pg.evaluate("aiPlayerTap(bf('Rapacious Dragon').uid)"); pg.wait_for_timeout(100)
    ok(first is False and pg.evaluate("bf('Rapacious Dragon').tapped") is True, "a creature with no {T} ability is only tapped by hand on a second click")

    # Leyline Tyrant: when it dies you choose how much {R} to pay, it deals that much damage; red mana stays in your pool
    pg.evaluate("fresh(['Leyline Tyrant', ...lands('Mountain', 3)], ['Big Ogre']); aiToGraveyard('player', bf('Leyline Tyrant')); aiApplyAllReminders()"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.mode") == 'optional', "Leyline Tyrant dying asks whether to pay {R}")
    pg.evaluate("arAnswerOptional(true)"); pg.wait_for_timeout(300)
    ok(pg.query_selector("#arOptional button:has-text('3')") is not None and pg.query_selector("#arOptional button:has-text('4')") is None, "you pick 1 to 3 red (three Mountains)")
    pg.screenshot(path="out/pay_any.png")
    pg.click("#arOptional button:has-text('3')"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.mode") == 'target', "after paying, it asks for a target")
    pg.evaluate("arPickTarget({ type: 'player', side: 'ai' })"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ life: aiGame.ai.life, tapped: aiGame.player.battlefield.filter(c => c.tapped).length })")
    ok(r == {'life': 37, 'tapped': 3}, f"paying all three red deals 3 to the AI: {r}")
    pg.evaluate("fresh([], ['Leyline Tyrant', ...lands('Mountain', 5)]); aiToGraveyard('ai', abf('Leyline Tyrant'))"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.player.life") == 35, f"the AI's Tyrant pays its five red at you: {pg.evaluate('aiGame.player.life')}")
    pg.evaluate("fresh(['Leyline Tyrant', 'Mountain', 'Swamp']); aiGame.player.battlefield.filter(c => !aiIsCreature(c)).forEach(c => aiAddMana(c.uid, 0)); aiEmptyPoolStep('player')")
    r = pg.evaluate("({ R: aiGame.player.pool.R, B: aiGame.player.pool.B })")
    ok(r == {'R': 1, 'B': 0}, f"red mana stays when the step ends, black does not: {r}")

    # Ward, discard a card (Forum Necroscribe is yours): the AI's removal is countered when it can't discard
    pg.evaluate("fresh(['Forum Necroscribe'], lands('Swamp', 2)); aiGame.ai.hand = [mk('Kill Spell')]; aiCastSpell('ai', aiGame.ai.hand[0], 'hand'); aiStackSettle(() => {})"); pg.wait_for_timeout(400)
    r = pg.evaluate("({ alive: !!bf('Forum Necroscribe'), gy: aiGame.ai.graveyard.map(c => c.name), stack: aiGame.stack.length })")
    ok(r == {'alive': True, 'gy': ['Kill Spell'], 'stack': 0}, f"ward counters Kill Spell when the AI has no card to discard: {r}")
    pg.evaluate("fresh(['Forum Necroscribe'], lands('Swamp', 2)); aiGame.ai.hand = [mk('Kill Spell'), mk('Grey Bear')]; aiCastSpell('ai', aiGame.ai.hand[0], 'hand'); aiStackSettle(() => {})"); pg.wait_for_timeout(400)
    r = pg.evaluate("({ alive: !!bf('Forum Necroscribe'), gy: aiGame.ai.graveyard.map(c => c.name).sort() })")
    ok(r == {'alive': False, 'gy': ['Grey Bear', 'Kill Spell']}, f"the AI discards for ward and Kill Spell resolves: {r}")
    # Ward, pay 2 life (the AI's Zul Ashur): you choose to pay or let your spell be countered
    pg.evaluate("fresh(lands('Swamp', 2), ['Zul Ashur, Lich Lord']); aiGame.player.hand = [mk('Kill Spell')]; aiPlayerPlayCard(aiGame.player.hand[0].uid)"); pg.wait_for_timeout(300)
    pg.evaluate("arPickTarget({ type: 'perm', side: 'ai', card: abf('Zul Ashur, Lich Lord') })"); pg.wait_for_timeout(400)
    ok(pg.evaluate("aiGame.mode") == 'optional' and pg.query_selector("#arOptional") is not None, "ward asks you to pay 2 life")
    pg.screenshot(path="out/ward_ask.png")
    pg.evaluate("arAnswerOptional(true)"); pg.wait_for_timeout(400)
    r = pg.evaluate("({ life: aiGame.player.life, zul: !!abf('Zul Ashur, Lich Lord'), stack: aiGame.stack.length })")
    ok(r == {'life': 38, 'zul': False, 'stack': 0}, f"paying 2 life lets Kill Spell destroy Zul Ashur: {r}")
    pg.evaluate("fresh(lands('Swamp', 2), ['Zul Ashur, Lich Lord']); aiGame.player.hand = [mk('Kill Spell')]; aiPlayerPlayCard(aiGame.player.hand[0].uid)"); pg.wait_for_timeout(300)
    pg.evaluate("arPickTarget({ type: 'perm', side: 'ai', card: abf('Zul Ashur, Lich Lord') })"); pg.wait_for_timeout(400)
    pg.evaluate("arAnswerOptional(false)"); pg.wait_for_timeout(400)
    r = pg.evaluate("({ life: aiGame.player.life, zul: !!abf('Zul Ashur, Lich Lord'), gy: aiGame.player.graveyard.map(c => c.name) })")
    ok(r == {'life': 40, 'zul': True, 'gy': ['Kill Spell']}, f"declining counters Kill Spell: {r}")
    # Thunderbreak Regent (the AI's): targeting its Dragon costs you 3 life
    pg.evaluate("fresh(lands('Mountain', 2), ['Thunderbreak Regent']); aiGame.player.hand = [mk('Burn Bear')]; aiPlayerPlayCard(aiGame.player.hand[0].uid)"); pg.wait_for_timeout(300)
    pg.evaluate("arPickTarget({ type: 'perm', side: 'ai', card: abf('Thunderbreak Regent') })"); pg.wait_for_timeout(400)
    ok(pg.evaluate("aiGame.player.life") == 37, f"Thunderbreak Regent deals 3 to you when you target it: {pg.evaluate('aiGame.player.life')}")
    pg.evaluate("fresh(['Thunderbreak Regent'], lands('Swamp', 2)); aiGame.ai.hand = [mk('Kill Spell')]; aiCastSpell('ai', aiGame.ai.hand[0], 'hand'); aiStackSettle(() => {})"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.reminders.map(r => r.name)") == ['Thunderbreak Regent'], "your Regent triggers when the AI aims Kill Spell at it")
    pg.evaluate("aiApplyAllReminders()"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.ai.life") == 37, f"and deals 3 to the AI: {pg.evaluate('aiGame.ai.life')}")
    pg.evaluate("fresh(['Thunderbreak Regent', 'Grey Bear'], lands('Mountain', 2)); aiGame.activePlayer = 'ai'; aiGame.ai.hand = [mk('Burn Bear')]; aiCastSpell('ai', aiGame.ai.hand[0], 'hand'); aiStackSettle(() => {})"); pg.wait_for_timeout(300)
    ok(pg.evaluate("bf('Grey Bear')") is None and pg.evaluate("aiGame.reminders.length") == 0, "the AI burning your Grey Bear (not a Dragon) does not trigger it")

    # Forum Necroscribe repartee: your spell that targets a creature brings back a creature card from your graveyard
    pg.evaluate("fresh(['Forum Necroscribe', ...lands('Mountain', 3)], ['Big Ogre']); aiGame.player.graveyard = [mk('Grey Bear')]; aiGame.player.hand = [mk('Burn Bear'), mk('Draw Two')]; aiPlayerPlayCard(aiGame.player.hand[0].uid)"); pg.wait_for_timeout(300)
    pg.evaluate("arPickTarget({ type: 'perm', side: 'ai', card: abf('Big Ogre') })"); pg.wait_for_timeout(400)
    ok(pg.evaluate("aiGame.reminders.map(r => r.name)") == ['Forum Necroscribe'], "casting Burn Bear at a creature triggers Forum Necroscribe")
    pg.evaluate("aiApplyAllReminders()"); pg.wait_for_timeout(300)
    if pg.evaluate("aiGame.mode") == 'target': pg.evaluate("arPickTarget({ type: 'gy', side: 'player', card: aiGame.player.graveyard.find(c => c.name === 'Grey Bear') })"); pg.wait_for_timeout(300)
    ok(pg.evaluate("!!bf('Grey Bear')"), "Grey Bear returns to the battlefield")
    pg.evaluate("aiGame.reminders = []; aiGame.player.hand = [mk('Draw Two')]; aiGame.player.battlefield.forEach(c => c.tapped = false); aiPlayerPlayCard(aiGame.player.hand[0].uid)"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.reminders.length") == 0, "a spell without a creature target does not trigger it")

    # Zul Ashur (yours): {T} lets you cast a Zombie creature card from your graveyard this turn
    pg.evaluate("fresh(['Zul Ashur, Lich Lord', ...lands('Swamp', 2)]); bf('Zul Ashur, Lich Lord').summonSick = false; aiGame.player.graveyard = [mk('Plain Zombie'), mk('Grey Bear')]; aiActivate('player', bf('Zul Ashur, Lich Lord'), aiActivatedAbilities(bf('Zul Ashur, Lich Lord'))[0])"); pg.wait_for_timeout(400)
    legal = pg.evaluate("aiGame.targeting ? aiAllTargets(aiGame.targeting.action.target.test).map(t => t.card.name) : 'no targeting: ' + aiGame.mode")
    ok(legal == ['Plain Zombie'], f"only the Zombie card can be chosen: {legal}")
    if pg.evaluate("aiGame.mode") == 'target': pg.evaluate("arPickTarget({ type: 'gy', side: 'player', card: aiGame.player.graveyard[0] })"); pg.wait_for_timeout(300)
    pg.evaluate("aiStackSettle(() => {})"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ z: aiCanCastFromGraveyard('player', aiGame.player.graveyard.find(c => c.name === 'Plain Zombie')), b: aiCanCastFromGraveyard('player', aiGame.player.graveyard.find(c => c.name === 'Grey Bear')) })")
    ok(r == {'z': True, 'b': False}, f"Plain Zombie can be cast from the graveyard, Grey Bear can't: {r}")
    pg.evaluate("aiPlayerCastFromGraveyard(aiGame.player.graveyard.find(c => c.name === 'Plain Zombie').uid)"); pg.wait_for_timeout(400)
    ok(pg.evaluate("!!bf('Plain Zombie')"), "Plain Zombie is cast from the graveyard")
    ok(not pg.evaluate("(() => { const c = mk('Plain Zombie'); c.gyPlayable = { side: 'player', turn: aiGame.turn }; aiGame.turn++; return aiGraveyardCastOk('player', c); })()"), "the permission is only for that turn")

    # Spinerock Knoll: hideaway 4, then play the hidden card free once the AI was dealt 7 damage this turn
    pg.evaluate("fresh(lands('Mountain', 1), [], ['Grey Bear', 'Big Ogre', 'Draw Two', 'Plain Zombie']); aiGame.player.hand = [mk('Spinerock Knoll')]; aiPlayerPlayCard(aiGame.player.hand[0].uid)"); pg.wait_for_timeout(300)
    pg.evaluate("aiApplyAllReminders()"); pg.wait_for_timeout(300)
    ok(pg.query_selector("#arOptional .hide-pick") is not None, "hideaway shows the top four to pick from")
    pg.screenshot(path="out/hideaway.png")
    pg.evaluate("arHideawayPick(1)"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ ex: aiGame.player.exile.map(c => c.name), lib: aiGame.player.library.length, bottom: aiGame.player.library.slice(-3).map(c => c.name).sort(), hid: !!bf('Spinerock Knoll').hidden, tapped: bf('Spinerock Knoll').tapped })")
    ok(r == {'ex': ['Big Ogre'], 'lib': 13, 'bottom': ['Draw Two', 'Grey Bear', 'Plain Zombie'], 'hid': True, 'tapped': True}, f"Big Ogre is hidden, the other three go to the bottom: {r}")
    pg.evaluate("bf('Spinerock Knoll').tapped = false; aiActivate('player', bf('Spinerock Knoll'), aiActivatedAbilities(bf('Spinerock Knoll'))[0])"); pg.wait_for_timeout(300)
    pg.evaluate("aiStackSettle(() => {})"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.player.exile.length") == 1 and pg.evaluate("aiGame.mode") is None, "without 7 damage dealt this turn nothing happens")
    pg.evaluate("bf('Spinerock Knoll').tapped = false; aiGame.player.battlefield.push(mk('Mountain')); aiDamageT({ type: 'player', side: 'ai' }, 7); aiActivate('player', bf('Spinerock Knoll'), aiActivatedAbilities(bf('Spinerock Knoll'))[0])"); pg.wait_for_timeout(300)
    pg.evaluate("aiStackSettle(() => {})"); pg.wait_for_timeout(300)
    if pg.evaluate("aiGame.mode") == 'optional': pg.evaluate("arAnswerOptional(true)"); pg.wait_for_timeout(400)
    ok(pg.evaluate("!!bf('Big Ogre')") and pg.evaluate("aiGame.player.exile.length") == 0, "after 7 damage, Big Ogre is played for free")
    pg.evaluate("fresh([], [], ['Grey Bear', 'Big Ogre', 'Draw Two', 'Plain Zombie']); aiGame.activePlayer = 'ai'; aiEnterBattlefield('ai', mk('Spinerock Knoll'))"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ ex: aiGame.ai.exile.map(c => c.name + (c.faceDown ? ' (face down)' : '')), pile: [...document.querySelectorAll('.ar-zpile.z-exile img')].some(i => i.alt === 'Big Ogre') })")
    ok(r['ex'] in (['Big Ogre (face down)'],) and r['pile'] is False, f"the AI hides its best card face down, and you can't see it: {r}")

    cov = pg.evaluate("['Hellkite Charger', 'Scourge of the Throne', 'Rapacious Dragon', 'Leyline Tyrant', 'Forum Necroscribe', 'Zul Ashur, Lich Lord', 'Thunderbreak Regent', 'Spinerock Knoll'].map(n => n + ':' + aiCoverCard({ name: n, uid: 'c' }).status)")
    ok(all(c.endswith(':auto') for c in cov), f"support check shows these as automatic: {cov}")
    b.close()
print("errors", errs)
if errs: print("FAIL page errors: " + "; ".join(errs[:3]))
if bad: print("FAIL " + "; ".join(bad))
