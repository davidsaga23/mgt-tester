from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs=[]
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"]); pg=b.new_page(viewport={"width":1280,"height":900})
    pg.on("pageerror",lambda e: errs.append(f"{e} {e.stack[:300]}"))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    r = pg.evaluate("""() => {
      const C = (name, type, text, p, t, kw) => cacheCard({name, type_line:type, mana_cost:'{2}{B}', cmc:3, power:p||null, toughness:t||null, oracle_text:text, colors:['B'], keywords:kw||[], color_identity:['B'], _t:Date.now()});
      C('Archon of Cruelty','Creature — Archon','Flying\\nWhenever this creature enters or attacks, target opponent sacrifices a creature or planeswalker of their choice, discards a card, and loses 3 life. You draw a card and gain 3 life.','6','6',['Flying']);
      C('Ghoulcaller Gisa','Legendary Creature — Human Wizard','{B}, {T}, Sacrifice another creature: Create X 2/2 black Zombie creature tokens, where X is the sacrificed creature\\'s power.','3','4');
      C('Carrion Feeder','Creature — Zombie',"Carrion Feeder can't block.\\nSacrifice a creature: Put a +1/+1 counter on Carrion Feeder.",'1','1');
      C("Witch's Cottage",'Land — Swamp',"({T}: Add {B}.)\\nThis land enters tapped unless you control three or more other Swamps.\\nWhen this land enters untapped, you may put target creature card from your graveyard on top of your library.");
      C('Death Baron','Creature — Zombie Wizard','Skeletons you control and other Zombies you control get +1/+1 and have deathtouch.','2','2');
      C('Lightning Greaves','Artifact — Equipment','Equipped creature has haste and shroud.\\nWhenever a creature enters the battlefield under your control, you may attach Lightning Greaves to it.\\nEquip {0}');
      const ids = [];
      const d = makeDeck('Probe', ['Archon of Cruelty','Ghoulcaller Gisa','Carrion Feeder',"Witch's Cottage",'Death Baron','Lightning Greaves'].map(n=>({name:n,qty:1,type:'creature'})));
      state.decks.push(d);
      return d.id;
    }""")
    pg.evaluate(f"aiShowCoverage(['{r}', state.decks[0].id])"); pg.wait_for_timeout(2500)
    pg.evaluate("document.querySelectorAll('#aiCov details').forEach(d=>d.open=true)")
    pg.screenshot(path="out/coverage.png", full_page=False)
    print(pg.evaluate("aiCoverageText()")[:3500])
    print(pg.evaluate("aiCovLast.map(r=>r.deck+': '+['auto','partial','manual','unknown'].map(k=>k+' '+r.cards.filter(c=>c.status===k).length).join(', '))"))
    b.close()
print("errors", errs)
