"""Casting animation (Dec 28): the card dissolves from the hand, the summoning circle swells (violet for you, red for
the AI), the card rises out of it and lands on its spot; nothing stays hidden or stuck."""
from playwright.sync_api import sync_playwright
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_context(viewport={"width": 1280, "height": 800}, service_workers='block').new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("""() => { cacheCard({ name: 'Grey Bear', type_line: 'Creature — Bear', mana_cost: '{1}{G}', cmc: 2, power: '2', toughness: '2', oracle_text: '', colors: ['G'], keywords: [], color_identity: ['G'] });
      cacheCard({ name: 'Forest', type_line: 'Basic Land — Forest', mana_cost: '', cmc: 0, oracle_text: '({T}: Add {G}.)', colors: [], keywords: [], color_identity: ['G'], produced_mana: ['G'] }); }""")
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(500)
    pg.evaluate("""() => { const mk = n => ({ name: n, uid: uid(), tapped: false, counters: 0, minus: 0, other: {} }); const P = aiGame.player;
      P.battlefield = [mk('Forest'), mk('Forest')]; P.hand = [mk('Grey Bear'), ...P.hand.slice(0, 3)]; P.identity = ['G']; aiRender(); }""")
    pg.wait_for_timeout(600)
    pg.evaluate("aiPlayerPlayCard(aiGame.player.hand.find(c => c.name === 'Grey Bear').uid)"); pg.wait_for_timeout(120)
    r = pg.evaluate("({ cls: document.getElementById('arena').className, ghost: document.querySelectorAll('#arFxLayer .ar-cast-ghost').length, card: document.querySelectorAll('#arFxLayer .ar-cast-card.you').length })")
    ok('cast-player' in r['cls'] and r['ghost'] == 1 and r['card'] == 1, f"your cast: the hand card dissolves, the circle swells violet, the card rises: {r}")
    pg.wait_for_timeout(2200)
    r = pg.evaluate("({ fx: document.querySelectorAll('#arFxLayer .ar-cast-card, #arFxLayer .ar-cast-ghost').length, hidden: [...document.querySelectorAll('.arena .ar-card')].filter(e => e.style.visibility === 'hidden').length, bear: !!aiGame.player.battlefield.find(c => c.name === 'Grey Bear'), cls: document.getElementById('arena').className })")
    ok(r == {'fx': 0, 'hidden': 0, 'bear': True, 'cls': 'arena'}, f"then it lands: nothing left over, the Bear is shown on the board: {r}")
    pg.evaluate("""() => { const c = { name: 'Grey Bear', uid: uid(), tapped: false, counters: 0, minus: 0, other: {} }; aiGame.ai.hand.push(c); aiCastSpell('ai', c, 'hand', { free: true }); aiRender(); }"""); pg.wait_for_timeout(120)
    r = pg.evaluate("({ cls: document.getElementById('arena').className, card: document.querySelectorAll('#arFxLayer .ar-cast-card.ai').length })")
    ok('cast-ai' in r['cls'] and r['card'] == 1, f"the AI's cast swells the circle red: {r}")
    pg.wait_for_timeout(2500)
    # casting your commander: the bigger version, with shockwave rings and a banner naming it
    pg.evaluate("aiGame.player.battlefield = Array.from({ length: 6 }, () => ({ name: 'Swamp', uid: uid(), tapped: false, counters: 0, minus: 0, other: {} })); aiGame.player.identity = ['B']; aiGame.stack = []; aiGame.mode = null; aiRender()"); pg.wait_for_timeout(300)
    pg.evaluate("aiPlayerCastCommander(aiGame.player.commandZone[0].uid)"); pg.wait_for_timeout(700)
    r = pg.evaluate("({ cls: document.getElementById('arena').className, rings: document.querySelectorAll('#arFxLayer .ar-cast-ring').length, banner: document.querySelector('#arFxLayer .ar-cast-banner')?.textContent || '', cmd: !!document.querySelector('#arFxLayer .ar-cast-card.cmd') })")
    ok('cast-cmd' in r['cls'] and r['rings'] == 3 and r['banner'].startswith('Your commander') and r['cmd'], f"casting your commander plays the bigger animation: {r}")
    pg.wait_for_timeout(4500)
    ok(pg.evaluate("document.querySelectorAll('#arFxLayer > *').length === 0 && !arCast.busy"), "and cleans up after itself")
    pg.evaluate("aiEndGame()"); pg.wait_for_timeout(100)
    ok(pg.evaluate("document.querySelectorAll('#arFxLayer > *').length === 0 && !arCast.busy"), "leaving the match clears a cast in progress")
    b.close()
print("errors", errs)
if errs: print("FAIL page errors: " + "; ".join(errs[:3]))
