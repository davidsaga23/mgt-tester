#!/usr/bin/env python3
"""Capture screenshots of every section of MTG Commander KB for the user guide."""
import json, time, os
from playwright.sync_api import sync_playwright

URL = "http://localhost:8787/"
OUT = "/home/claude/mtg-commander-kb/screenshots"
os.makedirs(OUT, exist_ok=True)

# Mock deck data to make screenshots look populated
MOCK_STATE = json.dumps({
    "decks": [{
        "id": 1, "name": "Wretched Ranks",
        "commander": "Sheoldred, the Apocalypse",
        "description": "Mono-black reanimator with graveyard synergies. Win through draining opponents and recurring threats.",
        "cards": [
            {"name":"Sheoldred, the Apocalypse","type":"Creature","subtype":"Phyrexian Praetor","qty":1,"isCommander":True,"isBasic":False,"paid":"","category":"Commander"},
            {"name":"Gray Merchant of Asphodel","type":"Creature","subtype":"Zombie","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Creature"},
            {"name":"Phyrexian Arena","type":"Enchantment","subtype":"","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Enchantment"},
            {"name":"Reanimate","type":"Sorcery","subtype":"","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Sorcery"},
            {"name":"Dark Ritual","type":"Instant","subtype":"","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Instant"},
            {"name":"Sol Ring","type":"Artifact","subtype":"","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Artifact"},
            {"name":"Swamp","type":"Land","subtype":"Basic","qty":30,"isCommander":False,"isBasic":True,"paid":"","category":"Land"},
            {"name":"Cabal Coffers","type":"Land","subtype":"","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Land"},
            {"name":"Urborg, Tomb of Yawgmoth","type":"Land","subtype":"","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Land"},
            {"name":"Massacre Wurm","type":"Creature","subtype":"Phyrexian Wurm","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Creature"},
            {"name":"Grave Titan","type":"Creature","subtype":"Giant","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Creature"},
            {"name":"Nirkana Revenant","type":"Creature","subtype":"Vampire Shade","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Creature"},
            {"name":"Demonic Tutor","type":"Sorcery","subtype":"","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Sorcery"},
            {"name":"Toxic Deluge","type":"Sorcery","subtype":"","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Sorcery"},
            {"name":"Feed the Swarm","type":"Sorcery","subtype":"","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Sorcery"},
            {"name":"Lightning Greaves","type":"Artifact","subtype":"Equipment","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Artifact"},
            {"name":"Sensei's Divining Top","type":"Artifact","subtype":"","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Artifact"},
            {"name":"Animate Dead","type":"Enchantment","subtype":"Aura","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Enchantment"},
            {"name":"Black Market","type":"Enchantment","subtype":"","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Enchantment"},
            {"name":"Exsanguinate","type":"Sorcery","subtype":"","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Sorcery"},
        ]
    }],
    "activeDeckId": 1,
    "inventory": [
        {"name":"Sol Ring","qty":3},
        {"name":"Command Tower","qty":2},
        {"name":"Swamp","qty":40},
        {"name":"Dark Ritual","qty":4},
        {"name":"Lightning Greaves","qty":2},
        {"name":"Phyrexian Arena","qty":1},
        {"name":"Gray Merchant of Asphodel","qty":2},
        {"name":"Demonic Tutor","qty":1},
        {"name":"Reanimate","qty":1},
    ],
    "wishlist": [
        {"name":"Cabal Coffers","qty":1},
        {"name":"Urborg, Tomb of Yawgmoth","qty":1},
        {"name":"Sensei's Divining Top","qty":1},
    ]
})

def capture(page, name, wait_ms=500):
    time.sleep(wait_ms / 1000)
    path = f"{OUT}/{name}.png"
    page.screenshot(path=path, full_page=False)
    print(f"  Captured: {name}")
    return path

def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=[
            '--no-sandbox',
            '--disable-dev-shm-usage',
            '--disable-gpu',
        ])
        # Phone-sized viewport to match the app's mobile-first design
        context = browser.new_context(
            viewport={"width": 390, "height": 844},
            device_scale_factor=2,
        )
        page = context.new_page()

        # Navigate and inject mock data
        page.goto(URL)
        page.wait_for_load_state("domcontentloaded")
        time.sleep(1)

        # Inject state and mark FTU as done so we see the actual app
        page.evaluate("""(stateJson) => {
            localStorage.setItem('mtg_state', stateJson);
            localStorage.setItem('mtg_ftu_done', '1');
        }""", MOCK_STATE)

        # Reload to pick up injected state
        page.reload()
        page.wait_for_load_state("domcontentloaded")
        time.sleep(1.5)

        # 1. My Deck tab (should be active by default)
        print("Capturing My Deck tab...")
        capture(page, "01_my_deck")

        # Scroll down to show card list
        page.evaluate("window.scrollTo(0, 300)")
        time.sleep(0.5)
        capture(page, "02_my_deck_cards")

        # Scroll back up
        page.evaluate("window.scrollTo(0, 0)")
        time.sleep(0.3)

        # 2. Click toolbar buttons - Strategy
        print("Capturing toolbar buttons...")
        # Try clicking Strategy button
        strategy_btn = page.query_selector('button:has-text("Strategy")')
        if strategy_btn:
            strategy_btn.click()
            time.sleep(0.5)
            capture(page, "03_strategy")
            # Close it by clicking again
            strategy_btn.click()
            time.sleep(0.3)

        # 3. Inventory tab
        print("Capturing Inventory tab...")
        inv_tab = page.query_selector('[data-tab="inventory"]')
        if inv_tab:
            inv_tab.click()
            time.sleep(0.8)
            capture(page, "04_inventory")

        # 4. Scan tab
        print("Capturing Scan tab...")
        scan_tab = page.query_selector('[data-tab="scan"]')
        if scan_tab:
            scan_tab.click()
            time.sleep(0.8)
            capture(page, "05_scan")

        # 5. Compare tab
        print("Capturing Compare tab...")
        compare_tab = page.query_selector('[data-tab="compare"]')
        if compare_tab:
            compare_tab.click()
            time.sleep(0.8)
            capture(page, "06_compare")

        # 6. Search tab
        print("Capturing Search tab...")
        search_tab = page.query_selector('[data-tab="search"]')
        if search_tab:
            search_tab.click()
            time.sleep(0.8)
            capture(page, "07_search")

        # 7. More menu -> Playtest
        print("Capturing More menu...")
        more_tab = page.query_selector('[data-tab="more"]')
        if more_tab:
            more_tab.click()
            time.sleep(0.5)
            capture(page, "08_more_menu")

        # Click Playtest (draw)
        playtest_link = page.query_selector('[data-more="draw"]')
        if playtest_link:
            playtest_link.click()
            time.sleep(0.8)
            capture(page, "09_playtest")

        # 8. Keywords
        print("Capturing Keywords...")
        more_tab = page.query_selector('[data-tab="more"]')
        if more_tab:
            more_tab.click()
            time.sleep(0.3)
        kw_link = page.query_selector('[data-more="keywords"]')
        if kw_link:
            kw_link.click()
            time.sleep(0.8)
            capture(page, "10_keywords")

        # 9. Rules
        print("Capturing Rules...")
        more_tab = page.query_selector('[data-tab="more"]')
        if more_tab:
            more_tab.click()
            time.sleep(0.3)
        rules_link = page.query_selector('[data-more="rules"]')
        if rules_link:
            rules_link.click()
            time.sleep(0.8)
            capture(page, "11_rules")

        # 10. Wishlist
        print("Capturing Wishlist...")
        more_tab = page.query_selector('[data-tab="more"]')
        if more_tab:
            more_tab.click()
            time.sleep(0.3)
        wl_link = page.query_selector('[data-more="wishlist"]')
        if wl_link:
            wl_link.click()
            time.sleep(0.8)
            capture(page, "12_wishlist")

        # 11. Pods
        print("Capturing Pods...")
        more_tab = page.query_selector('[data-tab="more"]')
        if more_tab:
            more_tab.click()
            time.sleep(0.3)
        pods_link = page.query_selector('[data-more="pods"]')
        if pods_link:
            pods_link.click()
            time.sleep(0.8)
            capture(page, "13_pods")

        # 12. FTU onboarding - show the new multi-step version
        print("Capturing FTU onboarding...")
        page.evaluate("""() => {
            localStorage.removeItem('mtg_ftu_done');
        }""")
        page.reload()
        page.wait_for_load_state("domcontentloaded")
        time.sleep(1.5)
        # Step 0 - Welcome
        capture(page, "14_ftu_welcome")

        # Step 1 - Build
        page.evaluate("ftuNext()")
        time.sleep(0.4)
        capture(page, "15_ftu_build")

        # Step 2 - Analyze
        page.evaluate("ftuNext()")
        time.sleep(0.4)
        capture(page, "16_ftu_analyze")

        # Close FTU
        page.evaluate("""() => {
            closeFtu();
        }""")
        time.sleep(0.5)

        # 13. Go back to deck tab and show Import panel
        print("Capturing Import panel...")
        deck_tab = page.query_selector('[data-tab="deck"]')
        if deck_tab:
            deck_tab.click()
            time.sleep(0.5)
        import_btn = page.query_selector('button:has-text("Import")')
        if import_btn:
            import_btn.click()
            time.sleep(0.5)
            capture(page, "17_import")
            # Close import
            cancel_btn = page.query_selector('.import-panel button:has-text("Cancel")')
            if cancel_btn:
                cancel_btn.click()
                time.sleep(0.3)

        browser.close()

    print(f"\nAll screenshots saved to {OUT}/")
    # List them
    for f in sorted(os.listdir(OUT)):
        fpath = os.path.join(OUT, f)
        size_kb = os.path.getsize(fpath) // 1024
        print(f"  {f} ({size_kb} KB)")

if __name__ == '__main__':
    run()
