from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
JS = r"""
() => {
  const C = (name, type, cost, p, t, text) => cacheCard({name, type_line:type, mana_cost:cost, cmc:3, power:p, toughness:t, oracle_text:text, color_identity:['B'], _t:Date.now()});
  C('Dreadhorde Invasion','Enchantment','{1}{B}',null,null,"At the beginning of your upkeep, you lose 1 life and amass Zombies 1. (Put a +1/+1 counter on an Army you control.)");
  C('Gary Test','Creature — Zombie','{3}{B}{B}','2','2','When this creature enters, each opponent loses 2 life and you gain 2 life.');
  C('Dying Scholar','Creature — Human','{1}{B}','2','1','When Dying Scholar dies, draw a card.');
  C('Raid Leader','Creature — Zombie','{2}{B}','3','3','Whenever this creature attacks, create a 2/2 black Zombie creature token.');
  C('Murder Test','Instant','{1}{B}{B}',null,null,'Destroy target creature.');
  C('Blood Test','Creature — Vampire','{1}{B}','0','1','Whenever another creature you control dies, each opponent loses 1 life and you gain 1 life.');
  C('Cast Watcher','Enchantment','{2}{B}',null,null,'Whenever you cast a creature spell, you gain 1 life.');
  const out = {};
  const A = aiGame.ai, P = aiGame.player;
  const mk = n => ({name:n, uid:uid(), tapped:false, counters:0});
  // AI upkeep: Dreadhorde Invasion
  A.battlefield.push(mk('Dreadhorde Invasion'));
  const aiLife0 = A.life;
  aiFireTriggers('upkeep','ai',{active:'ai'});
  const army = A.battlefield.find(c=>c.tokenData);
  out.upkeep = {aiLife: [aiLife0, A.life], army: army && {name: army.name, pt: aiPT(army)}};
  // AI ETB drain
  const pl0 = P.life, al0 = A.life;
  aiEnterBattlefield('ai', mk('Gary Test'));
  out.etb = {you: [pl0, P.life], ai: [al0, A.life]};
  // Dies: draw
  const sch = mk('Dying Scholar'); A.battlefield.push(sch);
  const h0 = A.hand.length; aiToGraveyard('ai', sch);
  out.dies = {aiHand: [h0, A.hand.length]};
  // Attack trigger token
  const rl = mk('Raid Leader'); A.battlefield.push(rl);
  const tokens0 = A.battlefield.filter(c=>c.tokenData).length;
  aiFireTriggers('attacks','ai',{card: rl});
  out.attack = {tokens: [tokens0, A.battlefield.filter(c=>c.tokenData).length]};
  // AI removal spell kills your best creature
  const myBig = mk('Gary Test'); P.battlefield.push(myBig); const mySmall = mk('Dying Scholar'); P.battlefield.push(mySmall);
  aiResolveSpell({name:'Murder Test'}, 0);
  out.removal = {bigGone: !P.battlefield.includes(myBig), smallStays: P.battlefield.includes(mySmall)};
  // That death should have created a reminder? (Dying Scholar not dead) - your Blood Test triggers on your creature dying
  P.battlefield.push(mk('Blood Test'));
  aiGame.reminders = [];
  aiToGraveyard('player', mySmall);
  out.yourTriggers = (aiGame.reminders||[]).map(r => r.label + ' | ' + r.name + ' | ' + r.actions.map(a=>a.desc).join('; '));
  const aiL = A.life; const idx = aiGame.reminders.findIndex(r=>r.name==='Blood Test'); if (idx>=0) aiApplyReminder(idx);
  out.applied = {aiLife: [aiL, A.life]};
  // Cast trigger for AI
  A.battlefield.push(mk('Cast Watcher')); const al1 = A.life;
  aiFireTriggers('cast','ai',{card:{name:'Gary Test'}});
  aiFireTriggers('cast','ai',{card:{name:'Murder Test'}});
  out.cast = {aiLife: [al1, A.life]};
  out.aiPlays = (aiGame.aiPlays||[]).length;
  out.log = aiGame.log.slice(-14).map(l=>l.msg);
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
