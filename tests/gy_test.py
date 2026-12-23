from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
SETUP = """() => {
  const C = (name, type, cost, p, t, text) => cacheCard({name, type_line:type, mana_cost:cost, cmc:2, power:p, toughness:t, oracle_text:text, colors:[], keywords:[], color_identity:['B'], produced_mana:type.includes('Land')?['B']:undefined, _t:Date.now()});
  C("Witch's Cottage",'Land — Swamp','',null,null,"({T}: Add {B}.)\\nThis land enters tapped unless you control three or more other Swamps.\\nWhen this land enters untapped, you may put target creature card from your graveyard on top of your library.");
  C('Headless Rider','Creature — Zombie','{2}{B}','3','1','Whenever Headless Rider or another nontoken Zombie you control dies, create a 2/2 black Zombie creature token.');
  C('Raise Test','Sorcery','{B}',null,null,'Return target creature card from your graveyard to your hand.');
  C('Swamp','Basic Land — Swamp','',null,null,'({T}: Add {B}.)');
}"""
def fresh(pg, swamps):
    pg.evaluate(f"""() => {{ const P=aiGame.player, mk=n=>({{name:n,uid:uid(),tapped:false,counters:0}});
      P.battlefield=[]; for(let i=0;i<{swamps};i++) P.battlefield.push(mk('Swamp'));
      P.graveyard=[mk('Headless Rider')]; P.hand=[mk("Witch's Cottage"), mk('Raise Test')]; P.landPlayed=false; aiGame.reminders=[]; aiGame.mode=null; aiGame.step='main1'; aiGame.activePlayer='player'; aiRender(); }}""")
errs=[]
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"])
    pg=b.new_page(viewport={"width":1440,"height":900}); pg.on("pageerror",lambda e: errs.append(f"{e} {e.stack[:250]}"))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate(SETUP)
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
    # A: 2 other swamps -> tapped, no trigger
    fresh(pg, 2)
    pg.evaluate("aiPlayerPlayCard(aiGame.player.hand[0].uid)"); pg.wait_for_timeout(300)
    print("A tapped/no trigger:", pg.evaluate("({tapped: aiGame.player.battlefield.at(-1).tapped, rem: aiGame.reminders.length})"))
    # B: 3 other swamps -> untapped, trigger, picker
    fresh(pg, 3)
    pg.evaluate("aiPlayerPlayCard(aiGame.player.hand[0].uid)"); pg.wait_for_timeout(300)
    print("B untapped/trigger:", pg.evaluate("({tapped: aiGame.player.battlefield.at(-1).tapped, rem: aiGame.reminders.map(r=>r.text+' | '+r.actions.map(a=>a.desc).join(';'))})"))
    pg.evaluate("aiApplyReminder(0)"); pg.wait_for_timeout(500)
    pg.screenshot(path="out/gy_picker.png")
    pg.click("#arGyPick button.pick"); pg.wait_for_timeout(400)
    print("B after pick:", pg.evaluate("({top: aiGame.player.library[0].name, gy: aiGame.player.graveyard.map(c=>c.name), mode: aiGame.mode, log: aiGame.log.slice(-3).map(l=>l.msg)})"))
    # C: spell returning to hand
    fresh(pg, 3)
    pg.evaluate("aiPlayerPlayCard(aiGame.player.hand[1].uid)"); pg.wait_for_timeout(500)
    has = pg.query_selector("#arGyPick") is not None
    if has: pg.click("#arGyPick button.pick"); pg.wait_for_timeout(500)
    print("C spell picker:", has, pg.evaluate("({hand: aiGame.player.hand.map(c=>c.name), gy: aiGame.player.graveyard.map(c=>c.name)})"))
    # D: manual zone moves
    fresh(pg, 3)
    pg.evaluate("arShowZone('player','graveyard')"); pg.wait_for_timeout(300)
    pg.screenshot(path="out/gy_zone.png")
    pg.click("#arZone button:has-text('Battlefield')"); pg.wait_for_timeout(400)
    print("D to battlefield:", pg.evaluate("aiGame.player.battlefield.map(c=>c.name).slice(-1)"))
    # E: AI's own cottage
    pg.evaluate("""() => { const A=aiGame.ai, mk=n=>({name:n,uid:uid(),tapped:false,counters:0}); A.battlefield=[mk('Swamp'),mk('Swamp'),mk('Swamp')]; A.graveyard=[mk('Headless Rider')]; const c=mk("Witch's Cottage"); aiEnterBattlefield('ai', c); }""")
    pg.wait_for_timeout(300)
    print("E AI:", pg.evaluate("({top: aiGame.ai.library[0].name, gy: aiGame.ai.graveyard.length})"))
    b.close()
print("errors", errs)
