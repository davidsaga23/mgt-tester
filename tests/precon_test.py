from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
MOCK = """() => {
preconList = null;
const _fj = fetchJson;
window.fetchJson = async (url) => {
  if (url.includes('list=1') || url.includes('DeckList')) return { decks: [
    {code:'40K', fileName:'NecronDynasties_40K', name:'Necron Dynasties', releaseDate:'2022-10-07'},
    {code:'C24', fileName:'SomeZombies_TST', name:'Zombie Horde Test', releaseDate:'2024-02-09'} ], data: [
    {code:'40K', fileName:'NecronDynasties_40K', name:'Necron Dynasties', releaseDate:'2022-10-07', type:'Commander Deck'},
    {code:'C24', fileName:'SomeZombies_TST', name:'Zombie Horde Test', releaseDate:'2024-02-09', type:'Commander Deck'} ] };
  if (url.includes('deck=') || url.includes('/decks/')) return { data: { name: 'Zombie Horde Test', commander: PRECON_DECK.filter(c=>c.isCommander).map(c=>({name:c.name,count:c.qty,type:c.subtype||c.type})), mainBoard: PRECON_DECK.filter(c=>!c.isCommander).map(c=>({name:c.name,count:c.qty,type:c.subtype||c.type})) }, deck: { name: 'Zombie Horde Test', cards: PRECON_DECK.map(c => ({ name: c.name, qty: c.qty, type: c.subtype || c.type, isCommander: c.isCommander })) } };
  return _fj(url);
};
fetchJson = window.fetchJson;
}"""
errs=[]
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"])
    for lab,vp in [("desktop",{"width":1440,"height":900}),("mobile",{"width":390,"height":844})]:
        pg=b.new_page(viewport=vp)
        pg.on("pageerror",lambda e,l=lab: errs.append(f"{l}: {e}"))
        pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
        pg.evaluate(MOCK)
        pg.evaluate("activateTab('draw')"); pg.wait_for_timeout(300)
        pg.evaluate("aiPickOpponentDeck()"); pg.wait_for_timeout(300)
        pg.fill("#aiPreconQ","zomb"); pg.wait_for_timeout(400)
        pg.screenshot(path=f"out/precon_search_{lab}.png", full_page=False)
        pg.click("#aiPreconList .swap-row"); pg.wait_for_timeout(500)
        pg.screenshot(path=f"out/precon_picked_{lab}.png")
        n0 = pg.evaluate("state.decks.length")
        pg.click("text=Add to my decks"); pg.wait_for_timeout(300)
        n1 = pg.evaluate("state.decks.length")
        pg.evaluate("aiStartGame()"); pg.wait_for_timeout(2500)
        r = pg.evaluate("({sel: aiSelectedDeckId, aiLib: aiGame && aiGame.ai.library.length, aiCmd: aiGame && aiGame.ai.commandZone.map(c=>c.name), phase: aiGame && aiGame.phase})")
        print(lab, n0, '->', n1, json.dumps(r))
        pg.close()
    b.close()
print("errors", errs)
