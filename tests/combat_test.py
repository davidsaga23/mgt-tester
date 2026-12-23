from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])  # reuse SEED_JS
JS = r"""
() => {
  const mk = (name, p, t, kws, extra) => { cacheCard({name, type_line:'Creature — Test', oracle_text:'', mana_cost:'{1}', cmc:1, power:String(p), toughness:String(t), keywords:kws, color_identity:[], _t:Date.now()}); return {name, uid: uid(), tapped:false, counters:0, summonSick:false, ...(extra||{})}; };
  const out = {};
  const reset = () => { aiGame.player.battlefield=[]; aiGame.ai.battlefield=[]; aiGame.player.graveyard=[]; aiGame.ai.graveyard=[]; aiGame.player.life=40; aiGame.ai.life=40; aiGame.over=null; aiGame.ai.cmdDamage={}; };
  // First strike 2/2 vs 2/2 blocker: attacker survives
  reset(); let a = mk('FS Knight',2,2,['First strike']); let b = mk('Bear',2,2,[]);
  aiGame.player.battlefield.push(a); aiGame.ai.battlefield.push(b);
  aiResolveCombat('player',[a], new Map([[a.uid,[b]]]));
  out.firstStrike = {attackerAlive: aiGame.player.battlefield.includes(a), blockerDead: aiGame.ai.graveyard.includes(b)};
  // Deathtouch 1/1 kills 5/5
  reset(); a = mk('DT Snake',1,1,['Deathtouch']); b = mk('Big',5,5,[]);
  aiGame.player.battlefield.push(a); aiGame.ai.battlefield.push(b);
  aiResolveCombat('player',[a], new Map([[a.uid,[b]]]));
  out.deathtouch = {bigDead: aiGame.ai.graveyard.includes(b), snakeDead: aiGame.player.graveyard.includes(a)};
  // Trample 6/6 blocked by 2/2: 4 through
  reset(); a = mk('Trampler',6,6,['Trample']); b = mk('Bear',2,2,[]);
  aiGame.player.battlefield.push(a); aiGame.ai.battlefield.push(b);
  aiResolveCombat('player',[a], new Map([[a.uid,[b]]]));
  out.trample = {aiLife: aiGame.ai.life};
  // Lifelink unblocked 3/3
  reset(); a = mk('Linker',3,3,['Lifelink']); aiGame.player.battlefield.push(a);
  aiResolveCombat('player',[a], new Map());
  out.lifelink = {me: aiGame.player.life, ai: aiGame.ai.life};
  // Zero power deals nothing
  reset(); a = mk('Wall',0,4,[]); aiGame.player.battlefield.push(a);
  aiResolveCombat('player',[a], new Map());
  out.zeroPower = aiGame.ai.life;
  // Flying can't be blocked by ground, reach can
  const fly = mk('Bird',1,1,['Flying']), ground = mk('Bear',2,2,[]), reach = mk('Spider',1,4,['Reach']);
  out.flying = {ground: aiCanBlock(ground, fly), reach: aiCanBlock(reach, fly)};
  // Commander damage tracked
  reset(); a = mk('My Cmdr',7,7,[], {isCommander:true}); aiGame.player.battlefield.push(a);
  aiResolveCombat('player',[a], new Map()); aiResolveCombat('player',[a], new Map()); aiResolveCombat('player',[a], new Map());
  out.cmdDamage = {dmg: aiGame.ai.cmdDamage['My Cmdr'], over: aiGame.over && aiGame.over.reason};
  // Menace: single block refused in UI
  reset(); aiGame.over=null; const m = mk('Menacer',3,3,['Menace']); const myB = mk('Bear',2,2,[]);
  aiGame.ai.battlefield.push(m); aiGame.player.battlefield.push(myB);
  aiGame.activePlayer='ai'; aiGame.mode='block'; aiGame.pending=[m.uid]; aiGame.blockPlan={[myB.uid]: m.uid};
  aiRender();
  aiConfirmBlocks(false);
  out.menace = {stillBlockMode: aiGame.mode === 'block'};
  return out;
}
"""
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(600)
    pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("activateTab('draw')")
    pg.evaluate("aiSelectedDeckId = state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1200)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()")
    r = pg.evaluate(JS)
    pg.screenshot(path="game/5_block_menace.png", full_page=True)
    print(json.dumps(r, indent=1)); print("errors", errs)
    b.close()
