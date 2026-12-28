"""Eighth batch of reported cards (nightly run of 2026-12-28): creatures put onto the battlefield "tapped and attacking"
by an attack trigger, before blockers (Minion of the Mighty and its pack tactics), and Baron Helmut Zemo: connive when
you cast a black spell from your hand, and boast (exile black cards with 15+ black symbols, cast up to three copies free)."""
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
  C('Forest', 'Basic Land — Forest', '', null, null, '({T}: Add {G}.)', []);
  C('Grey Bear', 'Creature — Bear', '{1}{G}', '2', '2', '', ['G']);
  C('Big Ogre', 'Creature — Ogre', '{4}{R}', '5', '5', '', ['R']);
  C('Shivan Wyrm', 'Creature — Dragon', '{4}{R}{R}', '5', '5', 'Flying\nWhenever this creature attacks, you gain 3 life.', ['R'], ['Flying']);
  C('Minion of the Mighty', 'Creature — Kobold', '{R}', '0', '1', 'Menace\nPack tactics — Whenever this creature attacks, if you attacked with creatures with total power 6 or greater this combat, you may put a Dragon creature card from your hand onto the battlefield tapped and attacking.', ['R'], ['Menace']);
  C('Baron Helmut Zemo', 'Legendary Creature — Human Noble Villain', '{2}{B}{B}', '3', '3', 'Whenever you cast a black spell from your hand, Baron Helmut Zemo connives.\nBoast — Exile any number of black cards from your graveyard with fifteen or more black mana symbols among their mana costs: Copy those exiled cards. You may cast up to three of the copies without paying their mana costs. (Activate only if this creature attacked this turn and only once each turn.)', ['B']);
  C('Dusk Sip', 'Instant', '{B}', null, null, 'You gain 1 life.', ['B']);
  C('Green Sip', 'Instant', '{G}', null, null, 'You gain 1 life.', ['G']);
  C('Night Horror', 'Creature — Horror', '{B}{B}{B}{B}{B}', '4', '4', '', ['B']);
  C('Dread Wail', 'Sorcery', '{B}{B}{B}{B}{B}', null, null, 'Each opponent loses 3 life.', ['B']);
  C('Deep Gloom', 'Instant', '{3}{B}{B}{B}{B}{B}', null, null, 'You gain 4 life.', ['B']);
  C('Murky Pact', 'Sorcery', '{1}{B/G}', null, null, 'You gain 2 life.', ['B', 'G']);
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
      window.lands = (n, k) => Array(k).fill(n);
      window.fresh = (mine, theirs, hand, aiHand) => { const P = aiGame.player, A = aiGame.ai;
        P.battlefield = (mine || []).map(mk); A.battlefield = (theirs || []).map(mk); P.graveyard = []; A.graveyard = []; P.exile = []; A.exile = []; aiGame.stack = [];
        P.hand = (hand || []).map(mk); A.hand = (aiHand || []).map(mk); P.life = 40; A.life = 40; P.pool = aiEmptyPool(); A.pool = aiEmptyPool();
        P.library = Array.from({ length: 10 }, () => mk('Swamp')); A.library = Array.from({ length: 10 }, () => mk('Swamp'));
        [...P.battlefield, ...A.battlefield].forEach(c => { c.summonSick = false; });
        aiGame.reminders = []; aiGame.mode = null; aiGame.step = 'main1'; aiGame.activePlayer = 'player'; aiGame.choosing = null; aiGame.targeting = null; aiGame.optionalAsk = null; aiGame.modalAsk = null; aiGame.log = []; aiGame.lastCombat = null; aiGame.inCombat = false; aiRender(); };
      window.bf = n => aiGame.player.battlefield.find(c => c.name === n);
      window.abf = n => aiGame.ai.battlefield.find(c => c.name === n);
      window.hand = n => aiGame.player.hand.find(c => c.name === n);
      window.attack = names => { aiGoToCombat(); aiGame.attackSel = names.map(n => bf(n).uid); aiConfirmAttack(); };
      window.askNames = () => arAskOpen() && arAskOpts ? (arAskOpts.options || []).map(o => o.label) : null;
      window.explains = () => aiGame.log.map((l, i) => rvExplain(l.msg, i)[0]);
      window.logHas = re => aiGame.log.some(l => new RegExp(re).test(typeof l === 'string' ? l : (l.text || l.msg || JSON.stringify(l)))); }""")

    # ---------- Minion of the Mighty: pack tactics ----------
    # Not enough power: Minion (0) + Big Ogre (5) = 5, so pack tactics doesn't trigger
    pg.evaluate("fresh(['Minion of the Mighty', 'Big Ogre'], [], ['Shivan Wyrm']); attack(['Minion of the Mighty', 'Big Ogre'])"); pg.wait_for_timeout(500)
    r = pg.evaluate("({ ask: askNames(), hand: aiGame.player.hand.map(c => c.name), ai: aiGame.ai.life, rems: aiGame.reminders.map(x => x.name) })")
    ok(r == {'ask': None, 'hand': ['Shivan Wyrm'], 'ai': 35, 'rems': []}, f"attacking with total power 5: no pack tactics, the Dragon stays in hand, the AI takes 5: {r}")

    # Enough power: Minion + Ogre + Bear = 7. The choice opens at once, before blockers, and offers only Dragons
    pg.evaluate("fresh(['Minion of the Mighty', 'Big Ogre', 'Grey Bear'], [], ['Shivan Wyrm', 'Grey Bear']); attack(['Minion of the Mighty', 'Big Ogre', 'Grey Bear'])"); pg.wait_for_timeout(500)
    r = pg.evaluate("({ ask: askNames(), ai: aiGame.ai.life })")
    ok(r == {'ask': ['Shivan Wyrm'], 'ai': 40}, f"total power 7: you're asked which Dragon to put in (only the Dragon is offered), before any damage: {r}")
    pg.screenshot(path="out/rules8_minion.png")
    pg.evaluate("arAskPick(arAskOpts.options[0].value)"); pg.wait_for_timeout(600)
    r = pg.evaluate("({ hand: aiGame.player.hand.map(c => c.name), wyrm: !!bf('Shivan Wyrm'), tapped: bf('Shivan Wyrm') && bf('Shivan Wyrm').tapped, ai: aiGame.ai.life, me: aiGame.player.life, attacks: bf('Shivan Wyrm') && bf('Shivan Wyrm').attackCount || 0 })")
    ok(r == {'hand': ['Grey Bear'], 'wyrm': True, 'tapped': True, 'ai': 28, 'me': 40, 'attacks': 0},
       f"the Wyrm enters tapped and attacking and deals its 5 combat damage (5+2+0+5 = 12); it was never declared as an attacker, so its own attack trigger doesn't fire: {r}")

    ok('Joining the attack' in pg.evaluate("explains()"), "Rewind explains the Dragon joining the attack")

    # Saying no keeps the Dragon in hand
    pg.evaluate("fresh(['Minion of the Mighty', 'Big Ogre', 'Grey Bear'], [], ['Shivan Wyrm']); attack(['Minion of the Mighty', 'Big Ogre', 'Grey Bear'])"); pg.wait_for_timeout(500)
    pg.evaluate("arAskPick(null)"); pg.wait_for_timeout(600)
    r = pg.evaluate("({ hand: aiGame.player.hand.map(c => c.name), ai: aiGame.ai.life })")
    ok(r == {'hand': ['Shivan Wyrm'], 'ai': 33}, f"choosing not to put one in: the Dragon stays in hand and the AI takes 7: {r}")

    # The new attacker can be blocked: the AI's blockers see it
    pg.evaluate("fresh(['Minion of the Mighty', 'Big Ogre', 'Grey Bear'], ['Shivan Wyrm'], ['Shivan Wyrm']); attack(['Minion of the Mighty', 'Big Ogre', 'Grey Bear'])"); pg.wait_for_timeout(500)
    ok(pg.evaluate("askNames()") == ['Shivan Wyrm'], "with an AI blocker around, pack tactics still asks first")
    pg.evaluate("aiGame.ai.life = 9; arAskPick(arAskOpts.options[0].value)"); pg.wait_for_timeout(600)
    r = pg.evaluate("({ over: !!aiGame.over, ai: aiGame.ai.life })")
    ok(r['ai'] < 9, f"the joined Dragon counts as an attacker the AI has to deal with: {r}")

    # The AI's Minion: it attacks (0 power, but the others add up to 6+, and your lone Bear can't block a menace creature)
    # and puts its Dragon in, which you can block
    pg.evaluate("""fresh([], ['Minion of the Mighty', 'Big Ogre', 'Grey Bear'], [], ['Shivan Wyrm']); aiGame.activePlayer = 'ai';
      aiGame.player.battlefield = [mk('Grey Bear')]; aiGame.player.battlefield[0].summonSick = false; aiGame.player.life = 40; aiAICombat()"""); pg.wait_for_timeout(600)
    r = pg.evaluate("({ mode: aiGame.mode, wyrm: !!abf('Shivan Wyrm'), attacking: !!(abf('Shivan Wyrm') || {}).attacking, pending: (aiGame.pending || []).map(u => aiGame.ai.battlefield.find(c => c.uid === u).name).sort() })")
    ok(r == {'mode': 'block', 'wyrm': True, 'attacking': True, 'pending': ['Big Ogre', 'Grey Bear', 'Minion of the Mighty', 'Shivan Wyrm']},
       f"the AI attacks with its Minion, puts Shivan Wyrm in attacking, and you get to block all four: {r}")
    pg.evaluate("aiConfirmBlocks(true)"); pg.wait_for_timeout(600)
    ok(pg.evaluate("aiGame.player.life") == 28, f"no blocks: you take 5+2+0+5 = 12: {pg.evaluate('aiGame.player.life')}")

    # ---------- Baron Helmut Zemo: connive when you cast a black spell from your hand ----------
    pg.evaluate("fresh(['Baron Helmut Zemo', ...lands('Swamp', 3), ...lands('Mountain', 2)], [], ['Dusk Sip', 'Grey Bear']); aiPlayerPlayCard(hand('Dusk Sip').uid)"); pg.wait_for_timeout(600)
    r = pg.evaluate("({ rems: aiGame.reminders.map(x => x.label + ': ' + x.name), life: aiGame.player.life })")
    ok(r == {'rems': ['Cast: Baron Helmut Zemo'], 'life': 41}, f"casting a black spell from your hand triggers Zemo: {r}")
    pg.evaluate("aiApplyReminder(0)"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ mode: aiGame.mode, zone: aiGame.choosing && aiGame.choosing.zone, hand: aiGame.player.hand.map(c => c.name).sort() })")
    ok(r == {'mode': 'choose', 'zone': 'hand', 'hand': ['Grey Bear', 'Swamp']}, f"Zemo connives: you draw a card, then pick a card in hand to discard: {r}")
    pg.evaluate("arToggleChoose(hand('Grey Bear').uid); arConfirmChoose()"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ hand: aiGame.player.hand.map(c => c.name), gy: aiGame.player.graveyard.map(c => c.name).sort(), pt: aiPT(bf('Baron Helmut Zemo')).power + '/' + aiPT(bf('Baron Helmut Zemo')).toughness, mode: aiGame.mode })")
    ok(r == {'hand': ['Swamp'], 'gy': ['Dusk Sip', 'Grey Bear'], 'pt': '4/4', 'mode': None}, f"discarding a nonland card puts a +1/+1 counter on Zemo: {r}")

    ok('Connive' in pg.evaluate("explains()"), "Rewind explains connive")

    # Discarding a land: no counter
    pg.evaluate("fresh(['Baron Helmut Zemo', ...lands('Swamp', 3)], [], ['Dusk Sip', 'Mountain']); aiPlayerPlayCard(hand('Dusk Sip').uid)"); pg.wait_for_timeout(500)
    pg.evaluate("aiApplyReminder(0)"); pg.wait_for_timeout(300)
    pg.evaluate("arToggleChoose(hand('Mountain').uid); arConfirmChoose()"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ gy: aiGame.player.graveyard.map(c => c.name).sort(), pt: aiPT(bf('Baron Helmut Zemo')).power })")
    ok(r == {'gy': ['Dusk Sip', 'Mountain'], 'pt': 3}, f"discarding a land: no counter: {r}")

    # Not black, or not from your hand: no trigger
    pg.evaluate("fresh(['Baron Helmut Zemo', 'Forest'], [], ['Green Sip'])")
    pg.evaluate("aiPlayerPlayCard(hand('Green Sip').uid)"); pg.wait_for_timeout(500)
    r = pg.evaluate("({ rems: aiGame.reminders.length, gy: aiGame.player.graveyard.map(c => c.name) })")
    ok(r == {'rems': 0, 'gy': ['Green Sip']}, f"a green spell doesn't trigger Zemo: {r}")
    line = "whenever you cast a black spell from your hand, baron helmut zemo connives."
    r = pg.evaluate(f"""(() => {{ const z = bf('Baron Helmut Zemo'), s = mk('Dusk Sip');
      return {{ hand: aiTriggerEffect('cast', {json.dumps(line)}, z, {{ side: 'player', card: s, from: 'hand' }}),
        gy: aiTriggerEffect('cast', {json.dumps(line)}, z, {{ side: 'player', card: s, from: 'graveyard' }}),
        cz: aiTriggerEffect('cast', {json.dumps(line)}, z, {{ side: 'player', card: s, from: 'commandZone' }}) }}; }})()""")
    ok(r == {'hand': 'baron helmut zemo connives.', 'gy': None, 'cz': None}, f"only spells cast from your hand count (not graveyard or command zone): {r}")

    # The AI's Zemo connives on its own
    pg.evaluate("""fresh([], ['Baron Helmut Zemo', ...lands('Swamp', 3)], [], ['Dusk Sip', 'Grey Bear']); aiGame.activePlayer = 'ai'; aiGame.ai.battlefield.forEach(c => c.summonSick = false);
      aiCastSpell('ai', aiGame.ai.hand.find(c => c.name === 'Dusk Sip'), 'hand'); aiStackSettle(() => {})"""); pg.wait_for_timeout(600)
    r = pg.evaluate("({ hand: aiGame.ai.hand.length, gy: aiGame.ai.graveyard.length, lib: aiGame.ai.library.length, life: aiGame.ai.life })")
    ok(r == {'hand': 1, 'gy': 2, 'lib': 9, 'life': 41}, f"the AI's Zemo draws one and discards one by itself: {r}")

    # ---------- Baron Helmut Zemo: boast ----------
    boast = "aiActivatedAbilities(bf('Baron Helmut Zemo'))[0]"
    can = f"aiCanActivate('player', bf('Baron Helmut Zemo'), {boast})"
    def gy_pick(n): pg.evaluate(f"arAskPick(aiGame.player.graveyard.find(c => c.name === {json.dumps(n)}).uid)"); pg.wait_for_timeout(150)
    def copy_pick(n): pg.evaluate(f"arAskPick(aiGame.player.exile.find(c => c.name === {json.dumps(n)}).uid)"); pg.wait_for_timeout(500)
    pg.evaluate("fresh(['Baron Helmut Zemo'], [], []); aiGame.player.graveyard = ['Night Horror', 'Dread Wail', 'Deep Gloom', 'Grey Bear', 'Murky Pact'].map(mk)")
    r = pg.evaluate(f"({{ n: aiActivatedAbilities(bf('Baron Helmut Zemo')).length, why: {can}.why, label: aiAbilityCostLabel('player', {boast}, bf('Baron Helmut Zemo')) }})")
    ok(r['n'] == 1 and 'attacked this turn' in (r['why'] or '') and r['label'].startswith('Boast'), f"boast is an ability, but only after Zemo attacked this turn: {r}")
    pg.evaluate("bf('Baron Helmut Zemo').attackTurn = aiGame.turn; aiGame.player.graveyard = ['Night Horror', 'Dread Wail', 'Grey Bear'].map(mk)")
    r = pg.evaluate(can)
    ok(not r['ok'] and 'you have 10' in r['why'], f"10 black symbols in the graveyard is not enough: {r}")
    pg.evaluate("aiGame.player.graveyard = ['Night Horror', 'Dread Wail', 'Grey Bear', 'Murky Pact', 'Deep Gloom'].map(mk)")
    ok(pg.evaluate(can + ".ok"), "16 black symbols (a hybrid {B/G} counts): it can be activated")
    pg.evaluate(f"aiActivate('player', bf('Baron Helmut Zemo'), {boast})"); pg.wait_for_timeout(300)
    ok(sorted(pg.evaluate("askNames()") or []) == ['Deep Gloom', 'Dread Wail', 'Murky Pact', 'Night Horror'], f"you pick black cards from your graveyard (the green Bear isn't offered): {pg.evaluate('askNames()')}")
    gy_pick('Night Horror'); gy_pick('Dread Wail')
    ok(not any(n.startswith('Done') for n in (pg.evaluate("askNames()") or [])), "with 10 symbols picked there is no Done button yet")
    gy_pick('Deep Gloom')
    ok((pg.evaluate("askNames()") or [''])[0] == 'Done: exile 3', f"15 symbols: Done appears: {pg.evaluate('askNames()')}")
    pg.evaluate("arAskPick('__done')"); pg.wait_for_timeout(600)
    r = pg.evaluate("({ ask: askNames(), exile: aiGame.player.exile.map(c => c.name).sort(), gy: aiGame.player.graveyard.map(c => c.name).sort() })")
    ok(r == {'ask': ['Night Horror', 'Dread Wail', 'Deep Gloom'], 'exile': ['Deep Gloom', 'Dread Wail', 'Night Horror'], 'gy': ['Grey Bear', 'Murky Pact']},
       f"the three cards are exiled and you're offered their copies to cast: {r}")
    pg.screenshot(path="out/rules8_boast.png")
    copy_pick('Dread Wail'); copy_pick('Night Horror'); copy_pick('Deep Gloom')
    r = pg.evaluate("({ ai: aiGame.ai.life, me: aiGame.player.life, ask: askNames(), horror: (h => h ? { token: !!h.tokenData, pt: aiPT(h).power + '/' + aiPT(h).toughness } : null)(bf('Night Horror')), "
                    "gy: aiGame.player.graveyard.map(c => c.name).sort(), exile: aiGame.player.exile.length, stack: aiGame.stack.length, rems: aiGame.reminders.length, mode: aiGame.mode })")
    ok(r == {'ai': 37, 'me': 44, 'ask': None, 'horror': {'token': True, 'pt': '4/4'}, 'gy': ['Grey Bear', 'Murky Pact'], 'exile': 3, 'stack': 0, 'rems': 0, 'mode': None},
       f"three free copies: the AI loses 3, you gain 4, a 4/4 Night Horror token; copies don't go to the graveyard and don't trigger connive: {r}")
    ok(not pg.evaluate(can + ".ok"), "boast works only once each turn")
    r = pg.evaluate("explains()")
    ok('Boast' in r and 'Casting a copy' in r, f"Rewind explains the boast and the copies: {r}")

    # Stop after one copy
    pg.evaluate("fresh(['Baron Helmut Zemo'], [], []); bf('Baron Helmut Zemo').attackTurn = aiGame.turn; aiGame.player.graveyard = ['Night Horror', 'Dread Wail', 'Deep Gloom'].map(mk)")
    pg.evaluate(f"aiActivate('player', bf('Baron Helmut Zemo'), {boast})"); pg.wait_for_timeout(200)
    gy_pick('Night Horror'); gy_pick('Dread Wail'); gy_pick('Deep Gloom')
    pg.evaluate("arAskPick('__done')"); pg.wait_for_timeout(500)
    copy_pick('Dread Wail')
    pg.evaluate("arAskPick(null)"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ ai: aiGame.ai.life, me: aiGame.player.life, bf: aiGame.player.battlefield.length, ask: askNames() })")
    ok(r == {'ai': 37, 'me': 40, 'bf': 1, 'ask': None}, f"Stop after one copy: only Dread Wail was cast: {r}")

    # Cancel while picking: nothing happens and boast can still be used
    pg.evaluate("fresh(['Baron Helmut Zemo'], [], []); bf('Baron Helmut Zemo').attackTurn = aiGame.turn; aiGame.player.graveyard = ['Night Horror', 'Dread Wail', 'Deep Gloom'].map(mk)")
    pg.evaluate(f"aiActivate('player', bf('Baron Helmut Zemo'), {boast})"); pg.wait_for_timeout(200)
    pg.evaluate("arAskPick(null)"); pg.wait_for_timeout(300)
    r = pg.evaluate(f"({{ gy: aiGame.player.graveyard.length, again: {can}.ok, mode: aiGame.mode }})")
    ok(r == {'gy': 3, 'again': True, 'mode': None}, f"cancelling leaves the graveyard alone and boast unused: {r}")

    # The AI boasts after it attacked (main phase 2)
    pg.evaluate("fresh([], ['Baron Helmut Zemo'], [], []); aiGame.activePlayer = 'ai'; aiGame.step = 'main2'; abf('Baron Helmut Zemo').attackTurn = aiGame.turn; "
                "aiGame.ai.graveyard = ['Night Horror', 'Dread Wail', 'Deep Gloom', 'Grey Bear'].map(mk); aiAIUseAbilities(() => {})"); pg.wait_for_timeout(800)
    r = pg.evaluate("({ me: aiGame.player.life, ai: aiGame.ai.life, horror: !!(abf('Night Horror') || {}).tokenData, exile: aiGame.ai.exile.map(c => c.name).sort(), gy: aiGame.ai.graveyard.map(c => c.name) })")
    ok(r == {'me': 37, 'ai': 44, 'horror': True, 'exile': ['Deep Gloom', 'Dread Wail', 'Night Horror'], 'gy': ['Grey Bear']}, f"the AI boasts and casts all three copies: {r}")

    # ---------- Card support check ----------
    cov = pg.evaluate("aiCoverCard({ name: 'Minion of the Mighty' })")
    ok(cov['status'] == 'auto', f"support check: Minion of the Mighty is fully automatic: {[(l['status'], l['what']) for l in cov['lines'] if l['status'] != 'auto']}")
    cov = pg.evaluate("aiCoverCard({ name: 'Baron Helmut Zemo' })")
    ok(cov['status'] == 'auto', f"support check: Baron Helmut Zemo is fully automatic: {[(l['status'], l['what']) for l in cov['lines'] if l['status'] != 'auto']}")
    b.close()
print("errors", errs)
if errs: print("FAIL page errors: " + "; ".join(errs[:3]))
print(f"{len(bad)} failed")
