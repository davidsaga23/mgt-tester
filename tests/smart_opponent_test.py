"""Smart opponent (mocked server): the game follows Claude's legal choices, drops illegal ones, falls back to the classic AI on errors."""
from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad, calls = [], [], []
MODE = {'fail': False}
def handle(route):
    body = json.loads(route.request.post_data or '{}'); calls.append(body)
    if MODE['fail']:
        route.fulfill(status=502, content_type='application/json', body=json.dumps({"ok": False, "error": "Anthropic API error"})); return
    k = body.get('kind'); opts = body.get('options')
    if k == 'main':
        names = [o.get('card', {}).get('name') for o in opts]
        choice = next((o['id'] for o in opts if o.get('card', {}).get('name') == 'Cheap Bear'), 'pass')
        r = {"choice": choice, "ids": [], "pairs": [], "why": "Develop the cheap creature first and keep mana open."}
    elif k == 'attack':
        r = {"choice": "", "ids": [opts[-1]['id'], 'a99'], "pairs": [], "why": "Only the last one attacks safely."}
    else:
        r = {"choice": "", "ids": [], "pairs": [{"blocker": opts['possibleBlockers'][-1]['id'], "attacker": opts['attackers'][0]['id']}, {"blocker": "b77", "attacker": "x0"}], "why": "Block with the big one."}
    route.fulfill(status=200, content_type='application/json', body=json.dumps({"ok": True, **r}))
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_context(viewport={"width": 1280, "height": 900}, service_workers="block").new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/ai_opponent.php*", handle)
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("""() => { localStorage.setItem('mtg_ai_level', 'smart'); auth = { token: 't', user: { id: 1 } };
      const C = (name, cost, cmc, p, t) => cacheCard({ name, type_line: 'Creature — Bear', mana_cost: cost, cmc, power: p, toughness: t, oracle_text: '', colors: ['G'], keywords: [], color_identity: ['G'], _t: Date.now() });
      C('Cheap Bear', '{1}', 1, '2', '2'); C('Huge Bear', '{4}', 4, '5', '5'); C('Mid Bear', '{2}', 2, '3', '3');
      cacheCard({ name: 'Wastes', type_line: 'Basic Land', mana_cost: '', cmc: 0, oracle_text: '({T}: Add {C}.)', produced_mana: ['C'], colors: [], keywords: [], color_identity: [], _t: Date.now() }); }""")
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    mk = "n => ({ name: n, uid: uid(), tapped: false, counters: 0 })"
    # 1. main phase: Claude prefers Cheap Bear over Huge Bear (classic would cast Huge first)
    pg.evaluate(f"""() => {{ const A = aiGame.ai, mk = {mk}; A.battlefield = [mk('Wastes'), mk('Wastes'), mk('Wastes'), mk('Wastes')]; A.hand = [mk('Huge Bear'), mk('Cheap Bear')]; A.commandZone = []; A.graveyard = []; A.pool = aiEmptyPool(); aiGame.activePlayer = 'ai'; aiGame.step = 'main1'; aiGame.player.hand = []; }}""")
    pg.evaluate("new Promise(ok => aiCastLoop(ok))"); pg.wait_for_timeout(800)
    m = pg.evaluate("({ bf: aiGame.ai.battlefield.filter(aiIsCreature).map(c => c.name), hand: aiGame.ai.hand.map(c => c.name), say: aiGame.aiSay && aiGame.aiSay.text })")
    print("main", m)
    if m['bf'] != ['Cheap Bear'] or m['hand'] != ['Huge Bear']: bad.append('did not follow Claude: cast Cheap Bear then pass')
    # 2. attack: only the last eligible attacker, unknown id ignored
    pg.evaluate(f"""() => {{ const A = aiGame.ai, mk = {mk}; A.battlefield = [mk('Mid Bear'), mk('Huge Bear')]; aiGame.player.battlefield = []; aiGame.turn = 5; A.battlefield.forEach(c => c.summonSick = false); }}""")
    pg.evaluate("aiAICombat()"); pg.wait_for_timeout(800)
    a = pg.evaluate("({ life: aiGame.player.life })")
    print("attack", a)
    if a['life'] != 40 - 5: bad.append('attack did not follow Claude (only Huge Bear should hit for 5)')
    # 3. blocks: player attacks with Mid Bear, Claude blocks with the last blocker; bogus pair dropped
    pg.evaluate(f"""() => {{ const A = aiGame.ai, P = aiGame.player, mk = {mk}; A.battlefield = [mk('Cheap Bear'), mk('Huge Bear')]; P.battlefield = [mk('Mid Bear')]; P.battlefield[0].summonSick = false; A.hand = []; aiGame.activePlayer = 'player'; aiGame.mode = 'attack'; aiGame.attackSel = [P.battlefield[0].uid]; aiGame.over = null; }}""")
    pg.evaluate("aiConfirmAttack()"); pg.wait_for_timeout(900)
    bl = pg.evaluate("({ pl: aiGame.player.battlefield.map(c => c.name), ai: aiGame.ai.battlefield.map(c => c.name), log: aiGame.log.slice(-6).map(l => l.msg) })")
    print("block", bl)
    if 'Mid Bear' in bl['pl'] or 'Huge Bear' not in bl['ai'] or 'Cheap Bear' not in bl['ai']: bad.append('blocks did not follow Claude (Huge Bear should block and kill Mid Bear)')
    # 4. server failure: falls back to classic, pauses after 2 failures
    MODE['fail'] = True
    pg.evaluate(f"""() => {{ const A = aiGame.ai, mk = {mk}; A.battlefield = [mk('Wastes'), mk('Wastes'), mk('Wastes'), mk('Wastes')]; A.hand = [mk('Cheap Bear'), mk('Huge Bear')]; A.pool = aiEmptyPool(); aiGame.activePlayer = 'ai'; aiGame.step = 'main1'; aiGame.mode = null; }}""")
    pg.evaluate("new Promise(ok => aiCastLoop(ok))"); pg.wait_for_timeout(1500)
    f = pg.evaluate("({ bf: aiGame.ai.battlefield.filter(aiIsCreature).map(c => c.name), off: !!aiGame.smartOff })")
    print("fallback", f)
    if 'Huge Bear' not in f['bf']: bad.append('classic AI did not take over after a server error')
    print("calls", [c.get('kind') for c in calls])
    if any('hand' in c.get('state', {}).get('opponent', {}) for c in calls): bad.append("the player's hand leaked to Claude")
    if bad: print("FAIL " + "; ".join(bad))
    b.close()
print("errors", errs)
