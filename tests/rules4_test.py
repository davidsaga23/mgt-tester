"""Fourth batch of reported cards (run of 2026-12-24, nightly): Headless Rider with Soulless One, discover and
"cast it without paying its mana cost" (Hit the Mother Lode, Breaching Dragonstorm), life lost this turn and
"can't gain life" (Archfiend of Despair), gift (Consumed by Greed), lieutenant (Tyrant's Familiar)."""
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
  C('Grey Bear', 'Creature — Bear', '{1}{G}', '2', '2', '', ['G']);
  C('Big Ogre', 'Creature — Ogre', '{4}{R}', '5', '5', '', ['R']);
  C('Plain Zombie', 'Creature — Zombie', '{1}{B}', '2', '2', '');
  C('Small Dragon', 'Creature — Dragon', '{2}{R}', '2', '2', 'Flying', ['R'], ['Flying']);
  C('Huge Wurm', 'Creature — Wurm', '{7}{G}{G}', '9', '9', '', ['G']);
  C('Draw Two', 'Sorcery', '{2}{U}', null, null, 'Draw two cards.', ['U']);
  C('Burn Bear', 'Sorcery', '{1}{R}', null, null, 'Burn Bear deals 3 damage to target creature.', ['R']);
  C('Healing Drop', 'Instant', '{W}', null, null, 'You gain 3 life.', ['W']);
  C('Headless Rider', 'Creature — Zombie', '{2}{B}', '3', '1', 'Whenever this creature or another nontoken Zombie you control dies, create a 2/2 black Zombie creature token.');
  C('Soulless One', 'Creature — Zombie Avatar', '{3}{B}', '*', '*', "Soulless One's power and toughness are each equal to the number of Zombies on the battlefield plus the number of Zombie cards in all graveyards.");
  C('Hit the Mother Lode', 'Sorcery', '{4}{R}{R}{R}', null, null, "Discover 10. If the discovered card's mana value is less than 10, create a number of tapped Treasure tokens equal to the difference. (To discover 10, exile cards from the top of your library until you exile a nonland card with mana value 10 or less. Cast it without paying its mana cost or put it into your hand. Put the rest on the bottom in a random order.)", ['R']);
  C('Breaching Dragonstorm', 'Enchantment', '{4}{R}', null, null, "When this enchantment enters, exile cards from the top of your library until you exile a nonland card. You may cast it without paying its mana cost if that spell's mana value is 8 or less. If you don't, put that card into your hand.\nWhen a Dragon you control enters, return this enchantment to its owner's hand.", ['R']);
  C('Archfiend of Despair', 'Creature — Demon', '{6}{B}{B}', '6', '6', "Flying\nYour opponents can't gain life.\nAt the beginning of each end step, each opponent loses life equal to the life that player lost this turn. (Damage causes loss of life.)", ['B'], ['Flying']);
  C('Consumed by Greed', 'Instant', '{1}{B}{B}', null, null, 'Gift a card (You may promise an opponent a gift as you cast this spell. If you do, they draw a card before its other effects.)\nTarget opponent sacrifices a creature with the greatest power among creatures they control. If the gift was promised, return target creature card from your graveyard to your hand.');
  C("Tyrant's Familiar", 'Creature — Dragon', '{5}{R}{R}', '5', '5', 'Flying, haste\nLieutenant — As long as you control your commander, this creature gets +2/+2 and has "Whenever this creature attacks, it deals 7 damage to target creature defending player controls."', ['R'], ['Flying', 'Haste']);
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

    # Headless Rider (issue 4): Soulless One no longer enters as a 0/0 and dies; the Rider only triggers on real deaths
    pg.evaluate("fresh(['Headless Rider', ...lands('Swamp', 6)]); aiGame.player.hand = [mk('Soulless One')]; aiPlayerPlayCard(aiGame.player.hand[0].uid)"); pg.wait_for_timeout(400)
    r = pg.evaluate("({ pt: bf('Soulless One') && aiPT(bf('Soulless One')), gy: aiGame.player.graveyard.map(c => c.name), rem: aiGame.reminders.length })")
    ok(r['pt'] == {'power': 2, 'toughness': 2} and r['gy'] == [] and r['rem'] == 0, f"Soulless One enters as a 2/2 next to Headless Rider and nothing dies: {r}")
    pg.evaluate("fresh(['Headless Rider', 'Grey Bear']); aiToGraveyard('player', bf('Grey Bear'))")
    ok(pg.evaluate("aiGame.reminders.length") == 0, "a non-Zombie dying does not trigger Headless Rider")
    pg.evaluate("fresh(['Headless Rider', 'Soulless One']); aiToGraveyard('player', bf('Soulless One')); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.battlefield.filter(c => c.tokenData && c.name === 'Zombie').length") == 1, "Soulless One dying makes one Zombie token")

    # Hit the Mother Lode: discover 10, cast the found card free, tapped Treasures for the difference
    pg.evaluate("fresh(lands('Mountain', 7), [], ['Mountain', 'Mountain', 'Draw Two']); aiGame.player.hand = [mk('Hit the Mother Lode')]; aiPlayerPlayCard(aiGame.player.hand[0].uid)"); pg.wait_for_timeout(400)
    ok(pg.evaluate("aiGame.mode") == 'optional' and pg.query_selector("#arOptional") is not None, "discover asks whether to cast Draw Two for free")
    pg.screenshot(path="out/free_cast_ask.png")
    pg.evaluate("arAnswerOptional(true)"); pg.wait_for_timeout(400)
    r = pg.evaluate("({ hand: aiGame.player.hand.length, treasures: aiGame.player.battlefield.filter(c => c.name === 'Treasure').map(c => c.tapped), gy: aiGame.player.graveyard.map(c => c.name), bottom: aiGame.player.library.slice(-2).map(c => c.name), stack: aiGame.stack.length, mode: aiGame.mode })")
    ok(r['hand'] == 2 and r['treasures'] == [True] * 7 and sorted(r['gy']) == ['Draw Two', 'Hit the Mother Lode'] and r['bottom'] == ['Mountain', 'Mountain'] and r['stack'] == 0 and r['mode'] is None,
       f"Draw Two is cast free (2 cards), 7 tapped Treasures, the Mountains go to the bottom: {r}")
    pg.evaluate("fresh(lands('Mountain', 7), [], ['Huge Wurm']); aiGame.player.hand = [mk('Hit the Mother Lode')]; aiPlayerPlayCard(aiGame.player.hand[0].uid)"); pg.wait_for_timeout(300)
    pg.evaluate("arAnswerOptional(false)"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ hand: aiGame.player.hand.map(c => c.name), treasures: aiGame.player.battlefield.filter(c => c.name === 'Treasure').length })")
    ok(r == {'hand': ['Huge Wurm'], 'treasures': 1}, f"saying no puts the 9-drop into your hand, 1 Treasure: {r}")
    pg.evaluate("fresh(lands('Mountain', 7), ['Grey Bear'], ['Burn Bear']); aiGame.player.hand = [mk('Hit the Mother Lode')]; aiPlayerPlayCard(aiGame.player.hand[0].uid)"); pg.wait_for_timeout(300)
    pg.evaluate("arAnswerOptional(true)"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.mode") == 'target', "a free spell with a target asks for its target")
    pg.evaluate("arPickTarget({ type: 'perm', side: 'ai', card: abf('Grey Bear') })"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ bear: !!abf('Grey Bear'), treasures: aiGame.player.battlefield.filter(c => c.name === 'Treasure').length, gy: aiGame.player.graveyard.map(c => c.name).sort() })")
    ok(r == {'bear': False, 'treasures': 8, 'gy': ['Burn Bear', 'Hit the Mother Lode']}, f"Burn Bear kills the AI's Bear, 8 Treasures: {r}")
    pg.evaluate("fresh([], lands('Mountain', 7), ['Big Ogre']); aiGame.activePlayer = 'ai'; aiGame.ai.hand = [mk('Hit the Mother Lode')]; aiCastSpell('ai', aiGame.ai.hand[0], 'hand'); aiStackSettle()"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ ogre: !!abf('Big Ogre'), treasures: aiGame.ai.battlefield.filter(c => c.name === 'Treasure').length })")
    ok(r == {'ogre': True, 'treasures': 5}, f"the AI casts its discovered Big Ogre free and gets 5 Treasures: {r}")

    # Breaching Dragonstorm: free cast if mana value 8 or less, otherwise into the hand; a Dragon entering bounces it
    pg.evaluate("fresh([], [], ['Swamp', 'Big Ogre']); aiEnterBattlefield('player', mk('Breaching Dragonstorm')); aiApplyAllReminders()"); pg.wait_for_timeout(300)
    pg.evaluate("arAnswerOptional(true)"); pg.wait_for_timeout(300)
    ok(pg.evaluate("!!bf('Big Ogre') && aiGame.player.hand.length === 0"), "Breaching Dragonstorm casts the Ogre for free")
    pg.evaluate("fresh([], [], ['Huge Wurm']); aiEnterBattlefield('player', mk('Breaching Dragonstorm')); aiApplyAllReminders()"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ mode: aiGame.mode, hand: aiGame.player.hand.map(c => c.name) })")
    ok(r == {'mode': None, 'hand': ['Huge Wurm']}, f"a 9-drop can't be cast this way and goes to the hand without a question: {r}")
    pg.evaluate("fresh(['Breaching Dragonstorm']); aiEnterBattlefield('player', mk('Small Dragon')); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.hand.some(c => c.name === 'Breaching Dragonstorm') && !bf('Breaching Dragonstorm')"), "a Dragon entering returns Breaching Dragonstorm to your hand")
    pg.evaluate("fresh(['Breaching Dragonstorm']); aiEnterBattlefield('player', mk('Grey Bear')); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("!!bf('Breaching Dragonstorm')"), "a non-Dragon does not bounce it")

    # Archfiend of Despair: the AI's end step drains the life you lost this turn, and you can't gain life
    pg.evaluate("fresh([], ['Archfiend of Despair']); aiGame.player.life -= 5; aiGame.player.life -= 2; aiGame.player.life += 4")
    ok(pg.evaluate("aiGame.player.life") == 33, "you can't gain life while the AI has Archfiend of Despair")
    pg.evaluate("aiFireTriggers('end', 'ai', { active: 'player' })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.life") == 26, f"at the end step you lose 7 more (the 7 you lost this turn): {pg.evaluate('aiGame.player.life')}")
    pg.evaluate("fresh([], []); aiGame.player.life = 30; aiGame.turn += 1; aiGame.ai.battlefield = [mk('Archfiend of Despair')]")
    pg.evaluate("aiFireTriggers('end', 'ai', { active: 'player' })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.life") == 30, "a new turn starts the count again")
    pg.evaluate("fresh(['Archfiend of Despair']); aiGame.ai.life -= 3; aiGame.player.life += 2; aiFireTriggers('end', 'player', { active: 'player' }); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("[aiGame.ai.life, aiGame.player.life]") == [34, 42], "your Archfiend drains the AI; your own life gain still works")

    # Consumed by Greed: gift promised (AI draws, you get a creature back) or not
    pg.evaluate("fresh(lands('Swamp', 3), ['Grey Bear', 'Big Ogre']); aiGame.player.graveyard = [mk('Plain Zombie')]; aiGame.player.hand = [mk('Consumed by Greed')]; aiPlayerPlayCard(aiGame.player.hand[0].uid)"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.mode") == 'optional', "Consumed by Greed asks whether to promise the gift")
    pg.evaluate("arAnswerOptional(true)"); pg.wait_for_timeout(300)
    pg.evaluate("if (aiGame.mode === 'target') arPickTarget({ type: 'player', side: 'ai' })"); pg.wait_for_timeout(200)
    pg.evaluate("if (aiGame.mode === 'target') arPickTarget({ type: 'gy', side: 'player', card: aiGame.player.graveyard[0] })"); pg.wait_for_timeout(400)
    r = pg.evaluate("({ aiHand: aiGame.ai.hand.length, ogre: !!abf('Big Ogre'), bear: !!abf('Grey Bear'), hand: aiGame.player.hand.map(c => c.name) })")
    ok(r == {'aiHand': 1, 'ogre': False, 'bear': True, 'hand': ['Plain Zombie']}, f"gift: the AI draws, sacrifices its biggest creature, the Zombie returns: {r}")
    pg.evaluate("fresh(lands('Swamp', 3), ['Grey Bear', 'Big Ogre']); aiGame.player.graveyard = [mk('Plain Zombie')]; aiGame.player.hand = [mk('Consumed by Greed')]; aiPlayerPlayCard(aiGame.player.hand[0].uid)"); pg.wait_for_timeout(300)
    pg.evaluate("arAnswerOptional(false)"); pg.wait_for_timeout(300)
    pg.evaluate("if (aiGame.mode === 'target') arPickTarget({ type: 'player', side: 'ai' })"); pg.wait_for_timeout(400)
    r = pg.evaluate("({ aiHand: aiGame.ai.hand.length, ogre: !!abf('Big Ogre'), hand: aiGame.player.hand.map(c => c.name), gy: aiGame.player.graveyard.map(c => c.name).sort() })")
    ok(r == {'aiHand': 0, 'ogre': False, 'hand': [], 'gy': ['Consumed by Greed', 'Plain Zombie']}, f"no gift: no draw for the AI, no creature back: {r}")

    # Tyrant's Familiar: +2/+2 and the 7 damage attack trigger only while you control your commander
    pg.evaluate("fresh([\"Tyrant's Familiar\"], ['Big Ogre']); aiFireTriggers('attacks', 'player', { card: bf(\"Tyrant's Familiar\") })")
    r = pg.evaluate("({ pt: aiPT(bf(\"Tyrant's Familiar\")), rem: aiGame.reminders.length })")
    ok(r == {'pt': {'power': 5, 'toughness': 5}, 'rem': 0}, f"without your commander: a plain 5/5 with no attack trigger: {r}")
    pg.evaluate("fresh([\"Tyrant's Familiar\", 'Grey Bear'], ['Big Ogre']); bf('Grey Bear').isCommander = true; aiFireTriggers('attacks', 'player', { card: bf(\"Tyrant's Familiar\") }); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    legal = pg.evaluate("aiGame.targeting ? aiAllTargets(aiGame.targeting.action.target.test).map(t => t.card.name) : []")
    ok(pg.evaluate("aiPT(bf(\"Tyrant's Familiar\")).power") == 7 and legal == ['Big Ogre'], f"with your commander: 7/7, and only the AI's creatures can be hit: {legal}")
    pg.evaluate("if (aiGame.mode === 'target') arPickTarget({ type: 'perm', side: 'ai', card: abf('Big Ogre') })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("!abf('Big Ogre')"), "7 damage kills the Ogre")

    cov = pg.evaluate("['Headless Rider', 'Hit the Mother Lode', 'Breaching Dragonstorm', 'Archfiend of Despair', 'Consumed by Greed', \"Tyrant's Familiar\"].map(n => n + ':' + aiCoverCard({ name: n, uid: 'c' }).status)")
    ok(all(c.endswith(':auto') for c in cov), f"support check shows these as automatic: {cov}")
    b.close()
print("errors", errs)
if errs: print("FAIL page errors: " + "; ".join(errs[:3]))
if bad: print("FAIL " + "; ".join(bad))
