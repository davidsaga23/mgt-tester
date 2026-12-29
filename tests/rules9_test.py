"""Ninth batch of reported cards (nightly run of 2026-12-29): Orb of Dragonkind (collection scan, issue 3).
Builds two general pieces: mana abilities that cost mana themselves ("{1}, {T}: Add ...", Signets too), with
"two mana in any combination of colors", and mana with a spending limit ("Spend this mana only to cast Dragon spells or
activate abilities of Dragons"), which the pool keeps apart and only spends on what it allows."""
from playwright.sync_api import sync_playwright
import json, os
exec(open('game_test.py').read().split('errors, results')[0])
PORT = os.environ.get('MTG_PORT', '8787')
errs, bad = [], []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)

ORB = "{1}, {T}: Add two mana in any combination of colors. Spend this mana only to cast Dragon spells or activate abilities of Dragons.\n{R}, {T}, Sacrifice this artifact: Look at the top seven cards of your library. You may reveal a Dragon card from among them and put it into your hand. Put the rest on the bottom of your library in a random order."
CARDS = r"""() => {
  const C = (name, type, cost, p, t, text, colors, kw) => cacheCard({ name, type_line: type, mana_cost: cost, cmc: 3, power: p, toughness: t, oracle_text: text, colors: colors || ['R'], keywords: kw || [], color_identity: colors || ['R'], _t: Date.now() });
  C('Mountain', 'Basic Land — Mountain', '', null, null, '({T}: Add {R}.)', []);
  C('Island', 'Basic Land — Island', '', null, null, '({T}: Add {U}.)', []);
  C('Swamp', 'Basic Land — Swamp', '', null, null, '({T}: Add {B}.)', []);
  C('Orb of Dragonkind', 'Artifact', '{2}{R}', null, null, ORB_TEXT, ['R']);
  C('Dimir Signet', 'Artifact', '{2}', null, null, '{1}, {T}: Add {U}{B}. ({U}{B} means one blue mana and one black mana.)', []);
  C('Young Dragon', 'Creature — Dragon', '{3}{R}{R}', '4', '4', 'Flying', ['R'], ['Flying']);
  C('Dragon Whelpling', 'Creature — Dragon', '{R}{R}', '2', '2', 'Flying', ['R'], ['Flying']);
  C('Ember Drake', 'Creature — Dragon', '{2}{R}', '2', '2', 'Flying\n{R}: This creature gets +1/+0 until end of turn.', ['R'], ['Flying']);
  C('Ogre Bully', 'Creature — Ogre', '{2}{R}', '3', '3', '{R}: This creature gets +1/+0 until end of turn.', ['R']);
  C('Big Ogre', 'Creature — Ogre', '{4}{R}', '5', '5', '', ['R']);
  C('Red Sip', 'Instant', '{R}', null, null, 'You gain 1 life.', ['R']);
  C('Night Spy', 'Creature — Human Rogue', '{U}{B}', '2', '1', '', ['U', 'B']);
}""".replace('ORB_TEXT', json.dumps(ORB))
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: d.accept(d.default_value))
    pg.goto(f"http://localhost:{PORT}/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate(CARDS)
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    pg.evaluate("""() => { window.mk = n => ({ name: n, uid: uid(), tapped: false, counters: 0, minus: 0, other: {} });
      window.fresh = (mine, theirs, hand, aiHand) => { const P = aiGame.player, A = aiGame.ai;
        P.battlefield = (mine || []).map(mk); A.battlefield = (theirs || []).map(mk); P.graveyard = []; A.graveyard = []; P.exile = []; A.exile = []; aiGame.stack = [];
        P.hand = (hand || []).map(mk); A.hand = (aiHand || []).map(mk); P.life = 40; A.life = 40; P.pool = aiEmptyPool(); A.pool = aiEmptyPool(); P.rpool = []; A.rpool = [];
        P.library = Array.from({ length: 10 }, () => mk('Swamp')); A.library = Array.from({ length: 10 }, () => mk('Swamp'));
        [...P.battlefield, ...A.battlefield].forEach(c => { c.summonSick = false; });
        aiGame.reminders = []; aiGame.mode = null; aiGame.step = 'main1'; aiGame.activePlayer = 'player'; aiGame.choosing = null; aiGame.targeting = null; aiGame.optionalAsk = null; aiGame.modalAsk = null; aiGame.log = []; aiGame.lastCombat = null; aiGame.inCombat = false; aiRender(); };
      window.bf = n => aiGame.player.battlefield.find(c => c.name === n);
      window.abf = n => aiGame.ai.battlefield.find(c => c.name === n);
      window.hand = n => aiGame.player.hand.find(c => c.name === n);
      window.can = (n, side) => { side = side || 'player'; const c = aiGame[side].hand.find(x => x.name === n); return aiPlanPayment(side, aiCostOf(c), 0, 0, c).ok; };
      window.logHas = re => aiGame.log.some(l => new RegExp(re).test(typeof l === 'string' ? l : (l.text || l.msg || JSON.stringify(l)))); }""")

    # ---------- Reading the card ----------
    r = pg.evaluate("(() => { const ab = aiCostedManaAbilities(mk('Orb of Dragonkind')); return ab.map(a => ({ cost: aiCostText(a.mana, 0, 0), n: a.opts.length, mixed: a.opts.some(o => o.join('') === 'UR'), only: a.only && [a.only.cast, a.only.abil] })); })()")
    ok(r == [{'cost': '{1}', 'n': 15, 'mixed': True, 'only': ['dragon', 'dragon']}], f"Orb: one mana ability costing {{1}}, 15 ways to make two coloured mana (mixed too), only for Dragons: {r}")
    r = pg.evaluate("aiManaOptions(mk('Orb of Dragonkind'), 'player').length")
    ok(r == 0, f"Orb doesn't tap for free mana like a land: {r}")
    r = pg.evaluate("aiCoverCard({ name: 'Orb of Dragonkind', uid: 'cov' })")
    ok(r.get('status') == 'auto', f"Card support check: Orb of Dragonkind is fully automatic now: {r.get('status')} {[l.get('status') for l in r.get('lines', [])] if isinstance(r.get('lines'), list) else ''}")
    r = pg.evaluate("aiCoverCard({ name: 'Dimir Signet', uid: 'cov' }).status")
    ok(r == 'auto', f"Card support check: Dimir Signet is automatic: {r}")

    # ---------- Paying for spells ----------
    # Orb + 4 Mountains: a 5 mana Dragon is castable (one Mountain pays the Orb, the Orb makes two), a 5 mana Ogre is not
    pg.evaluate("fresh(['Orb of Dragonkind', 'Mountain', 'Mountain', 'Mountain', 'Mountain'], [], ['Young Dragon', 'Big Ogre'])")
    r = pg.evaluate("({ dragon: can('Young Dragon'), ogre: can('Big Ogre') })")
    ok(r == {'dragon': True, 'ogre': False}, f"Orb's mana helps cast a Dragon but not an Ogre: {r}")
    pg.evaluate("aiPlayerPlayCard(hand('Young Dragon').uid)"); pg.wait_for_timeout(500)
    r = pg.evaluate("({ dragon: !!bf('Young Dragon'), tapped: aiGame.player.battlefield.filter(c => c.tapped).length, orb: bf('Orb of Dragonkind').tapped, pool: aiPoolTotal(aiGame.player.pool), rpool: aiGame.player.rpool.length })")
    ok(r == {'dragon': True, 'tapped': 5, 'orb': True, 'pool': 0, 'rpool': 0}, f"casting Young Dragon taps the Orb and all four Mountains, nothing left over: {r}")

    # By hand: pay {1} with a Mountain, choose {R}{R}. That mana can't pay for an instant or an Ogre's ability, but pays for a Dragon
    pg.evaluate("fresh(['Orb of Dragonkind', 'Mountain', 'Ember Drake', 'Ogre Bully'], [], ['Red Sip', 'Dragon Whelpling'])")
    pg.evaluate("(() => { const o = bf('Orb of Dragonkind'), ab = aiCostedManaAbilities(o)[0]; aiPlayerManaAbility(o.uid, 0, ab.opts.findIndex(x => x.join('') === 'RR')); })()"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ rpool: aiGame.player.rpool.map(e => e.k).join(''), pool: aiPoolTotal(aiGame.player.pool), mtn: bf('Mountain').tapped, orb: bf('Orb of Dragonkind').tapped, shown: document.querySelectorAll('.pool-only').length })")
    ok(r == {'rpool': 'RR', 'pool': 0, 'mtn': True, 'orb': True, 'shown': 2}, f"using the Orb by hand: the Mountain pays {{1}}, {{R}}{{R}} goes into the pool marked as Dragon-only: {r}")
    r = pg.evaluate("({ sip: can('Red Sip'), whelp: can('Dragon Whelpling'), drake: aiCanActivate('player', bf('Ember Drake'), aiActivatedAbilities(bf('Ember Drake'))[0]).ok, ogre: aiCanActivate('player', bf('Ogre Bully'), aiActivatedAbilities(bf('Ogre Bully'))[0]).ok })")
    ok(r == {'sip': False, 'whelp': True, 'drake': True, 'ogre': False}, f"Dragon-only mana: not for an instant or an Ogre's ability, yes for a Dragon spell and a Dragon's ability: {r}")
    pg.evaluate("aiPlayerPlayCard(hand('Dragon Whelpling').uid)"); pg.wait_for_timeout(500)
    r = pg.evaluate("({ whelp: !!bf('Dragon Whelpling'), rpool: aiGame.player.rpool.length })")
    ok(r == {'whelp': True, 'rpool': 0}, f"Dragon Whelpling is cast with the Orb's {{R}}{{R}}: {r}")
    ok(pg.evaluate("rvExplain(aiGame.log.map(l => l.msg).find(m => /tapped Orb of Dragonkind/.test(m)), 0)[0]") == 'Making mana', "learning mode explains the Orb's log line as making mana")

    # Unspent Dragon-only mana empties at the end of the step
    pg.evaluate("fresh(['Orb of Dragonkind', 'Mountain']); aiPlayerManaAbility(bf('Orb of Dragonkind').uid, 0, 0); aiEmptyPoolStep('player')")
    r = pg.evaluate("aiGame.player.rpool.length")
    ok(r == 0, f"unspent Dragon-only mana empties as the step ends: {r}")

    # Not enough to pay the Orb's own {1}: nothing happens
    pg.evaluate("fresh(['Orb of Dragonkind']); aiPlayerManaAbility(bf('Orb of Dragonkind').uid, 0, 0)")
    r = pg.evaluate("({ orb: bf('Orb of Dragonkind').tapped, rpool: aiGame.player.rpool.length })")
    ok(r == {'orb': False, 'rpool': 0}, f"with no mana to pay {{1}}, the Orb stays untapped: {r}")

    # Clicking the Orb: the menu shows the mana ability; choosing it opens the colour picker with 15 choices
    pg.evaluate("fresh(['Orb of Dragonkind', 'Mountain']); aiPlayerTap(bf('Orb of Dragonkind').uid)"); pg.wait_for_timeout(200)
    r = pg.evaluate("[...document.querySelectorAll('#aiManaChooser .ai-ab-opt')].map(b => b.textContent.replace(/\\s+/g, ' ').trim().slice(0, 40))")
    ok(len(r) == 2 and 'two mana' in r[0].lower(), f"clicking the Orb lists its mana ability and its sacrifice ability: {r}")
    pg.evaluate("document.querySelector('#aiManaChooser .ai-ab-opt').click()"); pg.wait_for_timeout(200)
    r = pg.evaluate("document.querySelectorAll('#aiManaChooser .ai-mana-opts button').length")
    ok(r == 15, f"the colour picker offers 15 combinations: {r}")
    pg.evaluate("document.querySelectorAll('#aiManaChooser .ai-mana-opts button')[1].click()"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ rpool: aiGame.player.rpool.map(e => e.k).join(''), open: !!document.getElementById('aiManaChooser') })")
    ok(r == {'rpool': 'WU', 'open': False}, f"picking {{W}}{{U}} adds it as Dragon-only mana: {r}")

    # ---------- The sacrifice ability: find a Dragon in the top seven ----------
    pg.evaluate("""fresh(['Orb of Dragonkind', 'Mountain'], [], []); const L = aiGame.player.library; L.splice(0, 0, mk('Big Ogre'), mk('Young Dragon'), mk('Red Sip'));
      window._lib = L.length; const o = bf('Orb of Dragonkind'); window._ab = aiActivatedAbilities(o).find(a => a.sacSelf); aiActivate('player', o, window._ab)"""); pg.wait_for_timeout(500)
    pg.evaluate("aiStackSettle && aiStackSettle()"); pg.wait_for_timeout(400)
    if pg.evaluate("arAskOpen()"):
        names = pg.evaluate("(arAskOpts.options || []).map(o => o.label)")
        ok('Young Dragon' in names and 'Big Ogre' not in names, f"the choice offers only the Dragon among the top seven: {names}")
        pg.evaluate("arAskPick((arAskOpts.options.find(o => o.label === 'Young Dragon') || {}).value)"); pg.wait_for_timeout(300)
    if pg.evaluate("aiGame.mode === 'choose'"):
        pg.evaluate("(() => { const ch = aiGame.choosing; const c = (ch.rest || []).concat(aiGame.player.library).find(x => x.name === 'Young Dragon'); })()")
    r = pg.evaluate("({ hand: aiGame.player.hand.map(c => c.name), orb: !!bf('Orb of Dragonkind'), gy: aiGame.player.graveyard.map(c => c.name), lib: aiGame.player.library.length, ogreBottom: aiGame.player.library.slice(-7).some(c => c.name === 'Big Ogre') })")
    ok(r['hand'] == ['Young Dragon'] and not r['orb'] and 'Orb of Dragonkind' in r['gy'] and r['lib'] == 12 and r['ogreBottom'], f"sacrificing the Orb puts the Dragon into your hand, the rest go to the bottom: {r}")

    # ---------- Signets ----------
    pg.evaluate("fresh(['Dimir Signet', 'Island'], [], ['Night Spy'])")
    r = pg.evaluate("({ can: can('Night Spy'), avail: aiAvailableMana('player') })")
    ok(r == {'can': True, 'avail': 2}, f"Dimir Signet + Island: {{U}}{{B}} is payable (Island pays the Signet's {{1}}), 2 mana available: {r}")
    pg.evaluate("aiPlayerPlayCard(hand('Night Spy').uid)"); pg.wait_for_timeout(500)
    r = pg.evaluate("({ spy: !!bf('Night Spy'), signet: bf('Dimir Signet').tapped, island: bf('Island').tapped, pool: aiPoolTotal(aiGame.player.pool) })")
    ok(r == {'spy': True, 'signet': True, 'island': True, 'pool': 0}, f"Night Spy is cast using the Signet: {r}")
    pg.evaluate("fresh(['Dimir Signet', 'Island']); aiPlayerTap(bf('Dimir Signet').uid)"); pg.wait_for_timeout(200)
    pg.evaluate("document.querySelector('#aiManaChooser .ai-ab-opt').click()"); pg.wait_for_timeout(200)
    r = pg.evaluate("({ U: aiGame.player.pool.U, B: aiGame.player.pool.B, island: bf('Island').tapped, signet: bf('Dimir Signet').tapped })")
    ok(r == {'U': 1, 'B': 1, 'island': True, 'signet': True}, f"clicking the Signet: the Island pays {{1}}, {{U}}{{B}} goes into the pool: {r}")

    # ---------- The AI uses the Orb for its Dragons ----------
    pg.evaluate("fresh([], ['Orb of Dragonkind', 'Mountain', 'Mountain', 'Mountain', 'Mountain'], [], ['Young Dragon', 'Big Ogre']); aiGame.activePlayer = 'ai'")
    r = pg.evaluate("({ dragon: can('Young Dragon', 'ai'), ogre: can('Big Ogre', 'ai') })")
    ok(r == {'dragon': True, 'ogre': False}, f"the AI can pay for its Dragon with the Orb, not for its Ogre: {r}")
    pg.evaluate("aiCastSpell('ai', aiGame.ai.hand.find(c => c.name === 'Young Dragon'), 'hand'); aiStackSettle && aiStackSettle()"); pg.wait_for_timeout(800)
    r = pg.evaluate("({ dragon: !!abf('Young Dragon') || aiGame.stack.some(s => s.card && s.card.name === 'Young Dragon'), orb: abf('Orb of Dragonkind').tapped })")
    ok(r == {'dragon': True, 'orb': True}, f"the AI casts Young Dragon using the Orb: {r}")

    b.close()
print("errors", errs)
if bad or errs: print(f"FAIL {len(bad)} check(s), {len(errs)} page error(s)")
