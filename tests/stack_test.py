from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
JS = r"""
async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const C = (name, type, cost, p, t, text, colors) => cacheCard({name, type_line:type, mana_cost:cost, cmc:3, power:p, toughness:t, oracle_text:text, colors:colors||['B'], keywords:[], color_identity:['B','U'], _t:Date.now()});
  C('Murder Test','Instant','{1}{B}{B}',null,null,'Destroy target creature.');
  C('Cancel Test','Instant','{1}{U}{U}',null,null,'Counter target spell.',['U']);
  C('Bear','Creature — Bear','{1}{G}','2','2','',['G']);
  C('Big Thing','Creature — Horror','{4}{B}','5','5','');
  C('Doom Sorcery','Sorcery','{2}{B}',null,null,'Destroy target creature.');
  C('Island','Basic Land — Island','',null,null,'({T}: Add {U}.)',[]);
  const out = {}; const P = aiGame.player, A = aiGame.ai; const mk = n => ({name:n, uid:uid(), tapped:false, counters:0});
  P.battlefield = []; A.battlefield = []; P.hand = []; A.hand = [];
  for (let i=0;i<3;i++) P.battlefield.push(mk('Island'));
  for (let i=0;i<5;i++) A.battlefield.push(mk('Swamp'));
  const myBear = mk('Bear'); P.battlefield.push(myBear);
  // 1) AI's turn: it casts Doom Sorcery at your Bear; you hold Cancel Test
  const cancel = mk('Cancel Test'); P.hand.push(cancel);
  const doom = mk('Doom Sorcery'); A.hand.push(doom);
  aiGame.activePlayer = 'ai'; aiGame.step = 'main1';
  let continued = false;
  aiCastLoop(() => { continued = true; });
  out.paused = {mode: aiGame.mode, stack: aiGame.stack.map(i => i.card.name + ': ' + aiStackItemDesc(i)), button: document.getElementById('arPrimary')?.textContent};
  aiPlayerPlayCard(cancel.uid);                         // target collection starts
  out.collect = {mode: aiGame.mode};
  document.querySelector('#arena .ar-stack-item.targetable')?.click();   // choose the AI spell
  out.after = {stack: aiGame.stack.length, bearAlive: P.battlefield.includes(myBear), doomInGy: A.graveyard.includes(doom), cancelInGy: P.graveyard.includes(cancel), continued, mode: aiGame.mode};
  // 2) Your turn: AI counters your 5-drop
  aiGame.activePlayer = 'player'; aiGame.step = 'main1'; aiGame.mode = null;
  P.battlefield.push(...Array.from({length:5}, () => mk('Swamp')));
  A.battlefield.forEach(c => c.tapped = false);
  A.battlefield.push(mk('Island'), mk('Island'));
  const aiCancel = mk('Cancel Test'); A.hand.push(aiCancel);
  const big = mk('Big Thing'); P.hand.push(big);
  aiPlayerPlayCard(big.uid);
  out.aiCounters = {bigOnBf: P.battlefield.includes(big), bigInGy: P.graveyard.includes(big), aiCancelInGy: A.graveyard.includes(aiCancel), stack: aiGame.stack.length};
  // 3) AI holds Murder and kills your attacker
  const murder = mk('Murder Test'); A.hand.push(murder); A.battlefield.forEach(c => c.tapped = false);
  const attacker = mk('Big Thing'); attacker.summonSick = false; P.battlefield.push(attacker);
  const lifeBefore = A.life;
  aiGoToCombat(); aiGame.attackSel = [attacker.uid]; aiConfirmAttack();
  out.attackRemoval = {attackerDead: !P.battlefield.includes(attacker), aiLife: [lifeBefore, A.life], murderUsed: A.graveyard.includes(murder), mode: aiGame.mode, step: aiGame.step};
  // 4) Fizzle: your Murder's target leaves before it resolves
  const victim = mk('Bear'); A.battlefield.push(victim);
  const myMurder = mk('Murder Test'); 
  const acts = aiParseEffect('player', myMurder, 'destroy target creature.', {});
  acts[0].chosen = {type:'perm', side:'ai', card: victim};
  aiPushStack({side:'player', card: myMurder, x:0, from:'hand', permanent:false, acts});
  aiRemove(A.battlefield, victim);                     // gone in response
  aiStackSettle(() => {});
  out.fizzle = aiGame.log.slice(-2).map(l => l.msg);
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
    b.close()
