from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
JS = r"""
() => {
  const C = (name, type, cost, p, t, text) => cacheCard({name, type_line:type, mana_cost:cost, cmc:3, power:p, toughness:t, oracle_text:text, colors:['B'], keywords:[], color_identity:['B'], _t:Date.now()});
  C('Endless Ranks of the Dead','Enchantment','{2}{B}{B}',null,null,'At the beginning of your upkeep, create X 2/2 black Zombie creature tokens, where X is half the number of Zombies you control, rounded down.');
  C('Diregraf Colossus','Creature — Zombie Giant','{2}{B}','2','2','Diregraf Colossus enters with a +1/+1 counter on it for each Zombie card in your graveyard.\nWhenever you cast a Zombie spell, create a tapped 2/2 black Zombie creature token.');
  C('Butler Test','Creature — Zombie Spirit','{2}{B}{B}','3','3','At the beginning of your upkeep, you draw X cards and you lose X life, where X is the number of Zombies you control.');
  C('Vengeful Dead','Creature — Zombie','{3}{B}','3','2','Whenever this creature or another Zombie dies, each opponent loses 1 life.');
  C('Ghoulcaller Gisa','Legendary Creature — Human Wizard','{3}{B}{B}','3','4','{B}, {T}, Sacrifice another creature: Create X 2/2 black Zombie creature tokens, where X is the sacrificed creature\'s power.');
  const out = {}; const P = aiGame.player; const mk = n => ({name:n, uid:uid(), tapped:false, counters:0});
  P.battlefield = [mk('Endless Ranks of the Dead'), mk('Ghoulcaller Gisa'), mk('Vengeful Dead')];
  aiGame.reminders = []; aiFireTriggers('upkeep','player',{active:'player'});
  out.oneZombie = aiGame.reminders.map(r => r.actions.map(a=>a.desc).join('; '));
  P.battlefield.push(mk('Vengeful Dead')); P.battlefield.push(mk('Vengeful Dead')); P.battlefield.push(mk('Vengeful Dead'));
  aiGame.reminders = []; aiFireTriggers('upkeep','player',{active:'player'});
  out.fourZombies = aiGame.reminders.map(r => r.actions.map(a=>a.desc).join('; '));
  const before = P.battlefield.filter(c=>c.tokenData).length; aiApplyReminder(0);
  out.tokensMade = P.battlefield.filter(c=>c.tokenData).length - before;
  P.graveyard = [mk('Vengeful Dead'), mk('Vengeful Dead'), mk('Ghoulcaller Gisa')];
  const col = mk('Diregraf Colossus'); aiEnterBattlefield('player', col);
  out.colossus = {counters: col.counters, pt: aiPT(col)};
  aiGame.reminders = []; aiFireTriggers('cast','player',{card: mk('Vengeful Dead')}); out.castZombie = aiGame.reminders.length;
  aiGame.reminders = []; aiFireTriggers('cast','player',{card: mk('Ghoulcaller Gisa')}); out.castHuman = aiGame.reminders.length;
  P.battlefield.push(mk('Butler Test')); aiGame.reminders = []; aiFireTriggers('upkeep','player',{active:'player'});
  out.butler = aiGame.reminders.filter(r=>r.name==='Butler Test').map(r => r.actions.map(a=>a.desc).join('; '));
  aiRender();
  out.tokenButton = !!document.querySelector('.ar-actions .ar-small') && [...document.querySelectorAll('.ar-actions .ar-small')].map(b=>b.textContent);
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
    pg.screenshot(path="out/x_test.png")
    b.close()
