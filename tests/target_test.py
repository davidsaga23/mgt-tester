from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
JS = r"""
() => {
  const C = (name, type, cost, p, t, text, kw, colors) => cacheCard({name, type_line:type, mana_cost:cost, cmc:2, power:p, toughness:t, oracle_text:text, colors:colors||['B'], keywords:kw||[], color_identity:['B'], _t:Date.now()});
  C('Go for the Throat','Instant','{1}{B}',null,null,'Destroy target nonartifact creature.');
  C('Bolt Test','Instant','{R}',null,null,'Bolt Test deals 3 damage to any target.',[],['R']);
  C('Iron Golem','Artifact Creature — Golem','{3}','3','3','');
  C('Elusive Elf','Creature — Elf','{1}{G}','2','2','Hexproof',['Hexproof'],['G']);
  C('Big Ogre','Creature — Ogre','{4}{R}','5','5','',[],['R']);
  C('Executioner','Creature — Human','{3}{B}','2','2','When this creature enters, destroy target creature an opponent controls.');
  const out = {}; const P = aiGame.player, A = aiGame.ai; const mk = n => ({name:n, uid:uid(), tapped:false, counters:0});
  P.battlefield = []; A.battlefield = []; P.pool = aiEmptyPool();
  for (let i=0;i<6;i++) P.battlefield.push(mk('Swamp'));
  P.pool.R = 2;
  // Only artifact + hexproof creatures on AI side and none of yours: Go for the Throat can't be cast
  const golem = mk('Iron Golem'), elf = mk('Elusive Elf'); A.battlefield.push(golem, elf);
  const gft = mk('Go for the Throat'); P.hand = [gft];
  out.blocked = {canPlay: arCanPlay(gft), why: arWhyNot(gft)};
  // Add a legal target and cast: targeting starts, legal targets limited correctly
  const ogre = mk('Big Ogre'); A.battlefield.push(ogre);
  aiPlayerPlayCard(gft.uid);
  out.mode = aiGame.mode;
  const tg = aiGame.targeting.action.target.test;
  out.legal = {ogre: tg({type:'perm',side:'ai',card:ogre}), golem: tg({type:'perm',side:'ai',card:golem}), hexproofElf: tg({type:'perm',side:'ai',card:elf}), player: tg({type:'player',side:'ai'})};
  document.querySelector(`#arena .ar-card[data-uid="${ogre.uid}"]`).click();
  out.afterPick = {ogreDead: !A.battlefield.includes(ogre), mode: aiGame.mode, gy: A.graveyard.map(c=>c.name)};
  // Bolt the AI player's face by clicking the avatar
  const bolt = mk('Bolt Test'); P.hand.push(bolt);
  const life0 = A.life; aiPlayerPlayCard(bolt.uid);
  document.querySelector('#arena [data-avatar="ai"]').click();
  out.bolt = {life: [life0, A.life], mode: aiGame.mode};
  // Trigger with a target: Apply -> choose
  aiGame.reminders = []; const ex = mk('Executioner'); aiEnterBattlefield('player', ex);
  out.trigger = aiGame.reminders.map(r => r.actions.map(a => a.desc).join('; '));
  aiApplyReminder(0);
  out.trigMode = aiGame.mode;
  out.trigLegalYours = aiGame.targeting.action.target.test({type:'perm', side:'player', card: ex});
  document.querySelector(`#arena .ar-card[data-uid="${golem.uid}"]`).click();
  out.golemDead = !A.battlefield.includes(golem);
  // AI casts Go for the Throat at your best nonartifact creature
  const myBig = mk('Big Ogre'); P.battlefield.push(myBig);
  aiResolveSpell({name:'Go for the Throat'}, 0);
  out.aiKills = !P.battlefield.includes(myBig);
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
    # screenshot of targeting mode
    pg.evaluate("""() => { const A=aiGame.ai; const o={name:'Big Ogre',uid:uid(),tapped:false,counters:0}; A.battlefield.push(o); const P=aiGame.player; P.pool.B=3; const g={name:'Go for the Throat',uid:uid(),tapped:false,counters:0}; P.hand.push(g); aiPlayerPlayCard(g.uid); }""")
    pg.wait_for_timeout(300); pg.screenshot(path="out/targeting.png")
    b.close()
