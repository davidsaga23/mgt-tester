"""No overlapping panels (Dec 28 report): at common screen sizes the AI's and your panels (badge, deck info,
commander) must not cover each other, the hand, the buttons or the top bar, and must stay on screen."""
import os, sys, json
from playwright.sync_api import sync_playwright
exec(open('game_test.py').read().split('errors, results')[0])
port = '8787'
SIZES = [(1920,1080),(1440,900),(1366,768),(1280,720),(1280,800),(1180,820),(1024,768),(1024,600),(820,1180),(768,1024),(390,844),(360,640)]
MEASURE = r"""() => {
  const R = s => [...document.querySelectorAll(s)].map(e => { const b = e.getBoundingClientRect(); return { s, l: b.left, t: b.top, r: b.right, b: b.bottom }; }).filter(b => b.r > b.l && b.b > b.t);
  const opp = [...R('#arena .ar-hud.opp .ar-avatar'), ...R('#arena .ar-hud.opp .ar-hud-info'), ...R('#arena .ar-hud.opp .ar-cz')];
  const you = [...R('#arena .ar-hud.you .ar-avatar'), ...R('#arena .ar-hud.you .ar-hud-info'), ...R('#arena .ar-hud.you .ar-cz')];
  const others = [...R('#arena .ar-hand'), ...R('#arena .ar-actions'), ...R('#arena .ar-top'), ...R('#arena .ar-phases')];
  const hit = (a, b) => a.l < b.r - 2 && b.l < a.r - 2 && a.t < b.b - 2 && b.t < a.b - 2;
  const out = [];
  opp.forEach(a => you.forEach(b => { if (hit(a, b)) out.push(`AI ${a.s.split(' ').pop()} x YOU ${b.s.split(' ').pop()}`); }));
  [...opp, ...you].forEach(a => others.forEach(b => { if (hit(a, b)) out.push(`${a.s.includes('opp') ? 'AI' : 'YOU'} ${a.s.split(' ').pop()} x ${b.s.split(' ').pop()}`); }));
  const vh = innerHeight; [...opp, ...you].forEach(a => { if (a.b > vh + 1 || a.t < -1) out.push(`${a.s} off screen`); });
  return out;
}"""
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    for w, h in SIZES:
        touch = w < 1100
        pg = b.new_context(viewport={"width": w, "height": h}, service_workers='block', is_mobile=w < 500, has_touch=touch).new_page()
        pg.goto(f"http://localhost:{port}/"); pg.wait_for_timeout(400); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(900)
        pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1200)
        pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(500)
        r = pg.evaluate(MEASURE)
        res[f"{w}x{h}"] = r
        pg.close()
    b.close()
for k, v in res.items(): print(('ok   ' if not v else 'FAIL ') + k + ('' if not v else ' ' + '; '.join(v)))
