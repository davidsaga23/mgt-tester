from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs=[]
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"])
    pg=b.new_page(viewport={"width":1440,"height":900})
    pg.on("pageerror",lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1200)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    pg.evaluate("""() => {
      const C = (name, type, cost, p, t, text) => cacheCard({name, type_line:type, mana_cost:cost, cmc:2, power:p, toughness:t, oracle_text:text, colors:['B'], keywords:[], color_identity:['B'], _t:Date.now()});
      C('Ogre','Creature — Ogre','{2}{B}','4','4',''); C('Goblin','Creature — Goblin','{B}','1','1',''); C('Drain Test','Sorcery','{B}',null,null,'Each opponent loses 3 life and you gain 3 life.');
      C('Murder Test','Instant','{1}{B}{B}',null,null,'Destroy target creature.');
      const P=aiGame.player, A=aiGame.ai, mk=n=>({name:n,uid:uid(),tapped:false,counters:0});
      P.battlefield=[]; A.battlefield=[]; for(let i=0;i<6;i++) P.battlefield.push(mk('Swamp'));
      const o1=mk('Ogre'), o2=mk('Ogre'); P.battlefield.push(o1,o2);
      const g1=mk('Goblin'), big=mk('Ogre'); A.battlefield.push(g1, big);
      aiRender();
    }""")
    pg.wait_for_timeout(400)
    # combat: AI chump-blocks? force attack with both ogres
    pg.evaluate("aiGoToCombat(); aiAttackAll(); aiConfirmAttack();")
    shots=[]
    for i,ms in enumerate([150, 450, 900]):
        pg.wait_for_timeout(ms if i==0 else ms-[150,450,900][i-1])
        pg.screenshot(path=f"out/fx_combat_{i}.png")
    pg.wait_for_timeout(1500)
    pg.evaluate("""() => { const P=aiGame.player; const m={name:'Murder Test',uid:uid(),tapped:false,counters:0}; P.hand.push(m); P.battlefield.forEach(c=>c.tapped=false); aiRender(); aiPlayerPlayCard(m.uid); }""")
    pg.wait_for_timeout(200)
    t = pg.evaluate("document.querySelector('#arena .ar-bf.opp .ar-card.targetable')?.dataset.uid")
    pg.click(f'#arena .ar-card[data-uid="{t}"]') if t else None
    pg.wait_for_timeout(500); pg.screenshot(path="out/fx_destroy.png")
    pg.wait_for_timeout(1500)
    pg.evaluate("""() => { const P=aiGame.player; const d={name:'Drain Test',uid:uid(),tapped:false,counters:0}; P.hand.push(d); aiRender(); aiPlayerPlayCard(d.uid); }""")
    pg.wait_for_timeout(450); pg.screenshot(path="out/fx_drain.png")
    print(json.dumps(pg.evaluate("({ai: aiGame.ai.life, you: aiGame.player.life, aiBf: aiGame.ai.battlefield.map(c=>c.name), log: aiGame.log.slice(-8).map(l=>l.msg)})"), indent=1))
    b.close()
print("errors", errs)
