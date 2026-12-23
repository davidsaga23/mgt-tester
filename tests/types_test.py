from playwright.sync_api import sync_playwright
exec(open('game_test.py').read().split('errors, results')[0])
errs=[]
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"])
    for lab,vp in [("desktop",{"width":1440,"height":900}),("mobile",{"width":390,"height":844})]:
        pg=b.new_page(viewport=vp); pg.on("pageerror",lambda e,l=lab: errs.append(f"{l}: {e} {e.stack[:200]}"))
        pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1200)
        pg.evaluate("activateTab('deck')"); pg.wait_for_timeout(500)
        pg.evaluate("renderDeckCharts(); document.querySelector('.deck-charts-toggle')?.classList.add('open')"); pg.wait_for_timeout(500)
        el = pg.query_selector(".type-breakdown")
        print(lab, pg.evaluate("[...document.querySelectorAll('.type-row')].map(r=>r.innerText.replace(/\\n/g,' | '))"), pg.evaluate("(()=>{const m=analyzeManaBase();return m&&[m.landCount,m.ideal,m.avgCmc.toFixed(2),m.rampCount]})()"))
        if el: el.evaluate("e=>e.closest('.chart-card').scrollIntoView()"); pg.wait_for_timeout(200); el.evaluate("e=>e.closest('.chart-card')").screenshot(path=f"out/types_{lab}.png") if False else pg.query_selector(".type-breakdown >> xpath=..").screenshot(path=f"out/types_{lab}.png")
        pg.close()
    b.close()
print("errors", errs)
