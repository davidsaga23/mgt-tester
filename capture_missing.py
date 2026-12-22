#!/usr/bin/env python3
"""Capture the screens that the first pass missed."""
import json, time, os
from playwright.sync_api import sync_playwright

URL = "http://localhost:8787/"
OUT = "/home/claude/mtg-commander-kb/screenshots"

MOCK_STATE = json.dumps({
    "decks": [{
        "id": 1, "name": "Wretched Ranks",
        "commander": "Sheoldred, the Apocalypse",
        "description": "Mono-black reanimator with graveyard synergies.",
        "cards": [
            {"name":"Sheoldred, the Apocalypse","type":"Creature","subtype":"Phyrexian Praetor","qty":1,"isCommander":True,"isBasic":False,"paid":"","category":"Commander"},
            {"name":"Gray Merchant of Asphodel","type":"Creature","subtype":"Zombie","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Creature"},
            {"name":"Phyrexian Arena","type":"Enchantment","subtype":"","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Enchantment"},
            {"name":"Reanimate","type":"Sorcery","subtype":"","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Sorcery"},
            {"name":"Dark Ritual","type":"Instant","subtype":"","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Instant"},
            {"name":"Sol Ring","type":"Artifact","subtype":"","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Artifact"},
            {"name":"Swamp","type":"Land","subtype":"Basic","qty":30,"isCommander":False,"isBasic":True,"paid":"","category":"Land"},
            {"name":"Cabal Coffers","type":"Land","subtype":"","qty":1,"isCommander":False,"isBasic":False,"paid":"","category":"Land"},
        ]
    }],
    "activeDeckId": 1,
    "inventory": [
        {"name":"Sol Ring","qty":3},
        {"name":"Command Tower","qty":2},
        {"name":"Swamp","qty":40},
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

def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'])
        context = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        page = context.new_page()

        page.goto(URL)
        page.wait_for_load_state("domcontentloaded")
        time.sleep(1)

        page.evaluate("""(stateJson) => {
            localStorage.setItem('mtg_state', stateJson);
            localStorage.setItem('mtg_ftu_done', '1');
        }""", MOCK_STATE)

        page.reload()
        page.wait_for_load_state("domcontentloaded")
        time.sleep(1.5)

        # Use activateTab() directly since that's what the app uses
        # Playtest
        print("Capturing Playtest...")
        page.evaluate("activateTab('draw')")
        time.sleep(1)
        capture(page, "09_playtest")

        # Keywords
        print("Capturing Keywords...")
        page.evaluate("activateTab('keywords')")
        time.sleep(1)
        capture(page, "10_keywords")

        # Rules
        print("Capturing Rules...")
        page.evaluate("activateTab('rules')")
        time.sleep(1)
        capture(page, "11_rules")

        # Wishlist
        print("Capturing Wishlist...")
        page.evaluate("activateTab('wishlist')")
        time.sleep(1)
        capture(page, "12_wishlist")

        # Pods
        print("Capturing Pods...")
        page.evaluate("activateTab('pods')")
        time.sleep(1)
        capture(page, "13_pods")

        # Profile panel (click profile button)
        print("Capturing Profile...")
        page.evaluate("activateTab('deck')")
        time.sleep(0.5)
        profile_btn = page.query_selector('#profileBtn')
        if profile_btn:
            profile_btn.click()
            time.sleep(0.8)
            capture(page, "18_profile")

        browser.close()

    print("\nAll missing screenshots captured.")
    for f in sorted(os.listdir(OUT)):
        fpath = os.path.join(OUT, f)
        size_kb = os.path.getsize(fpath) // 1024
        print(f"  {f} ({size_kb} KB)")

if __name__ == '__main__':
    run()
