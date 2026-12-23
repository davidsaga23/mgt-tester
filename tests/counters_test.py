from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
JS = r"""
() => {
  const out = {};
  const P = aiGame.player;
  cacheCard({name:'Dreadhorde Invasion', type_line:'Enchantment', mana_cost:'{1}{B}', cmc:2, keywords:['Amass'], color_identity:['B'],
    oracle_text:"At the beginning of your upkeep, you lose 1 life and amass Zombies 1. (Put a +1/+1 counter on an Army you control. It's also a Zombie. If you don't control an Army, create a 0/0 black Zombie Army creature token first.)\nWhenever a Zombie token you control with power 6 or greater attacks, it gains lifelink until end of turn.", _t:Date.now()});
  cacheCard({name:'Walking Ballista', type_line:'Artifact Creature — Construct', mana_cost:'{X}{X}', cmc:0, power:'0', toughness:'0', keywords:[], color_identity:[], oracle_text:'Walking Ballista enters with X +1/+1 counters on it.', _t:Date.now()});
  cacheCard({name:'Grim Bear', type_line:'Creature — Bear', mana_cost:'{1}{B}', cmc:2, power:'2', toughness:'2', keywords:[], color_identity:['B'], oracle_text:'Grim Bear enters with two +1/+1 counters on it.', _t:Date.now()});
  P.battlefield.push({name:'Dreadhorde Invasion', uid:'dhi', tapped:false, counters:0});
  // End turn -> AI turn -> back to you: upkeep reminder should appear
  aiGame.step='main2'; aiEndPlayerTurn();
  if (aiGame.mode==='block') aiConfirmBlocks(true);
  out.reminders = (aiGame.reminders||[]).map(r=>r.label+': '+r.name);
  // Resolve by hand: lose 1 life, amass 1
  const life = P.life; aiPlayerChangeLife(-1); aiAmass('player',1,'Zombie');
  const army = P.battlefield.find(c=>c.tokenData);
  out.army = {name: army.name, pt: aiPT(army), counters: army.counters, isCreature: aiIsCreature(army), life: [life, P.life]};
  aiAmass('player',1,'Zombie');
  out.armyAfter2 = {armies: P.battlefield.filter(c=>c.tokenData).length, pt: aiPT(army)};
  // Counters: +1/+1 then -1/-1 cancel
  aiAdjust('player', army.uid, 'minus', 1);
  out.cancel = {plus: army.counters, minus: army.minus, pt: aiPT(army)};
  // EOT pump and keyword, cleared at cleanup
  aiAdjust('player', army.uid, 'eotP', 3); aiToggleEotKw('player', army.uid, 'lifelink');
  out.pumped = {pt: aiPT(army), lifelink: aiHasKw(army,'lifelink')};
  aiEndOfTurnCleanup();
  out.cleared = {pt: aiPT(army), lifelink: aiHasKw(army,'lifelink')};
  // 0 toughness dies; token stops existing (not in graveyard)
  aiAdjust('player', army.uid, 'minus', 1);
  out.zero = {onBf: P.battlefield.includes(army), inGy: P.graveyard.includes(army)};
  // Enters-with counters automatic
  const bear = {name:'Grim Bear', uid:'gb', tapped:false}; aiEnterBattlefield('player', bear);
  out.bear = {counters: bear.counters, pt: aiPT(bear)};
  // Treasure: manual mana any colour, sacrificed; not used by auto-pay
  aiCreateToken('player','treasure',1);
  const tr = P.battlefield.find(c=>c.tokenData && c.tokenData.treasure);
  out.treasureAutoPay = aiPlanPayment('player', aiParseCost('{1}'), 0, 0).taps?.some(t=>t.card===tr) || false;
  aiAddMana(tr.uid, 2);
  out.treasure = {pool: P.pool.B, gone: !P.battlefield.includes(tr)};
  aiSpendPool('B'); out.spent = P.pool.B;
  aiRender(); aiOpenCardSheet('player','gb');
  return out;
}
"""
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"])
    for lab,(w,h) in {"desktop":(1280,900),"mobile":(390,844)}.items():
        pg=b.new_page(viewport={"width":w,"height":h})
        errs=[]; pg.on("pageerror",lambda e: errs.append(str(e)))
        pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
        pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1200)
        pg.evaluate("aiGame.starting='player'; aiPlayerKeep()")
        r=pg.evaluate(JS)
        if lab=="desktop": print(json.dumps(r,indent=1))
        pg.screenshot(path=f"game/{lab}_sheet.png")
        pg.evaluate("document.getElementById('aiCardSheet')?.remove(); aiAdjust('player','gb','eotP',2); document.getElementById('aiCardSheet')?.remove(); aiCreateToken('player','zombie',2); aiOpenTokenSheet()")
        pg.screenshot(path=f"game/{lab}_tokensheet.png")
        pg.evaluate("document.getElementById('aiTokenSheet')?.remove(); aiGame.reminders=[{label:'Upkeep',name:'Dreadhorde Invasion',text:'At the beginning of your upkeep, you lose 1 life and amass Zombies 1.'}]; aiRender(); window.scrollTo(0,0)")
        pg.screenshot(path=f"game/{lab}_board_tokens.png", full_page=True)
        print(lab,"errors",errs)
    b.close()
