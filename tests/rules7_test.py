"""Seventh batch of reported cards (nightly run of 2026-12-27): Sagas and read ahead (The Elder Dragon War),
"any number" choices (discard or sacrifice any number, then draw that many), "dies or is put into exile" and
"third from the top" (God-Eternal Bontu), a mode chosen as a permanent enters plus "leaves the battlefield"
triggers (Outpost Siege), and celebration turning a creature into a Dragon (Goddric, Cloaked Reveler)."""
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
  C('Gold Idol', 'Artifact', '{2}', null, null, '', []);
  C('The Elder Dragon War', 'Enchantment — Saga', '{2}{R}{R}', null, null, "Read ahead (Choose a chapter and start with that many lore counters. Add one after your draw step. Skipped chapters don't trigger. Sacrifice after III.)\nI — This Saga deals 2 damage to each creature and each opponent.\nII — Discard any number of cards, then draw that many cards.\nIII — Create a 4/4 red Dragon creature token with flying.", ['R']);
  C('Plain Saga', 'Enchantment — Saga', '{1}{B}', null, null, "(As this Saga enters and after your draw step, add a lore counter. Sacrifice after II.)\nI, II — You gain 2 life.", ['B']);
  C('God-Eternal Bontu', 'Legendary Creature — Zombie God', '{3}{B}{B}', '5', '6', "Menace\nWhen God-Eternal Bontu enters, sacrifice any number of other permanents, then draw that many cards.\nWhen God-Eternal Bontu dies or is put into exile from the battlefield, you may put her into her owner's library third from the top.", ['B'], ['Menace']);
  C('Outpost Siege', 'Enchantment', '{3}{R}', null, null, "As this enchantment enters, choose Khans or Dragons.\n• Khans — At the beginning of your upkeep, exile the top card of your library. Until end of turn, you may play that card.\n• Dragons — Whenever a creature you control leaves the battlefield, this enchantment deals 1 damage to any target.", ['R']);
  C('Goddric, Cloaked Reveler', 'Legendary Creature — Human Noble', '{1}{R}{R}', '3', '3', 'Haste\nCelebration — As long as two or more nonland permanents entered the battlefield under your control this turn, Goddric is a Dragon with base power and toughness 4/4, flying, and "{R}: Dragons you control get +1/+0 until end of turn." (He loses all other creature types.)', ['R'], ['Haste']);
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
        aiGame.reminders = []; aiGame.mode = null; aiGame.step = 'main1'; aiGame.activePlayer = 'player'; aiGame.choosing = null; aiGame.targeting = null; aiGame.optionalAsk = null; aiGame.modalAsk = null; aiGame.log = []; aiGame.entered = null; aiRender(); };
      window.bf = n => aiGame.player.battlefield.find(c => c.name === n);
      window.abf = n => aiGame.ai.battlefield.find(c => c.name === n);
      window.hand = n => aiGame.player.hand.find(c => c.name === n);
      window.enter = (side, n) => { const c = mk(n); aiEnterBattlefield(side, c); if (arAskOpen() && window._ans != null) arAskPick(window._ans); aiRender(); return c; };
      window.answer = v => { window._ans = v; };
      window.rems = () => aiGame.reminders.map(r => r.label + ': ' + r.name); }""")

    # ---------- The Elder Dragon War: a Saga with read ahead ----------
    pg.evaluate("fresh(['Grey Bear'], ['Grey Bear', 'Big Ogre'], ['Swamp', 'Mountain', 'Gold Idol']); answer(1); window.saga = enter('player', 'The Elder Dragon War')")
    r = pg.evaluate("({ lore: saga.other.lore, rems: rems() })")
    ok(r == {'lore': 1, 'rems': ['Chapter I: The Elder Dragon War']}, f"the Saga enters with 1 lore counter and chapter I triggers: {r}")
    pg.evaluate("aiApplyReminder(0)"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ mine: aiGame.player.battlefield.map(c => c.name), theirs: aiGame.ai.battlefield.map(c => c.name), ai: aiGame.ai.life, me: aiGame.player.life })")
    ok(r == {'mine': ['The Elder Dragon War'], 'theirs': ['Big Ogre'], 'ai': 38, 'me': 40}, f"chapter I: 2 damage to each creature (the bears die, the 5/5 lives) and 2 to the AI only: {r}")
    pg.evaluate("aiSagaTurnLore('player')"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ lore: saga.other.lore, rems: rems() })")
    ok(r == {'lore': 2, 'rems': ['Chapter II: The Elder Dragon War']}, f"after your draw step the Saga gets a second lore counter and chapter II triggers: {r}")
    pg.evaluate("aiApplyReminder(0)"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ mode: aiGame.mode, any: aiGame.choosing && aiGame.choosing.any, zone: aiGame.choosing && aiGame.choosing.zone })")
    ok(r == {'mode': 'choose', 'any': True, 'zone': 'hand'}, f"chapter II asks you to pick any number of cards from your hand: {r}")
    pg.evaluate("arToggleChoose(hand('Swamp').uid); arToggleChoose(hand('Mountain').uid); arConfirmChoose()"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ hand: aiGame.player.hand.map(c => c.name).sort(), gy: aiGame.player.graveyard.map(c => c.name).sort(), saga: !!bf('The Elder Dragon War') })")
    ok(r == {'hand': ['Gold Idol', 'Swamp', 'Swamp'], 'gy': ['Grey Bear', 'Mountain', 'Swamp'], 'saga': True}, f"discarding 2 draws 2 (the library is all Swamps; the bear died to chapter I) and the Saga stays: {r}")
    pg.evaluate("aiSagaTurnLore('player')"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ lore: saga.other.lore, rems: rems(), saga: !!bf('The Elder Dragon War') })")
    ok(r == {'lore': 3, 'rems': ['Chapter III: The Elder Dragon War'], 'saga': True}, f"chapter III triggers; the Saga waits until it has resolved: {r}")
    pg.evaluate("aiApplyReminder(0)"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ bf: aiGame.player.battlefield.map(c => c.name + (c.tokenData ? ' ' + aiPT(c).power + '/' + aiPT(c).toughness + (aiHasKw(c, 'flying') ? ' flying' : '') : '')), gy: aiGame.player.graveyard.map(c => c.name).includes('The Elder Dragon War') })")
    ok(r == {'bf': ['Dragon 4/4 flying'], 'gy': True}, f"chapter III makes a 4/4 flying Dragon, then the Saga is sacrificed: {r}")

    # read ahead: start at chapter III, chapters I and II don't trigger
    pg.evaluate("fresh(['Grey Bear'], ['Grey Bear']); answer(3); window.saga = enter('player', 'The Elder Dragon War')")
    r = pg.evaluate("({ lore: saga.other.lore, rems: rems() })")
    ok(r == {'lore': 3, 'rems': ['Chapter III: The Elder Dragon War']}, f"read ahead to chapter III: only chapter III triggers: {r}")
    pg.evaluate("aiDismissReminder(0)"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ saga: !!bf('The Elder Dragon War'), bears: aiGame.player.battlefield.length + aiGame.ai.battlefield.length })")
    ok(r == {'saga': False, 'bears': 2}, f"skipping the last chapter still sacrifices the Saga, and the bears were never hit: {r}")

    # chapters written as "I, II —"
    pg.evaluate("fresh([]); window.saga = enter('player', 'Plain Saga'); aiApplyReminder(0); aiSagaTurnLore('player'); aiApplyReminder(0)"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ life: aiGame.player.life, saga: !!bf('Plain Saga') })")
    ok(r == {'life': 44, 'saga': False}, f"an 'I, II' chapter triggers on both counters (2 + 2 life), then the Saga goes: {r}")

    # the AI's Saga runs by itself
    pg.evaluate("fresh(['Grey Bear', 'Big Ogre'], []); aiGame.ai.hand = [mk('Swamp')]; aiGame.ai.battlefield = Array.from({ length: 8 }, () => mk('Swamp')); enter('ai', 'The Elder Dragon War')"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ mine: aiGame.player.battlefield.map(c => c.name), life: aiGame.player.life, lore: abf('The Elder Dragon War').other.lore })")
    ok(r == {'mine': ['Big Ogre'], 'life': 38, 'lore': 1}, f"the AI's chapter I hits your creatures and you: {r}")
    pg.evaluate("aiSagaTurnLore('ai')"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ gy: aiGame.ai.graveyard.map(c => c.name), hand: aiGame.ai.hand.length })")
    ok(r == {'gy': ['Swamp'], 'hand': 1}, f"the AI's chapter II: with 8 lands out it discards its spare land and draws one: {r}")
    pg.evaluate("aiSagaTurnLore('ai')"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ dragon: aiGame.ai.battlefield.some(c => c.tokenData && c.name === 'Dragon'), saga: !!abf('The Elder Dragon War') })")
    ok(r == {'dragon': True, 'saga': False}, f"the AI's chapter III makes its Dragon and the Saga is sacrificed: {r}")

    # the real turn: a lore counter is added in your precombat main phase
    pg.evaluate("fresh([]); window.saga = enter('player', 'Plain Saga'); aiApplyReminder(0); aiStartPlayerTurn()"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ lore: saga.other.lore, rems: rems() })")
    ok(r == {'lore': 2, 'rems': ['Chapter II: Plain Saga']}, f"starting your turn adds a lore counter after the draw: {r}")

    # ---------- God-Eternal Bontu ----------
    pg.evaluate("fresh(['Gold Idol', 'Gold Idol', 'Grey Bear', 'Swamp'], []); window.bontu = enter('player', 'God-Eternal Bontu')")
    ok(pg.evaluate("rems()") == ['Enters: God-Eternal Bontu'], "Bontu's enters trigger shows up")
    pg.evaluate("aiApplyReminder(0)"); pg.wait_for_timeout(300)
    pg.screenshot(path="out/rules7_choose_any.png")
    r = pg.evaluate("({ mode: aiGame.mode, any: !!(aiGame.choosing && aiGame.choosing.any), bontuChoosable: aiGame.choosing.action.choose.test(bontu) })")
    ok(r == {'mode': 'choose', 'any': True, 'bontuChoosable': False}, f"you pick any number of OTHER permanents: {r}")
    pg.evaluate("aiGame.player.battlefield.filter(c => c.name === 'Gold Idol').forEach(c => arToggleChoose(c.uid)); arConfirmChoose()"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ bf: aiGame.player.battlefield.map(c => c.name).sort(), hand: aiGame.player.hand.length, gy: aiGame.player.graveyard.length })")
    ok(r == {'bf': ['God-Eternal Bontu', 'Grey Bear', 'Swamp'], 'hand': 2, 'gy': 2}, f"sacrificing the two Idols draws two cards: {r}")
    pg.evaluate("fresh(['Gold Idol'], []); window.bontu = enter('player', 'God-Eternal Bontu'); aiApplyReminder(0); arConfirmChoose()"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ bf: aiGame.player.battlefield.length, hand: aiGame.player.hand.length, mode: aiGame.mode })")
    ok(r == {'bf': 2, 'hand': 0, 'mode': None}, f"choosing nothing is allowed and draws nothing: {r}")
    pg.evaluate("aiDestroyT({ type: 'perm', side: 'player', card: bontu })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("rems()") == ['Dies: God-Eternal Bontu'], f"Bontu dying triggers: {pg.evaluate('rems()')}")
    pg.evaluate("aiApplyReminder(0)"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ third: aiGame.player.library[2].name, gy: aiGame.player.graveyard.map(c => c.name), lib: aiGame.player.library.length })")
    ok(r == {'third': 'God-Eternal Bontu', 'gy': [], 'lib': 11}, f"Apply puts Bontu third from the top of your library: {r}")
    pg.evaluate("fresh([], []); window.bontu = enter('player', 'God-Eternal Bontu'); aiGame.reminders = []; aiExileT({ type: 'perm', side: 'player', card: bontu })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("rems()") == ['Exiled: God-Eternal Bontu'], f"Bontu being exiled triggers too: {pg.evaluate('rems()')}")
    pg.evaluate("aiDismissReminder(0)"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.player.exile.map(c => c.name)") == ['God-Eternal Bontu'], "Skip leaves her in exile (the ability is a 'may')")
    pg.evaluate("fresh(['Grey Bear'], ['Gold Idol']); window.ab = enter('ai', 'God-Eternal Bontu'); aiExileT({ type: 'perm', side: 'ai', card: ab })"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ third: aiGame.ai.library[2].name, exile: aiGame.ai.exile.length, idol: !!abf('Gold Idol') })")
    ok(r == {'third': 'God-Eternal Bontu', 'exile': 0, 'idol': True}, f"the AI's Bontu: keeps its Idol, and goes third from the top when exiled: {r}")

    # ---------- Outpost Siege ----------
    pg.evaluate("fresh(['Grey Bear', 'Grey Bear'], ['Big Ogre']); answer('dragons'); window.siege = enter('player', 'Outpost Siege')")
    r = pg.evaluate("({ mode: siege.chosenMode, lines: aiAbilityLines(siege) })")
    ok(r['mode'] == 'dragons' and r['lines'][-1].startswith('whenever a creature you control leaves the battlefield') and len(r['lines']) == 2, f"choosing Dragons keeps only the Dragons ability: {r}")
    pg.evaluate("aiDestroyT({ type: 'perm', side: 'player', card: bf('Grey Bear') })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("rems()") == ['Leaves the battlefield: Outpost Siege'], f"your creature dying triggers Dragons: {pg.evaluate('rems()')}")
    pg.evaluate("aiApplyReminder(0)"); pg.wait_for_timeout(200)
    pg.evaluate("arPickTarget({ type: 'player', side: 'ai' })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("aiGame.ai.life") == 39, "Outpost Siege deals 1 damage to the AI")
    pg.evaluate("aiBounceT({ type: 'perm', side: 'player', card: bf('Grey Bear') })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("rems()") == ['Leaves the battlefield: Outpost Siege'], "returning your creature to your hand triggers it too")
    pg.evaluate("aiGame.reminders = []; aiDestroyT({ type: 'perm', side: 'ai', card: abf('Big Ogre') })"); pg.wait_for_timeout(200)
    ok(pg.evaluate("rems()") == [], "the AI's creature dying does not trigger your Siege")
    pg.evaluate("fresh([], []); answer('khans'); window.siege = enter('player', 'Outpost Siege'); aiFireTriggers('upkeep', 'player', { active: 'player' })"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ mode: siege.chosenMode, rems: aiGame.reminders.map(r => r.actions.map(a => a.desc).join('; ')) })")
    ok(r['mode'] == 'khans' and len(r['rems']) == 1 and 'Exile the top card' in r['rems'][0], f"Khans: your upkeep exiles the top card to play this turn: {r}")
    pg.evaluate("fresh(['Grey Bear'], []); window.as = enter('ai', 'Outpost Siege')")
    ok(pg.evaluate("as.chosenMode") == 'khans', "the AI picks a mode for its Siege")

    # ---------- Goddric, Cloaked Reveler (celebration) ----------
    pg.evaluate("fresh(['Goddric, Cloaked Reveler'], [])")
    look = "(() => { const g = bf('Goddric, Cloaked Reveler'); return { pt: aiPT(g).power + '/' + aiPT(g).toughness, dragon: aiMatchesDesc(g, 'dragon', null), human: /human/.test(aiTypeLine(g)), flying: aiHasKw(g, 'flying'), abil: aiActivatedAbilities(g).length }; })()"
    r = pg.evaluate(look)
    ok(r == {'pt': '3/3', 'dragon': False, 'human': True, 'flying': False, 'abil': 0}, f"no celebration: a 3/3 Human: {r}")
    pg.evaluate("enter('player', 'Swamp'); enter('player', 'Mountain')")
    ok(pg.evaluate(look)['pt'] == '3/3', "two lands entering don't count (they must be nonland permanents)")
    pg.evaluate("enter('player', 'Gold Idol'); enter('player', 'Gold Idol')")
    r = pg.evaluate(look)
    ok(r == {'pt': '4/4', 'dragon': True, 'human': False, 'flying': True, 'abil': 1}, f"two nonland permanents entered: a 4/4 flying Dragon with the pump ability: {r}")
    pg.evaluate("aiGame.player.pool = aiEmptyPool(); aiGame.player.pool.R = 1; aiActivate('player', bf('Goddric, Cloaked Reveler'), aiActivatedAbilities(bf('Goddric, Cloaked Reveler'))[0])"); pg.wait_for_timeout(300)
    if pg.evaluate("aiGame.reminders.length || (aiGame.stack || []).length"):
        pg.evaluate("aiGame.stack && aiGame.stack.length && aiResolveTop()"); pg.wait_for_timeout(300)
    ok(pg.evaluate(look)['pt'] == '5/4', f"{{R}}: Dragons you control get +1/+0 (Goddric is one): {pg.evaluate(look)}")
    pg.evaluate("aiGame.entered = null; aiEndOfTurnCleanup()")
    ok(pg.evaluate(look)['pt'] == '3/3', "a new turn: back to a 3/3 Human until two more permanents enter")
    pg.evaluate("enter('player', 'Gold Idol'); aiMakeToken('player', { name: 'Zombie', type: 'Creature — Zombie', p: 2, t: 2, color: 'B' }, 1)")
    ok(pg.evaluate(look)['dragon'], "a token entering counts too")

    # ---------- Card support check ----------
    for n in ['The Elder Dragon War', 'God-Eternal Bontu', 'Outpost Siege', 'Goddric, Cloaked Reveler']:
        cov = pg.evaluate(f"aiCoverCard({{ name: {json.dumps(n)} }})")
        ok(cov['status'] == 'auto', f"support check: {n} is fully automatic: {[(l['status'], l['what']) for l in cov['lines'] if l['status'] != 'auto']}")
    pg.screenshot(path="out/rules7.png")
    b.close()
print("errors", errs)
if errs: print("FAIL page errors: " + "; ".join(errs[:3]))
print(f"{len(bad)} failed")
