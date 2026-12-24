"""Second batch of reported cards: "you may pay / discard / sacrifice, if you do" choices, attack triggers for other
creatures, the monarch, counted power and toughness, multi-card graveyard picks, and similar rules (run of 2026-12-24)."""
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
  C('Eternal Taskmaster', 'Creature — Zombie', '{1}{B}', '2', '3', 'This creature enters tapped.\nWhenever this creature attacks, you may pay {2}{B}. If you do, return target creature card from your graveyard to your hand.');
  C("Hazoret's Monument", 'Legendary Artifact', '{3}', null, null, 'Red creature spells you cast cost {1} less to cast.\nWhenever you cast a creature spell, you may discard a card. If you do, draw a card.', []);
  C('Bitter Reunion', 'Enchantment', '{1}{R}', null, null, 'When this enchantment enters, you may discard a card. If you do, draw two cards.\n{1}, Sacrifice this enchantment: Creatures you control gain haste until end of turn.', ['R']);
  C('Undead Butler', 'Creature — Zombie', '{1}{B}', '1', '2', 'When this creature enters, mill three cards. (Put the top three cards of your library into your graveyard.)\nWhen this creature dies, you may exile it. When you do, return target creature card from your graveyard to your hand.');
  C('Shadow, Mysterious Assassin', 'Legendary Creature — Human Assassin', '{2}{B}', '3', '3', 'Deathtouch\nThrow — Whenever Shadow deals combat damage to a player, you may sacrifice another nonland permanent. If you do, draw two cards and each opponent loses life equal to the mana value of the sacrificed permanent.', ['B'], ['Deathtouch']);
  C('Soulless One', 'Creature — Zombie Avatar', '{3}{B}', '*', '*', "Soulless One's power and toughness are each equal to the number of Zombies on the battlefield plus the number of Zombie cards in all graveyards.");
  C('Wight of Precinct Six', 'Creature — Zombie', '{1}{B}', '1', '1', "This creature gets +1/+1 for each creature card in your opponents' graveyards.");
  C('Multiply by Zero', 'Instant', '{1}{B}', null, null, 'Target creature has base power and toughness 0/0 until end of turn.');
  C('Pull from the Grave', 'Sorcery', '{2}{B}', null, null, 'Return up to two target creature cards from your graveyard to your hand. You gain 2 life.');
  C('Dreadhorde Invasion', 'Enchantment', '{1}{B}', null, null, "At the beginning of your upkeep, you lose 1 life and amass Zombies 1.\nWhenever a Zombie token you control with power 6 or greater attacks, it gains lifelink until end of turn.");
  C('Utvara Hellkite', 'Creature — Dragon', '{6}{R}{R}', '6', '6', 'Flying\nWhenever a Dragon you control attacks, create a 6/6 red Dragon creature token with flying.', ['R'], ['Flying']);
  C('Syphon Flesh', 'Sorcery', '{4}{B}', null, null, 'Each other player sacrifices a creature of their choice. You create a 2/2 black Zombie creature token for each creature sacrificed this way.');
  C("Marchesa's Decree", 'Enchantment', '{3}{B}', null, null, 'When this enchantment enters, you become the monarch.\nWhenever a creature attacks you or a planeswalker you control, that creature\'s controller loses 1 life.');
  C('Skyline Despot', 'Creature — Dragon', '{5}{R}{R}', '5', '5', "Flying\nWhen this creature enters, you become the monarch.\nAt the beginning of your upkeep, if you're the monarch, create a 5/5 red Dragon creature token with flying.", ['R'], ['Flying']);
  C('Dragonstorm Globe', 'Artifact', '{3}', null, null, 'Each Dragon you control enters with an additional +1/+1 counter on it.\n{T}: Add one mana of any color.', []);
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
      window.fresh = (mine, theirs) => { const P = aiGame.player, A = aiGame.ai;
        P.battlefield = (mine || []).map(mk); A.battlefield = (theirs || []).map(mk); P.graveyard = []; A.graveyard = []; P.exile = []; A.exile = []; aiGame.stack = [];
        P.hand = [mk('Plain Zombie'), mk('Grey Bear')]; A.hand = [mk('Swamp'), mk('Swamp'), mk('Swamp')]; P.life = 40; A.life = 40; P.pool = aiEmptyPool(); A.pool = aiEmptyPool();
        P.library = Array.from({ length: 20 }, () => mk('Swamp')); A.library = Array.from({ length: 20 }, () => mk('Swamp'));
        aiGame.monarch = null; aiGame.reminders = []; aiGame.mode = null; aiGame.step = 'main1'; aiGame.activePlayer = 'player'; aiGame.choosing = null; aiGame.targeting = null; aiGame.optionalAsk = null; aiRender(); };
      window.bf = n => aiGame.player.battlefield.find(c => c.name === n);
      window.abf = n => aiGame.ai.battlefield.find(c => c.name === n); }""")

    # Eternal Taskmaster: pay {2}{B} to return a creature card; the choice is yours
    pg.evaluate("fresh(['Eternal Taskmaster', 'Swamp', 'Swamp', 'Swamp']); aiGame.player.graveyard = [mk('Big Ogre')]; aiFireTriggers('attacks', 'player', { card: bf('Eternal Taskmaster') }); aiApplyAllReminders()"); pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.mode") == 'optional' and pg.query_selector("#arOptional") is not None, "Eternal Taskmaster asks whether to pay {2}{B}")
    pg.screenshot(path="out/optional_ask.png")
    pg.evaluate("arAnswerOptional(true)"); pg.wait_for_timeout(200)
    pg.evaluate("if (aiGame.mode === 'target') arPickTarget({ type: 'gy', side: 'player', card: aiGame.player.graveyard[0] })"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ hand: aiGame.player.hand.map(c => c.name), tapped: aiGame.player.battlefield.filter(c => c.name === 'Swamp' && c.tapped).length })")
    ok('Big Ogre' in r['hand'] and r['tapped'] == 3, f"paying returns the Ogre and taps three Swamps: {r}")
    pg.evaluate("fresh(['Eternal Taskmaster', 'Swamp']); aiGame.player.graveyard = [mk('Big Ogre')]; aiFireTriggers('attacks', 'player', { card: bf('Eternal Taskmaster') }); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.mode") != 'optional' and pg.evaluate("aiGame.player.graveyard.length") == 1, "without enough mana nothing is asked and nothing returns")
    pg.evaluate("fresh(['Swamp', 'Swamp', 'Swamp'], ['Eternal Taskmaster', 'Swamp', 'Swamp', 'Swamp']); aiGame.ai.graveyard = [mk('Big Ogre')]; aiFireTriggers('attacks', 'ai', { card: abf('Eternal Taskmaster') })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.ai.hand.some(c => c.name === 'Big Ogre')"), "the AI pays for its own Eternal Taskmaster")

    # Hazoret's Monument and Bitter Reunion: you pick the discard, or say no
    pg.evaluate("fresh([\"Hazoret's Monument\"]); aiFireTriggers('cast', 'player', { card: mk('Big Ogre') }); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    pg.evaluate("arAnswerOptional(true)"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.mode === 'choose' && aiGame.choosing.zone === 'hand'"), "Hazoret's Monument lets you pick the card to discard")
    pg.evaluate("arToggleChoose(aiGame.player.hand.find(c => c.name === 'Grey Bear').uid); arConfirmChoose()"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ hand: aiGame.player.hand.length, gy: aiGame.player.graveyard.map(c => c.name) })")
    ok(r == {'hand': 2, 'gy': ['Grey Bear']}, f"discard the Bear, draw a card: {r}")
    pg.evaluate("fresh([]); aiEnterBattlefield('player', mk('Bitter Reunion')); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    pg.evaluate("arAnswerOptional(false)"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.hand.length") == 2 and pg.evaluate("aiGame.mode") is None, "saying no to Bitter Reunion changes nothing")

    # Undead Butler: exile it from the graveyard to return another creature card
    pg.evaluate("fresh(['Undead Butler']); aiGame.player.graveyard = [mk('Big Ogre')]; aiToGraveyard('player', bf('Undead Butler')); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    pg.evaluate("arAnswerOptional(true)"); pg.wait_for_timeout(200)
    legal = pg.evaluate("aiGame.targeting ? aiAllTargets(aiGame.targeting.action.target.test).map(t => t.card.name) : []")
    ok(legal == ['Big Ogre'], f"Undead Butler is exiled first, so only the Ogre can come back: {legal}")
    pg.evaluate("if (aiGame.mode === 'target') arPickTarget({ type: 'gy', side: 'player', card: aiGame.player.graveyard.find(c => c.name === 'Big Ogre') })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.exile.some(c => c.name === 'Undead Butler') && aiGame.player.hand.some(c => c.name === 'Big Ogre')"), "Butler in exile, Ogre in hand")

    # Shadow: ability word ignored; sacrifice a 4-mana artifact: draw two, opponent loses 4
    pg.evaluate("fresh(['Shadow, Mysterious Assassin', 'Gold Idol', 'Swamp']); cacheCard({...cachedCard('Gold Idol'), mana_cost: '{4}'}); aiFireTriggers('combat-damage', 'player', { card: bf('Shadow, Mysterious Assassin') }); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    pg.evaluate("arAnswerOptional(true)"); pg.wait_for_timeout(200)
    pg.evaluate("if (aiGame.mode === 'choose') { arToggleChoose(bf('Gold Idol').uid); arConfirmChoose(); }"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ hand: aiGame.player.hand.length, ai: aiGame.ai.life, idol: !!bf('Gold Idol') })")
    ok(r == {'hand': 4, 'ai': 36, 'idol': False}, f"Shadow: sacrifice the Idol, draw two, AI loses 4: {r}")

    # Counted power and toughness
    pg.evaluate("fresh(['Soulless One', 'Plain Zombie'], ['Plain Zombie']); aiGame.ai.graveyard = [mk('Plain Zombie'), mk('Grey Bear')]")
    ok(pg.evaluate("[aiPT(bf('Soulless One')).power, aiPT(bf('Soulless One')).toughness]") == [4, 4], "Soulless One counts 3 Zombies in play (itself too) plus 1 in a graveyard")
    pg.evaluate("fresh(['Wight of Precinct Six']); aiGame.ai.graveyard = [mk('Plain Zombie'), mk('Grey Bear'), mk('Swamp')]; aiGame.player.graveyard = [mk('Big Ogre')]")
    ok(pg.evaluate("aiPT(bf('Wight of Precinct Six')).power") == 3, "Wight counts only creature cards in the AI's graveyard")
    pg.evaluate("fresh([], ['Big Ogre']); aiRunActions(aiParseEffect('ai', mk('Multiply by Zero'), aiOracle(mk('Multiply by Zero')), {}))"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.ai.battlefield.length") == 1, "the AI doesn't aim Multiply by Zero at its own Ogre")
    pg.evaluate("fresh(['Grey Bear'], ['Big Ogre']); window._acts = aiParseEffect('player', mk('Multiply by Zero'), aiOracle(mk('Multiply by Zero')), {}); aiRunActions(_acts)"); pg.wait_for_timeout(200)
    pg.evaluate("arPickTarget({ type: 'perm', side: 'ai', card: abf('Big Ogre') })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.ai.battlefield.length") == 0, "Multiply by Zero makes the Ogre 0/0 and it dies")

    # Pull from the Grave: two different cards
    pg.evaluate("fresh([]); aiGame.player.graveyard = [mk('Big Ogre'), mk('Grey Bear'), mk('Swamp')]; aiRunActions(aiParseEffect('player', mk('Pull from the Grave'), aiOracle(mk('Pull from the Grave')), {}))"); pg.wait_for_timeout(200)
    pg.evaluate("arPickTarget({ type: 'gy', side: 'player', card: aiGame.player.graveyard.find(c => c.name === 'Big Ogre') })"); pg.wait_for_timeout(200)
    legal = pg.evaluate("aiGame.targeting ? aiAllTargets(aiGame.targeting.action.target.test).map(t => t.card.name) : []")
    ok(legal == ['Grey Bear'], f"second pick offers only the other creature card: {legal}")
    pg.evaluate("arPickTarget({ type: 'gy', side: 'player', card: aiGame.player.graveyard.find(c => c.name === 'Grey Bear') })"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ hand: aiGame.player.hand.filter(c => ['Big Ogre', 'Grey Bear'].includes(c.name)).length, life: aiGame.player.life })")
    ok(r == {'hand': 3, 'life': 42}, f"both return and you gain 2: {r}")

    # Attack triggers for other creatures
    pg.evaluate("fresh(['Utvara Hellkite', 'Skyline Despot', 'Big Ogre']); ['Skyline Despot', 'Big Ogre'].forEach(n => { aiFireTriggers('other-attacks', 'player', { card: bf(n), who: 'player' }); }); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.battlefield.filter(c => c.tokenData && c.name === 'Dragon').length") == 1, "Utvara Hellkite: a Dragon token for the attacking Dragon, none for the Ogre")
    pg.evaluate("""fresh(['Dreadhorde Invasion']); const big = aiMakeToken('player', AI_TOKEN_PRESETS.army, 1)[0]; big.counters = 6; const small = aiMakeToken('player', AI_TOKEN_PRESETS.zombie, 1)[0];
      window._big = big; window._small = small; aiFireTriggers('other-attacks', 'player', { card: big, who: 'player' }); aiFireTriggers('other-attacks', 'player', { card: small, who: 'player' }); aiApplyAllReminders()"""); pg.wait_for_timeout(200)
    ok(pg.evaluate("[aiHasKw(_big, 'lifelink'), aiHasKw(_small, 'lifelink')]") == [True, False], "Dreadhorde Invasion: only the 6-power Zombie token gains lifelink")

    # Monarch: Marchesa's Decree, Skyline Despot
    pg.evaluate("fresh([]); aiEnterBattlefield('player', mk(\"Marchesa's Decree\")); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.monarch") == 'player', "Marchesa's Decree makes you the monarch")
    pg.evaluate("aiFireTriggers('attacked', 'player', { card: mk('Big Ogre'), who: 'ai' }); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.ai.life") == 39, "a creature attacking you costs the AI 1 life")
    h = pg.evaluate("aiGame.player.hand.length"); pg.evaluate("aiFireTriggers('end', 'player', { active: 'player' })")
    ok(pg.evaluate("aiGame.player.hand.length") == h + 1, "the monarch draws at the end of their turn")
    pg.evaluate("aiGame.player.battlefield = []; const o = mk('Big Ogre'); aiGame.ai.battlefield = [o]; aiResolveCombat('ai', [o], new Map())")
    ok(pg.evaluate("aiGame.monarch") == 'ai', "combat damage to the monarch passes the crown to the attacker")
    pg.evaluate("fresh([], []); aiEnterBattlefield('ai', mk('Skyline Despot')); aiGame.reminders = []; aiFireTriggers('upkeep', 'ai', { active: 'ai' })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.ai.battlefield.filter(c => c.tokenData).length") == 1, "Skyline Despot: the AI is the monarch, so its upkeep makes a 5/5 Dragon")
    pg.evaluate("aiGame.monarch = 'player'; aiFireTriggers('upkeep', 'ai', { active: 'ai' })")
    ok(pg.evaluate("aiGame.ai.battlefield.filter(c => c.tokenData).length") == 1, "no Dragon when the AI isn't the monarch")

    # Syphon Flesh counts what was really sacrificed; Dragonstorm Globe
    pg.evaluate("fresh([], ['Grey Bear']); aiRunActions(aiParseEffect('player', mk('Syphon Flesh'), aiOracle(mk('Syphon Flesh')), {}))"); pg.wait_for_timeout(200)
    ok(pg.evaluate("[aiGame.player.battlefield.filter(c => c.tokenData).length, aiGame.ai.battlefield.length]") == [1, 0], "Syphon Flesh: one sacrificed, one Zombie")
    pg.evaluate("fresh([], []); aiRunActions(aiParseEffect('player', mk('Syphon Flesh'), aiOracle(mk('Syphon Flesh')), {}))"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.battlefield.filter(c => c.tokenData).length") == 0, "Syphon Flesh: nothing sacrificed, no Zombie")
    pg.evaluate("fresh(['Dragonstorm Globe']); aiEnterBattlefield('player', mk('Utvara Hellkite')); aiEnterBattlefield('player', mk('Big Ogre'))")
    ok(pg.evaluate("[bf('Utvara Hellkite').counters, bf('Big Ogre').counters]") == [1, 0], "Dragonstorm Globe: Dragons enter with an extra counter")

    cov = pg.evaluate("['Eternal Taskmaster', \"Hazoret's Monument\", 'Bitter Reunion', 'Undead Butler', 'Shadow, Mysterious Assassin', 'Soulless One', 'Wight of Precinct Six', 'Multiply by Zero', 'Pull from the Grave', 'Dreadhorde Invasion', 'Utvara Hellkite', 'Syphon Flesh', \"Marchesa's Decree\", 'Skyline Despot', 'Dragonstorm Globe'].map(n => n + ':' + aiCoverCard({ name: n, uid: 'c' }).status)")
    ok(all(c.endswith(':auto') for c in cov), f"support check shows these as automatic: {cov}")
    b.close()
if bad: print("FAIL " + "; ".join(bad))
print("errors", errs)
