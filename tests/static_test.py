from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
JS = r"""
() => {
  const C = (name, type, cost, p, t, text, colors) => cacheCard({name, type_line:type, mana_cost:cost, cmc:4, power:p, toughness:t, oracle_text:text, colors:colors||['B'], keywords:[], color_identity:['B'], _t:Date.now()});
  C("Bontu's Monument",'Legendary Artifact','{3}',null,null,"Black creature spells you cast cost {1} less to cast.\nWhenever you cast a creature spell, each opponent loses 1 life and you gain 1 life.",[]);
  C('Vengeful Dead','Creature — Zombie','{3}{B}','3','2','Whenever this creature or another Zombie dies, each opponent loses 1 life.');
  C('Cemetery Reaper','Creature — Zombie','{1}{B}{B}','2','2','Other Zombie creatures you control get +1/+1.\n{2}{B}, {T}: Exile target creature card from a graveyard. Create a 2/2 black Zombie creature token.');
  C('Death Baron','Creature — Zombie Wizard','{1}{B}{B}','2','2','Skeletons you control and other Zombies you control get +1/+1 and have deathtouch.');
  C('Thalia Test','Legendary Creature — Human Soldier','{1}{W}','2','1','First strike\nNoncreature spells cost {1} more to cast.',['W']);
  C('Plain Bear','Creature — Bear','{1}{G}','2','2','',['G']);
  const out = {};
  const P = aiGame.player, A = aiGame.ai;
  const mk = n => ({name:n, uid:uid(), tapped:false, counters:0});
  P.battlefield = []; P.pool = aiEmptyPool(); P.hand = [];
  for (let i=0;i<3;i++) P.battlefield.push(mk('Swamp'));
  P.battlefield.push(mk("Bontu's Monument"));
  const vd = mk('Vengeful Dead'); P.hand.push(vd);
  out.adjust = aiCostAdjust('player', vd);
  out.canPlay = arCanPlay(vd);
  aiGame.reminders = [];
  aiPlayerPlayCard(vd.uid);
  out.cast = {onBf: P.battlefield.includes(vd), tappedLands: P.battlefield.filter(c=>c.name==='Swamp'&&c.tapped).length, log: aiGame.log.filter(l=>/cast Vengeful/.test(l.msg)).map(l=>l.msg)[0], reminders: aiGame.reminders.map(r=>r.name+': '+r.actions.map(a=>a.desc).join('; '))};
  // Non-black creature is not discounted; colored part never reduced
  out.bearAdj = aiCostAdjust('player', mk('Plain Bear')).delta;
  // Lords
  const reaper = mk('Cemetery Reaper'); P.battlefield.push(reaper);
  out.lord = {vengeful: aiPT(vd), reaperItself: aiPT(reaper)};
  const baron = mk('Death Baron'); P.battlefield.push(baron);
  const army = aiMakeToken('player', {...AI_TOKEN_PRESETS.army}, 1)[0]; army.counters = 1;
  out.baron = {vengeful: aiPT(vd), vdDeathtouch: aiHasKw(vd,'deathtouch'), baronDeathtouch: aiHasKw(baron,'deathtouch'), army: aiPT(army)};
  // Opponent's tax: AI Thalia makes your noncreature spells cost more
  A.battlefield.push(mk('Thalia Test'));
  out.thalia = {creature: aiCostAdjust('player', mk('Plain Bear')).delta, noncreature: aiCostAdjust('player', {name:'Murder Test'}).delta};
  // Vengeful Dead trigger when another zombie dies
  const ai0 = A.life; aiGame.reminders = [];
  aiToGraveyard('player', army);
  out.vdTrigger = aiGame.reminders.map(r=>r.name+': '+r.actions.map(a=>a.desc).join('; '));
  // Removing the lord removes the buff
  aiToGraveyard('player', reaper);
  out.afterReaperDies = aiPT(vd);
  // Manual ongoing modifier
  aiAdjust('player', vd.uid, 'modP', 2); document.getElementById('aiCardSheet')?.remove();
  aiEndOfTurnCleanup();
  out.manualOngoing = aiPT(vd);
  return out;
}
"""
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"])
    pg=b.new_page(viewport={"width":1280,"height":900})
    errs=[]; pg.on("pageerror",lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1200)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()")
    print(json.dumps(pg.evaluate(JS),indent=1)); print("errors",errs)
    b.close()
