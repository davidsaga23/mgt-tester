from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
JS = r"""
() => {
  const C = (name, type, cost, p, t, text, kw) => cacheCard({name, type_line:type, mana_cost:cost, cmc:4, power:p, toughness:t, oracle_text:text, colors:['B'], keywords:kw||[], color_identity:['B'], _t:Date.now()});
  C('Siegfried, Famed Swordsman','Legendary Creature — Human Warrior Rogue','{3}{B}','2','2','Menace\nWhen Siegfried enters, mill three cards. Then put X +1/+1 counters on Siegfried, where X is twice the number of creature cards in your graveyard.',['Menace']);
  C('Grave Bear','Creature — Zombie Bear','{1}{B}','2','2','');
  C('Swamp','Basic Land — Swamp',' ',null,null,'({T}: Add {B}.)');
  const out = {}; const P = aiGame.player; const mk = n => ({name:n, uid:uid(), tapped:false, counters:0});
  P.graveyard = [mk('Grave Bear')];                                  // 1 creature already there
  P.library = [mk('Grave Bear'), mk('Swamp'), mk('Grave Bear'), mk('Swamp'), ...P.library];  // mill hits 2 more creatures
  aiGame.reminders = [];
  const sieg = mk('Siegfried, Famed Swordsman');
  aiEnterBattlefield('player', sieg);
  out.reminder = aiGame.reminders.map(r => r.name + ': ' + r.actions.map(a=>a.desc).join(' | '));
  aiApplyReminder(0);
  out.after = {graveyard: P.graveyard.map(c=>c.name), counters: sieg.counters, pt: aiPT(sieg), menace: aiHasKw(sieg,'menace')};
  // AI version resolves on its own
  const A = aiGame.ai; A.graveyard = []; A.library = [mk('Grave Bear'), mk('Grave Bear'), mk('Swamp'), ...A.library];
  const s2 = mk('Siegfried, Famed Swordsman'); aiEnterBattlefield('ai', s2);
  out.ai = {counters: s2.counters, gy: A.graveyard.length};
  // manual mill
  const n0 = P.graveyard.length; arMill('player', 2); out.manualMill = P.graveyard.length - n0;
  return out;
}
"""
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"])
    pg=b.new_page(viewport={"width":1440,"height":900})
    errs=[]; pg.on("pageerror",lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1200)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()")
    print(json.dumps(pg.evaluate(JS),indent=1)); print("errors",errs)
    pg.evaluate("arLibrarySheet('player')"); pg.wait_for_timeout(300); pg.screenshot(path="out/library_sheet.png")
    b.close()
