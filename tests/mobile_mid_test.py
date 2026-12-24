"""Phone: with the AI's reason, the opponent's-turn tray and a trigger all showing, the trigger's buttons stay on screen above the action row and can be tapped."""
from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_context(viewport={"width": 393, "height": 852}, device_scale_factor=2, is_mobile=True, has_touch=True).new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("document.documentElement.style.setProperty('--sat','59px'); document.documentElement.style.setProperty('--sab','34px')")
    pg.evaluate("activateTab('draw'); aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    pg.evaluate("""() => { const P = aiGame.player; const c = P.library.find(x => !aiIsLand(x)); 
      aiGame.aiSay = { text: 'Hydra Broodmaster uses all 6 mana, gives you a big 7/7 blocker to protect your 15 life, and can make a swarm of Hydra tokens later.', t: Date.now() };
      aiGame.aiPlays = [{ name: c.name, token: false, note: 'Cast for {2}' }, { name: c.name, token: false, note: 'Cast for {4}{G}{G}' }]; aiGame.playsSeen = false;
      aiGame.reminders = [{ label: 'Upkeep', name: c.name, text: 'if you have four or more creature cards in your graveyard, you may return target creature card from your graveyard to your hand.', actions: [], src: c, ctx: {} }];
      aiRender(); }""")
    pg.wait_for_timeout(500)
    pg.screenshot(path="out/mobile_mid.png")
    r = pg.evaluate("""(() => { const btn = [...document.querySelectorAll('.ar-trig-row .ar-trigger-btns button')].pop(); 
      btn.scrollIntoView({ block: 'nearest' }); const b = btn.getBoundingClientRect(); const act = document.querySelector('#arena .ar-actions').getBoundingClientRect();
      const hit = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2);
      return { btnBottom: Math.round(b.bottom), actTop: Math.round(act.top), tappable: hit === btn || btn.contains(hit) }; })()""")
    print("trigger buttons", r)
    if r['btnBottom'] > r['actTop'] + 1 or not r['tappable']: bad.append('trigger buttons hidden behind the hand or action row')
    if bad: print("FAIL " + "; ".join(bad))
    b.close()
print("errors", errs)
