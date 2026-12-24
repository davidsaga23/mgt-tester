"""Trigger carousel: several waiting triggers, you pick the order, the rest are re-read against the new board.
Automation badges show on cards that need hand work."""
from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("""() => {
      const C = (name, type, text, p, t) => cacheCard({ name, type_line: type, mana_cost: '{1}{B}', cmc: 2, power: p, toughness: t, oracle_text: text, colors: ['B'], keywords: [], color_identity: ['B'], _t: Date.now() });
      C('Grave Herald', 'Creature — Zombie', 'When this creature enters, create a 2/2 black Zombie creature token.', '2', '2');
      C('Horde Scholar', 'Creature — Zombie', 'When this creature enters, if you control three or more Zombies, draw a card.', '1', '1');
      C('Rot Engine', 'Artifact', 'You may look at the top card of your library any time.', null, null);  // activated abilities are automatic now, so the by-hand example is a rule the engine doesn't read
      C('Plain Ghoul', 'Creature — Zombie', '', '2', '2');
    }""")
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    pg.evaluate("""() => { const P = aiGame.player, mk = n => ({ name: n, uid: uid(), tapped: false, counters: 0 });
      P.battlefield = [mk('Plain Ghoul'), mk('Rot Engine')]; aiGame.reminders = [];
      aiEnterBattlefield('player', mk('Horde Scholar'));   // only 2 Zombies: must not trigger
      window._t1 = aiGame.reminders.length;
      P.battlefield.push(mk('Plain Ghoul'));
      aiEnterBattlefield('player', mk('Horde Scholar'));   // 4 Zombies: triggers
      aiEnterBattlefield('player', mk('Grave Herald'));
      aiRender(); }""")
    print("intervening if at trigger time:", pg.evaluate("window._t1"))
    if pg.evaluate("window._t1") != 0: bad.append('Horde Scholar triggered with only two Zombies')
    pg.wait_for_timeout(400)
    cards = pg.evaluate("[...document.querySelectorAll('.ar-trig-row .ar-trigger')].map(e => e.querySelector('.ar-trig-top span').textContent + ' | ' + e.querySelector('em').textContent)")
    print("carousel", cards)
    pg.screenshot(path="out/carousel_before.png")
    if len(cards) != 2: bad.append('expected two triggers in the carousel')
    # resolve Grave Herald first (a token arrives), then destroy two Zombies: Horde Scholar's condition must flip
    idx = [i for i, c in enumerate(cards) if c.startswith('Grave Herald')][0]
    pg.evaluate(f"aiApplyReminder({idx})"); pg.wait_for_timeout(300)
    pg.evaluate("""() => { const P = aiGame.player; const zs = P.battlefield.filter(c => /zombie/i.test(c.tokenData ? 'zombie' : (cachedCard(c.name)||{}).type_line || '')).filter(c => c.name !== 'Horde Scholar');
      zs.forEach(c => { aiRemove(P.battlefield, c); if (!c.tokenData) P.graveyard.push(c); }); const hs = P.battlefield.find(c => c.name === 'Horde Scholar'); aiRemove(P.battlefield, hs); P.graveyard.push(hs); aiRender(); }"""); pg.wait_for_timeout(300)
    after = pg.evaluate("[...document.querySelectorAll('.ar-trig-row .ar-trigger')].map(e => e.querySelector('.ar-trig-top span').textContent + ' | ' + e.querySelector('em').textContent + ' | ' + e.querySelector('.ar-trig-will').textContent)")
    print("after board changed", after)
    if not after or 'Condition not met' not in after[0]: bad.append('Horde Scholar did not re-check its condition against the new board')
    hand0 = pg.evaluate("aiGame.player.hand.length"); pg.evaluate("aiApplyReminder(0)"); pg.wait_for_timeout(300)
    if pg.evaluate("aiGame.player.hand.length") != hand0: bad.append('Horde Scholar drew although its condition was false')
    badges = pg.evaluate("[...document.querySelectorAll('#arena .ar-bf .ar-card')].map(e => (e.dataset.cardName || 'token') + ':' + (e.querySelector('.ar-auto')?.textContent || '-'))")
    print("badges", badges)
    if not any(b.startswith('Rot Engine:✋') or b.startswith('Rot Engine:◐') for b in badges): bad.append('Rot Engine should show a by-hand badge')
    if any(b.startswith('Plain Ghoul:') and not b.endswith('-') for b in badges): bad.append('a card with no text should have no badge')
    pg.click("#arena .ar-card[data-card-name='Rot Engine'] .ar-auto"); pg.wait_for_timeout(300)
    if not pg.query_selector("#arAutoPop"): bad.append('badge did not open its explanation')
    pg.screenshot(path="out/carousel_badge.png")
    if bad: print("FAIL " + "; ".join(bad))
    b.close()
print("errors", errs)
