from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
JS = r"""
() => {
  const C = (name, type, cost, p, t, text) => cacheCard({name, type_line:type, mana_cost:cost, cmc:3, power:p, toughness:t, oracle_text:text, colors:['B'], keywords:[], color_identity:['B'], _t:Date.now()});
  C('Six Edict','Sorcery','{B}',null,null,'Each opponent sacrifices six creatures.');
  C('Barter Test','Instant','{B}',null,null,'Each player sacrifices two creatures.');
  C('Target Edict','Instant','{B}',null,null,'Target opponent sacrifices a creature of their choice.');
  C('Small','Creature — Zombie','{B}','1','1',''); C('Mid','Creature — Zombie','{2}{B}','3','3',''); C('Huge','Creature — Zombie','{5}{B}','7','7','');
  const out = {}; const P = aiGame.player, A = aiGame.ai; const mk = n => ({name:n, uid:uid(), tapped:false, counters:0});
  const fill = (S, n) => { S.battlefield = S.battlefield.filter(c=>!aiIsCreature(c)); for (let i=0;i<n;i++) S.battlefield.push(mk(['Small','Mid','Huge'][i%3])); };
  P.battlefield = []; for (let i=0;i<6;i++) P.battlefield.push(mk('Swamp'));
  // 1) Each opponent sacrifices six creatures: AI has 8, keeps its best 2
  fill(A, 8); aiMakeToken('ai', {...AI_TOKEN_PRESETS.zombie}, 1);
  const s1 = mk('Six Edict'); P.hand=[s1]; aiPlayerPlayCard(s1.uid);
  out.six = {aiLeft: A.battlefield.filter(aiIsCreature).map(c=>c.name), log: aiGame.log.filter(l=>/sacrifices/.test(l.msg)).length};
  // 2) Each player sacrifices two: AI auto, you choose
  fill(A, 3); fill(P, 4);
  const s2 = mk('Barter Test'); P.hand=[s2]; aiPlayerPlayCard(s2.uid);
  out.barter = {mode: aiGame.mode, aiLeft: A.battlefield.filter(aiIsCreature).map(c=>c.name), need: aiGame.choosing && aiGame.choosing.need, button: document.getElementById('arPrimary').textContent, disabled: document.getElementById('arPrimary').disabled};
  const mine = P.battlefield.filter(c=>c.name==='Huge' || c.name==='Mid').slice(0,2);
  mine.forEach(c => document.querySelector(`#arena .ar-card[data-uid="${c.uid}"]`).click());
  out.selected = {button: document.getElementById('arPrimary').textContent, disabled: document.getElementById('arPrimary').disabled};
  document.getElementById('arPrimary').click();
  out.afterChoose = {mode: aiGame.mode, yourLeft: P.battlefield.filter(aiIsCreature).map(c=>c.name)};
  // 3) Target opponent sacrifices a creature
  fill(A, 2); const s3 = mk('Target Edict'); P.hand=[s3]; aiPlayerPlayCard(s3.uid);
  out.targetMode = aiGame.mode;
  document.querySelector('#arena [data-avatar="ai"]').click();
  out.target = {aiLeft: A.battlefield.filter(aiIsCreature).map(c=>c.name), mode: aiGame.mode};
  // 4) AI casts Barter at you: you lose your weakest automatically (AI's turn)
  fill(P, 3); fill(A, 3);
  aiResolveSpell({name:'Barter Test'}, 0);
  out.aiCasts = {yourLeft: P.battlefield.filter(aiIsCreature).map(c=>c.name), aiLeft: A.battlefield.filter(aiIsCreature).map(c=>c.name)};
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
