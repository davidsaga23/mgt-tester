"""Activated abilities ("cost: effect") and tribal enter / cast triggers, using the Oracle text of cards
players reported from their collection scans (nightly run 2026-12-24)."""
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
  C('Mind Stone', 'Artifact', '{2}', null, null, '{T}: Add {C}.\n{1}, {T}, Sacrifice this artifact: Draw a card.', []);
  C('Infernal Idol', 'Artifact', '{3}', null, null, '{T}: Add {B}.\n{1}{B}{B}, {T}, Sacrifice this artifact: You draw two cards and lose 2 life.', []);
  C('Castle Locthwain', 'Land', '', null, null, 'This land enters tapped unless you control a Swamp.\n{T}: Add {B}.\n{1}{B}{B}, {T}: Draw a card, then you lose life equal to the number of cards in your hand.', []);
  C('Ghoulcaller Gisa', 'Legendary Creature — Human Wizard', '{3}{B}{B}', '3', '4', "{B}, {T}, Sacrifice another creature: Create X 2/2 black Zombie creature tokens, where X is the sacrificed creature's power.");
  C('Carrion Feeder', 'Creature — Zombie', '{B}', '1', '1', "This creature can't block.\nSacrifice a creature: Put a +1/+1 counter on this creature.");
  C('Cemetery Reaper', 'Creature — Zombie', '{1}{B}{B}', '2', '2', 'Other Zombie creatures you control get +1/+1.\n{2}{B}, {T}: Exile target creature card from a graveyard. Create a 2/2 black Zombie creature token.');
  C('Cryptbreaker', 'Creature — Zombie', '{B}', '1', '1', '{1}{B}, {T}, Discard a card: Create a 2/2 black Zombie creature token.\nTap three untapped Zombies you control: You draw a card and lose 1 life.');
  C('Big Ogre', 'Creature — Ogre', '{4}{R}', '5', '5', '', ['R']);
  C('Grey Bear', 'Creature — Bear', '{1}{G}', '2', '2', '', ['G']);
  C("Bonders' Enclave", 'Land', '', null, null, '{T}: Add {C}.\n{3}, {T}: Draw a card. Activate only if you control a creature with power 4 or greater.', []);
  C('War Room', 'Land', '', null, null, "{T}: Add {C}.\n{3}, {T}, Pay life equal to the number of colors in your commanders' color identity: Draw a card.", []);
  C('Lathliss, Dragon Queen', 'Legendary Creature — Dragon', '{4}{R}{R}', '6', '6', 'Flying\nWhenever another nontoken Dragon you control enters, create a 5/5 red Dragon creature token with flying.\n{1}{R}: Dragons you control get +1/+0 until end of turn.', ['R'], ['Flying']);
  C('Scourge of Valkas', 'Creature — Dragon', '{2}{R}{R}{R}', '4', '4', 'Flying\nWhenever this creature or another Dragon you control enters, it deals X damage to any target, where X is the number of Dragons you control.\n{R}: This creature gets +1/+0 until end of turn.', ['R'], ['Flying']);
  C("Dragon's Hoard", 'Artifact', '{3}', null, null, 'Whenever a Dragon you control enters, put a gold counter on this artifact.\n{T}, Remove a gold counter from this artifact: Draw a card.\n{T}: Add one mana of any color.', []);
  C('Sorcery Totem', 'Artifact', '{2}', null, null, '{1}: You gain 1 life. Activate only as a sorcery.', []);
  C('Champion of the Perished', 'Creature — Zombie', '{B}', '1', '1', 'Whenever another Zombie you control enters, put a +1/+1 counter on this creature.');
  C('Noxious Ghoul', 'Creature — Zombie', '{3}{B}{B}', '3', '3', 'Whenever this creature or another Zombie enters, all non-Zombie creatures get -1/-1 until end of turn.');
  C('Ayara, First of Locthwain', 'Legendary Creature — Elf Noble', '{B}{B}{B}', '2', '3', 'Whenever Ayara or another black creature you control enters, each opponent loses 1 life and you gain 1 life.\n{T}, Sacrifice another black creature: Draw a card.');
  C('Plain Zombie', 'Creature — Zombie', '{1}{B}', '2', '2', '');
  C('Warstorm Surge', 'Enchantment', '{5}{R}', null, null, 'Whenever a creature you control enters, it deals damage equal to its power to any target.', ['R']);
  C('Dragon Tempest', 'Enchantment', '{1}{R}', null, null, 'Whenever a creature you control with flying enters, it gains haste until end of turn.\nWhenever a Dragon you control enters, it deals X damage to any target, where X is the number of Dragons you control.', ['R']);
  C('Firespitter Whelp', 'Creature — Dragon', '{2}{R}', '2', '2', 'Flying\nWhenever you cast a noncreature or Dragon spell, this creature deals 1 damage to each opponent.', ['R'], ['Flying']);
  C('Taurean Mauler', 'Creature — Shapeshifter', '{2}{R}{R}', '2', '2', 'Changeling\nWhenever an opponent casts a spell, you may put a +1/+1 counter on this creature.', ['R'], ['Changeling']);
  C("Bontu's Monument", 'Legendary Artifact', '{3}', null, null, 'Black creature spells you cast cost {1} less to cast.\nWhenever you cast a creature spell, each opponent loses 1 life and you gain 1 life.', []);
  C('Open the Graves', 'Enchantment', '{3}{B}{B}', null, null, 'Whenever a nontoken creature you control dies, create a 2/2 black Zombie creature token.');
  C('Midnight Reaper', 'Creature — Zombie Knight', '{2}{B}', '3', '2', 'Whenever a nontoken creature you control dies, this creature deals 1 damage to you and you draw a card.');
  C('Diregraf Colossus', 'Creature — Zombie Giant', '{2}{B}', '2', '2', 'This creature enters with a +1/+1 counter on it for each Zombie card in your graveyard.\nWhenever you cast a Zombie spell, create a tapped 2/2 black Zombie creature token.');
  C('Lord of the Undead', 'Creature — Zombie', '{1}{B}{B}', '2', '2', 'Other Zombie creatures get +1/+1.\n{1}{B}, {T}: Return target Zombie card from your graveyard to your hand.');
  C('Bad Moon', 'Enchantment', '{1}{B}', null, null, 'Black creatures get +1/+1.');
  C('Mutilate', 'Sorcery', '{2}{B}{B}', null, null, 'All creatures get -1/-1 until end of turn for each Swamp you control.');
  C('Gray Merchant of Asphodel', 'Creature — Zombie', '{3}{B}{B}', '2', '4', 'When this creature enters, each opponent loses X life, where X is your devotion to black. You gain life equal to the life lost this way.');
  C('Necrotic Hex', 'Sorcery', '{3}{B}{B}{B}', null, null, 'Each player sacrifices six creatures of their choice. You create six tapped 2/2 black Zombie creature tokens.');
  C('Geier Reach Sanitarium', 'Legendary Land', '', null, null, '{T}: Add {C}.\n{2}, {T}: Each player draws a card, then discards a card.', []);
  C('Haven of the Spirit Dragon', 'Land', '', null, null, '{T}: Add {C}.\n{T}: Add one mana of any color. Spend this mana only to cast a Dragon creature spell.\n{2}, {T}, Sacrifice this land: Return target Dragon creature card or Ugin planeswalker card from your graveyard to your hand.', []);
  C('Terror of Mount Velus', 'Creature — Dragon', '{5}{R}{R}', '5', '5', 'Flying\nDouble strike\nWhen this creature enters, creatures you control gain double strike until end of turn.', ['R'], ['Flying', 'Double strike']);
  C('Breath Weapon', 'Instant', '{2}{R}', null, null, 'Breath Weapon deals 2 damage to each non-Dragon creature.', ['R']);
  C('Memorial to Folly', 'Land', '', null, null, 'This land enters tapped.\n{T}: Add {B}.\n{2}{B}, {T}, Sacrifice this land: Return target creature card from your graveyard to your hand.', []);
  C("Commander's Sphere", 'Artifact', '{3}', null, null, "{T}: Add one mana of any color in your commander's color identity.\nSacrifice this artifact: Draw a card.", []);
  C('Counter Test', 'Instant', '{U}', null, null, 'Counter target spell.', ['U']);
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
        P.battlefield = (mine || []).map(mk); A.battlefield = (theirs || []).map(mk); P.graveyard = []; A.graveyard = []; P.exile = []; aiGame.stack = [];
        P.hand = [mk('Plain Zombie'), mk('Grey Bear')]; P.life = 40; A.life = 40; P.pool = aiEmptyPool(); A.pool = aiEmptyPool();
        P.library = Array.from({ length: 20 }, () => mk('Swamp')); A.library = Array.from({ length: 20 }, () => mk('Swamp'));
        aiGame.reminders = []; aiGame.mode = null; aiGame.step = 'main1'; aiGame.activePlayer = 'player'; aiGame.choosing = null; aiGame.targeting = null; P.identity = ['B', 'R']; aiRender(); };
      window.bf = n => aiGame.player.battlefield.find(c => c.name === n);
      window.abOf = (n, i) => aiActivatedAbilities(bf(n))[i || 0];
      window.act = (n, i) => aiActivate('player', bf(n), abOf(n, i)); }""")

    # 1. Mind Stone through the menu: {1}, {T}, sacrifice: draw; it must not pay its own {1}
    pg.evaluate("fresh(['Mind Stone', 'Swamp'])")
    h0 = pg.evaluate("aiGame.player.hand.length")
    pg.evaluate("aiPlayerTap(bf('Mind Stone').uid)"); pg.wait_for_timeout(200)
    ok(pg.query_selector("#aiManaChooser .ai-ab-opt") is not None, "clicking Mind Stone offers its ability next to its mana")
    pg.screenshot(path="out/ability_menu.png")
    pg.click("#aiManaChooser .ai-ab-opt"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ hand: aiGame.player.hand.length, gy: aiGame.player.graveyard.map(c => c.name), swampTapped: bf('Swamp').tapped, stack: aiGame.stack.length })")
    ok(r['hand'] == h0 + 1 and r['gy'] == ['Mind Stone'] and r['swampTapped'] and r['stack'] == 0, f"Mind Stone draws, is sacrificed and the Swamp pays {{1}}: {r}")

    # 2. Castle Locthwain: can't tap itself for its own mana; loses life equal to hand size after drawing
    pg.evaluate("fresh(['Castle Locthwain', 'Swamp', 'Swamp'])")
    ok(not pg.evaluate("aiCanActivate('player', bf('Castle Locthwain'), abOf('Castle Locthwain')).ok"), "Castle Locthwain can't pay {1}{B}{B} with only two Swamps besides itself")
    pg.evaluate("fresh(['Castle Locthwain', 'Swamp', 'Swamp', 'Swamp'])"); pg.evaluate("act('Castle Locthwain')"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ hand: aiGame.player.hand.length, life: aiGame.player.life, castle: bf('Castle Locthwain').tapped })")
    ok(r['hand'] == 3 and r['life'] == 37 and r['castle'], f"Castle Locthwain: draw to 3 cards, lose 3 life: {r}")

    # 3. Ghoulcaller Gisa: choose which creature to sacrifice, X = its power
    pg.evaluate("fresh(['Ghoulcaller Gisa', 'Swamp', 'Big Ogre', 'Grey Bear'])")
    pg.evaluate("bf('Ghoulcaller Gisa').summonSick = true")
    ok(not pg.evaluate("aiCanActivate('player', bf('Ghoulcaller Gisa'), abOf('Ghoulcaller Gisa')).ok"), "Gisa can't use a {T} ability while summoning sick")
    pg.evaluate("bf('Ghoulcaller Gisa').summonSick = false; act('Ghoulcaller Gisa')"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.mode") == 'choose', "Gisa asks which creature to sacrifice")
    pg.evaluate("arToggleChoose(bf('Big Ogre').uid); arConfirmChoose()"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ zombies: aiGame.player.battlefield.filter(c => c.tokenData && c.name === 'Zombie').length, gy: aiGame.player.graveyard.map(c => c.name), bear: !!bf('Grey Bear') })")
    ok(r['zombies'] == 5 and r['gy'] == ['Big Ogre'] and r['bear'], f"Gisa sacrificing a 5-power Ogre makes five Zombies: {r}")

    # 4. Carrion Feeder: no {T} in the cost, works while tapped; sacrificing itself is allowed
    pg.evaluate("fresh(['Carrion Feeder', 'Grey Bear']); bf('Carrion Feeder').tapped = true; act('Carrion Feeder')"); pg.wait_for_timeout(200)
    pg.evaluate("if (aiGame.mode === 'choose') { arToggleChoose(bf('Grey Bear').uid); arConfirmChoose(); }"); pg.wait_for_timeout(200)
    ok(pg.evaluate("bf('Carrion Feeder').counters") == 1, "Carrion Feeder gets a +1/+1 counter while tapped")

    # 5. Cemetery Reaper: exile a creature card from the AI's graveyard, then a Zombie token
    pg.evaluate("fresh(['Cemetery Reaper', 'Swamp', 'Swamp', 'Swamp']); aiGame.ai.graveyard = [mk('Big Ogre')]; act('Cemetery Reaper')"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.mode") == 'target', "Cemetery Reaper asks for a graveyard target first")
    pg.evaluate("arPickTarget({ type: 'gy', side: 'ai', card: aiGame.ai.graveyard[0] })"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ aiGy: aiGame.ai.graveyard.length, aiExile: aiGame.ai.exile.map(c => c.name), tokens: aiGame.player.battlefield.filter(c => c.tokenData).length, tapped: bf('Cemetery Reaper').tapped })")
    ok(r['aiGy'] == 0 and r['aiExile'] == ['Big Ogre'] and r['tokens'] == 1 and r['tapped'], f"Cemetery Reaper exiles and makes a Zombie: {r}")

    # 6. Cryptbreaker: discard a card you pick from your hand; tap three Zombies you pick
    pg.evaluate("fresh(['Cryptbreaker', 'Swamp', 'Swamp']); act('Cryptbreaker')"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.mode === 'choose' && aiGame.choosing.zone === 'hand'"), "Cryptbreaker asks which card to discard")
    pg.evaluate("arToggleChoose(aiGame.player.hand.find(c => c.name === 'Grey Bear').uid); arConfirmChoose()"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ gy: aiGame.player.graveyard.map(c => c.name), tokens: aiGame.player.battlefield.filter(c => c.tokenData).length })")
    ok(r['gy'] == ['Grey Bear'] and r['tokens'] == 1, f"Cryptbreaker discards the Bear and makes a Zombie: {r}")
    pg.evaluate("fresh(['Cryptbreaker', 'Plain Zombie', 'Plain Zombie', 'Plain Zombie']); act('Cryptbreaker', 1)"); pg.wait_for_timeout(200)
    pg.evaluate("const z = aiGame.player.battlefield.filter(c => c.name === 'Plain Zombie'); arToggleChoose(z[0].uid); arToggleChoose(z[1].uid); arToggleChoose(z[2].uid); arConfirmChoose()"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ tapped: aiGame.player.battlefield.filter(c => c.tapped).map(c => c.name), hand: aiGame.player.hand.length, life: aiGame.player.life })")
    ok(sorted(r['tapped']) == ['Plain Zombie'] * 3 and r['hand'] == 3 and r['life'] == 39, f"tap three Zombies: draw a card, lose 1 life: {r}")

    # 7. Restrictions: Bonders' Enclave needs a 4-power creature; sorcery speed; War Room pays life
    pg.evaluate("fresh([\"Bonders' Enclave\", 'Swamp', 'Swamp', 'Swamp'])")
    ok(not pg.evaluate("aiCanActivate('player', bf(\"Bonders' Enclave\"), abOf(\"Bonders' Enclave\")).ok"), "Bonders' Enclave needs a creature with power 4 or greater")
    pg.evaluate("aiGame.player.battlefield.push(mk('Big Ogre'))")
    ok(pg.evaluate("aiCanActivate('player', bf(\"Bonders' Enclave\"), abOf(\"Bonders' Enclave\")).ok"), "Bonders' Enclave works with a 5-power Ogre")
    pg.evaluate("fresh(['Sorcery Totem', 'Swamp']); aiGame.stack = [{ side: 'ai', card: mk('Grey Bear'), acts: [], id: 'x' }]")
    ok(not pg.evaluate("aiCanActivate('player', bf('Sorcery Totem'), abOf('Sorcery Totem')).ok"), "a sorcery-speed ability can't be used with something on the stack")
    pg.evaluate("fresh(['War Room', 'Swamp', 'Swamp', 'Swamp']); act('War Room')"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.life") == 38 and pg.evaluate("aiGame.player.hand.length") == 3, "War Room pays 2 life for a two-colour commander and draws")

    # 8. Pumps: Lathliss pumps Dragons only; Scourge pumps itself
    pg.evaluate("fresh(['Lathliss, Dragon Queen', 'Scourge of Valkas', 'Big Ogre', 'Mountain', 'Mountain', 'Mountain']); act('Lathliss, Dragon Queen')"); pg.wait_for_timeout(200)
    r = pg.evaluate("[aiPT(bf('Lathliss, Dragon Queen')).power, aiPT(bf('Scourge of Valkas')).power, aiPT(bf('Big Ogre')).power]")
    ok(r == [7, 5, 5], f"Lathliss: Dragons get +1/+0, the Ogre doesn't: {r}")
    pg.evaluate("act('Scourge of Valkas')"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiPT(bf('Scourge of Valkas')).power") == 6, "Scourge of Valkas pumps itself")

    # 9. Dragon's Hoard: a Dragon entering adds a gold counter; then remove it to draw
    pg.evaluate("fresh([\"Dragon's Hoard\"]); aiEnterBattlefield('player', mk('Lathliss, Dragon Queen')); aiApplyAllReminders()"); pg.wait_for_timeout(300)
    ok(pg.evaluate("(bf(\"Dragon's Hoard\").other || {}).gold") == 1, "Dragon's Hoard gets a gold counter when a Dragon enters")
    pg.evaluate("act(\"Dragon's Hoard\")"); pg.wait_for_timeout(200)
    ok(pg.evaluate("(bf(\"Dragon's Hoard\").other || {}).gold || 0") == 0 and pg.evaluate("aiGame.player.hand.length") == 3, "removing the gold counter draws a card")

    # 10. Abilities use the stack, and "counter target spell" can't target them
    pg.evaluate("fresh(['Mind Stone', 'Swamp']); aiGame.stack = [{ side: 'player', card: bf('Mind Stone'), ability: true, acts: [], id: 'ab1' }]")
    ok(pg.evaluate("aiParseEffect('ai', mk('Counter Test'), 'counter target spell.', {}).filter(a => a.aiTarget).length") == 0, "a counterspell can't target an ability")
    pg.evaluate("aiGame.stack = []")

    # 11. Tribal enter triggers
    pg.evaluate("fresh(['Champion of the Perished']); aiEnterBattlefield('player', mk('Plain Zombie')); aiApplyAllReminders(); aiEnterBattlefield('ai', mk('Plain Zombie')); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("bf('Champion of the Perished').counters") == 1, "Champion of the Perished grows for your Zombie, not the AI's")
    pg.evaluate("fresh(['Grey Bear', 'Plain Zombie'], ['Noxious Ghoul', 'Big Ogre']); aiEnterBattlefield('player', mk('Plain Zombie'))"); pg.wait_for_timeout(200)
    r = pg.evaluate("[aiPT(bf('Grey Bear')).power, aiPT(aiGame.ai.battlefield.find(c => c.name === 'Big Ogre')).power, aiPT(bf('Plain Zombie')).power]")
    ok(r == [1, 4, 2], f"the AI's Noxious Ghoul triggers on your Zombie: non-Zombies get -1/-1: {r}")
    pg.evaluate("fresh(['Swamp']); aiEnterBattlefield('player', mk('Ayara, First of Locthwain')); aiEnterBattlefield('player', mk('Plain Zombie')); aiEnterBattlefield('player', mk('Big Ogre')); aiApplyAllReminders()"); pg.wait_for_timeout(300)
    r = pg.evaluate("[aiGame.player.life, aiGame.ai.life]")
    ok(r == [42, 38], f"Ayara drains for herself and the black Zombie, not the red Ogre: {r}")
    pg.evaluate("fresh(['Scourge of Valkas']); aiEnterBattlefield('player', mk('Lathliss, Dragon Queen'))"); pg.wait_for_timeout(200)
    rem = pg.evaluate("aiGame.reminders.map(r => r.name + ': ' + r.actions.map(a => a.desc).join(';'))")
    ok(any('Scourge of Valkas' in x and '2 damage' in x for x in rem), f"Scourge of Valkas triggers for another Dragon with X = 2: {rem}")
    pg.evaluate("fresh(['Warstorm Surge']); aiEnterBattlefield('player', mk('Big Ogre')); aiApplyAllReminders()"); pg.wait_for_timeout(300)
    if pg.evaluate("aiGame.mode") == 'target': pg.evaluate("arPickTarget({ type: 'player', side: 'ai' })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.ai.life") == 35, "Warstorm Surge: the 5-power Ogre deals 5 damage")
    pg.evaluate("fresh(['Dragon Tempest']); const s = mk('Scourge of Valkas'); window._s = s; aiEnterBattlefield('player', s); aiApplyAllReminders()"); pg.wait_for_timeout(300)
    while pg.evaluate("aiGame.mode") == 'target':
        pg.evaluate("arPickTarget({ type: 'player', side: 'ai' })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiHasKw(_s, 'haste')"), "Dragon Tempest gives the entering flyer haste")

    pg.evaluate("fresh(['Lathliss, Dragon Queen']); aiEnterBattlefield('player', mk('Scourge of Valkas')); aiGame.reminders = aiGame.reminders.filter(r => r.name.startsWith('Lathliss')); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    r = pg.evaluate("aiGame.player.battlefield.filter(c => c.tokenData).map(c => [c.name, c.tokenData.color, aiPT(c).power, aiHasKw(c, 'flying')])")
    ok(r == [['Dragon', 'R', 5, True]], f"Lathliss makes a red 5/5 flying Dragon when another nontoken Dragon enters: {r}")

    # 12. Cast triggers with kinds, opponent casts, changeling
    pg.evaluate("fresh(['Firespitter Whelp']); aiFireTriggers('cast', 'player', { card: mk('Mutilate') }); aiFireTriggers('cast', 'player', { card: mk('Lathliss, Dragon Queen') }); aiFireTriggers('cast', 'player', { card: mk('Grey Bear') })")
    ok(pg.evaluate("aiGame.reminders.length") == 2, "Firespitter Whelp: noncreature yes, Dragon yes, Bear no")
    pg.evaluate("fresh([], ['Taurean Mauler']); aiFireTriggers('opp-cast', 'ai', { card: mk('Grey Bear'), who: 'player' })")
    ok(pg.evaluate("aiGame.ai.battlefield[0].counters") == 1, "the AI's Taurean Mauler grows when you cast a spell")
    ok(pg.evaluate("aiMatchesDesc(aiGame.ai.battlefield[0], 'zombie', null)"), "changeling counts as a Zombie")
    pg.evaluate("fresh([\"Bontu's Monument\"]); aiFireTriggers('cast', 'player', { card: mk('Plain Zombie') }); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("[aiGame.player.life, aiGame.ai.life]") == [41, 39], "Bontu's Monument drains 1 when you cast a creature")
    ok(pg.evaluate("aiCostAdjust('player', mk('Plain Zombie')).delta") == -1, "Bontu's Monument makes black creatures cost 1 less")

    # 13. Dies triggers for nontoken creatures
    pg.evaluate("fresh(['Open the Graves', 'Midnight Reaper', 'Grey Bear']); aiToGraveyard('player', bf('Grey Bear')); aiApplyAllReminders()"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ tokens: aiGame.player.battlefield.filter(c => c.tokenData).length, life: aiGame.player.life, hand: aiGame.player.hand.length })")
    ok(r == {'tokens': 1, 'life': 39, 'hand': 3}, f"Open the Graves makes a Zombie; Midnight Reaper: 1 damage to you and a card: {r}")

    # 14. Diregraf Colossus: counters per Zombie card in the graveyard; Zombie spells make tapped tokens
    pg.evaluate("fresh([]); aiGame.player.graveyard = [mk('Plain Zombie'), mk('Plain Zombie'), mk('Grey Bear')]; aiEnterBattlefield('player', mk('Diregraf Colossus'))")
    ok(pg.evaluate("bf('Diregraf Colossus').counters") == 2, "Diregraf Colossus enters with two counters")
    pg.evaluate("aiFireTriggers('cast', 'player', { card: mk('Plain Zombie') }); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.battlefield.filter(c => c.tokenData && c.tapped).length") == 1, "casting a Zombie makes a tapped Zombie token")

    # 15. Lords for every player, Mutilate, Gray Merchant, Necrotic Hex, Geier Reach, Haven, Terror, Breath Weapon
    pg.evaluate("fresh(['Lord of the Undead', 'Plain Zombie'], ['Plain Zombie']);")
    ok(pg.evaluate("[aiPT(bf('Plain Zombie')).power, aiPT(aiGame.ai.battlefield[0]).power, aiPT(bf('Lord of the Undead')).power]") == [3, 3, 2], "Lord of the Undead pumps every Zombie but itself")
    pg.evaluate("fresh(['Bad Moon', 'Plain Zombie'], ['Plain Zombie', 'Big Ogre'])")
    ok(pg.evaluate("[aiPT(bf('Plain Zombie')).power, aiPT(aiGame.ai.battlefield[0]).power, aiPT(aiGame.ai.battlefield[1]).power]") == [3, 3, 5], "Bad Moon pumps black creatures on both sides")
    pg.evaluate("fresh(['Swamp', 'Swamp', 'Big Ogre'], ['Big Ogre']); aiRunActions(aiParseEffect('player', mk('Mutilate'), aiOracle(mk('Mutilate')), {}))"); pg.wait_for_timeout(200)
    ok(pg.evaluate("[aiPT(bf('Big Ogre')).power, aiPT(aiGame.ai.battlefield[0]).power]") == [3, 3], "Mutilate gives -2/-2 with two Swamps")
    pg.evaluate("fresh(['Bad Moon', 'Ayara, First of Locthwain']); aiEnterBattlefield('player', mk('Gray Merchant of Asphodel')); aiApplyAllReminders()"); pg.wait_for_timeout(300)
    r = pg.evaluate("[aiGame.player.life, aiGame.ai.life]")
    ok(r == [47, 33], f"Gray Merchant drains 6 (devotion: Ayara BBB, Gray Merchant BB, Bad Moon B), plus 1 from Ayara seeing a black creature enter: {r}")
    pg.evaluate("fresh(['Grey Bear'], ['Big Ogre']); aiRunActions(aiParseEffect('player', mk('Necrotic Hex'), aiOracle(mk('Necrotic Hex')), {}))"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ mine: aiGame.player.battlefield.filter(c => c.tokenData && c.tapped).length, theirs: aiGame.ai.battlefield.length })")
    ok(r == {'mine': 6, 'theirs': 0}, f"Necrotic Hex: everything sacrificed, then six tapped Zombies: {r}")
    pg.evaluate("fresh(['Geier Reach Sanitarium', 'Swamp', 'Swamp']); window._ah = aiGame.ai.hand.length; act('Geier Reach Sanitarium')"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ hand: aiGame.player.hand.length, gy: aiGame.player.graveyard.length, aiHand: aiGame.ai.hand.length - _ah })")
    ok(r == {'hand': 2, 'gy': 1, 'aiHand': 0}, f"Geier Reach: each player draws then discards: {r}")
    pg.evaluate("fresh(['Haven of the Spirit Dragon', 'Swamp', 'Swamp']); aiGame.player.graveyard = [mk('Grey Bear'), mk('Scourge of Valkas')]; act('Haven of the Spirit Dragon')"); pg.wait_for_timeout(200)
    legal = pg.evaluate("aiGame.targeting ? aiAllTargets(aiGame.targeting.action.target.test).map(t => t.card.name) : []")
    ok(legal == ['Scourge of Valkas'], f"Haven of the Spirit Dragon can only return the Dragon: {legal}")
    pg.evaluate("arPickTarget({ type: 'gy', side: 'player', card: aiGame.player.graveyard.find(c => c.name === 'Scourge of Valkas') })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.hand.some(c => c.name === 'Scourge of Valkas') && aiGame.player.graveyard.some(c => c.name === 'Haven of the Spirit Dragon')"), "Haven returns the Dragon and is sacrificed")
    pg.evaluate("fresh(['Grey Bear']); aiEnterBattlefield('player', mk('Terror of Mount Velus')); aiApplyAllReminders()"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiHasKw(bf('Grey Bear'), 'double strike')"), "Terror of Mount Velus gives your creatures double strike")
    pg.evaluate("fresh(['Grey Bear', 'Scourge of Valkas'], ['Plain Zombie']); aiRunActions(aiParseEffect('player', mk('Breath Weapon'), aiOracle(mk('Breath Weapon')), {}))"); pg.wait_for_timeout(200)
    ok(pg.evaluate("[!!bf('Grey Bear'), !!bf('Scourge of Valkas'), aiGame.ai.battlefield.length]") == [False, True, 0], "Breath Weapon kills the non-Dragons only")
    pg.evaluate("fresh(['Memorial to Folly', 'Swamp', 'Swamp', 'Swamp']); aiGame.player.graveyard = [mk('Big Ogre')]; act('Memorial to Folly')"); pg.wait_for_timeout(200)
    pg.evaluate("if (aiGame.mode === 'target') arPickTarget({ type: 'gy', side: 'player', card: aiGame.player.graveyard.find(c => c.name === 'Big Ogre') })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.hand.some(c => c.name === 'Big Ogre')"), "Memorial to Folly returns a creature card to your hand")
    pg.evaluate("fresh([\"Commander's Sphere\"]); act(\"Commander's Sphere\")"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.hand.length") == 3 and not pg.evaluate("!!bf(\"Commander's Sphere\")"), "Commander's Sphere: sacrifice it to draw")
    pg.evaluate("fresh(['Infernal Idol', 'Swamp', 'Swamp', 'Swamp'])"); pg.evaluate("act('Infernal Idol')"); pg.wait_for_timeout(200)
    ok(pg.evaluate("[aiGame.player.hand.length, aiGame.player.life]") == [4, 38], "Infernal Idol: draw two, lose 2")

    # 16. The AI uses a clearly good ability with spare mana (late game), and the support check agrees
    pg.evaluate("""fresh([], ['Infernal Idol', 'Swamp', 'Swamp', 'Swamp', 'Swamp', 'Swamp', 'Swamp', 'Swamp']); aiGame.activePlayer = 'ai'; aiGame.step = 'main2'; window._aih = aiGame.ai.hand.length; aiAIUseAbilities(() => { window._aidone = true; })""")
    pg.wait_for_timeout(300)
    ok(pg.evaluate("aiGame.ai.hand.length - _aih") == 2 and pg.evaluate("aiGame.ai.graveyard.some(c => c.name === 'Infernal Idol')"), "the AI cracks Infernal Idol late in the game")
    cov = pg.evaluate("['Ghoulcaller Gisa','Castle Locthwain','Cryptbreaker','Champion of the Perished','Lord of the Undead','Gray Merchant of Asphodel','Necrotic Hex','Taurean Mauler','Breath Weapon'].map(n => n + ':' + aiCoverCard({ name: n, uid: 'c' }).status)")
    ok(all(c.endswith(':auto') for c in cov), f"support check shows these cards as automatic: {cov}")
    ok(pg.evaluate("aiCoverCard({ name: 'Haven of the Spirit Dragon', uid: 'c' }).status") == 'auto', "Haven of the Spirit Dragon is automatic in the support check")
    pg.evaluate("aiGame.activePlayer = 'player'; fresh(['Mind Stone', 'Swamp'])"); pg.wait_for_timeout(200)
    pg.screenshot(path="out/ability_board.png")
    b.close()
if bad: print("FAIL " + "; ".join(bad))
print("errors", errs)
