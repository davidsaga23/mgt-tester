from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs=[]
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"])
    for lab,(w,h) in {"desktop":(1440,900),"mobile":(390,844)}.items():
        pg=b.new_page(viewport={"width":w,"height":h})
        pg.on("pageerror",lambda e,l=lab: errs.append(f"{l}: {e}"))
        pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
        pg.evaluate("""() => {
          state.decks.push(makeDeck('Test deck', []));
          window.apiCall = async (url) => {
            if (url.includes('K7PQ2XM4')) return { ok: true, deck: { name: "Atraxa Superfriends", owner: { username: 'fenrir_friend', display_name: 'Friend' },
              cards: [{name:'Atraxa, Praetors\\' Voice', type:'Creature', qty:1, isCommander:true}, ...Array.from({length: 30}, (_, i) => ({name: i % 3 ? 'Swamp' : 'Gravecrawler', type: i % 3 ? 'Land' : 'Creature', qty: 1}))] } };
            const e = new Error('Not found'); e.status = 404; throw e;
          };
          activateTab('draw'); aiPickOpponentDeck();
        }""")
        pg.wait_for_timeout(300)
        disabled = pg.evaluate("document.querySelectorAll('.ai-deck-option.disabled').length")
        pg.fill('#aiFriendId', 'bad'); pg.click('.ai-friend-row button'); pg.wait_for_timeout(200)
        bad = pg.inner_text('#aiFriendInfo')
        pg.fill('#aiFriendId', 'ZZZZ2222'); pg.click('.ai-friend-row button'); pg.wait_for_timeout(300)
        nf = pg.inner_text('#aiFriendInfo')
        pg.fill('#aiFriendId', 'k7pq2xm4'); pg.press('#aiFriendId', 'Enter'); pg.wait_for_timeout(400)
        sel = pg.evaluate("document.querySelector('.ai-deck-option.selected .do-name').textContent")
        pg.screenshot(path=f"out/{lab}_friend_picker.png")
        pg.click('#ptContent .ai-btn-danger'); pg.wait_for_timeout(1500)
        r = pg.evaluate("({aiDeck: aiGame.ai.deckName, aiCmd: aiGame.ai.commandZone.map(c=>c.name), you: aiGame.player.deckName, lib: aiGame.ai.library.length + aiGame.ai.hand.length})")
        print(lab, json.dumps({"disabledOptions": disabled, "badId": bad, "notFound": nf, "selected": sel, **r}))
    b.close()
print("errors", errs)
