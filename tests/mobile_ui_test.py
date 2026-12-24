"""Phone match layout at iPhone size with simulated notch/home bar: nothing under the status bar, hand fully on screen,
the action buttons don't cover the commander, hand cards stay phone-sized."""
from playwright.sync_api import sync_playwright
import json
exec(open('game_test.py').read().split('errors, results')[0])
errs, bad = [], []
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_context(viewport={"width": 393, "height": 852}, device_scale_factor=2, is_mobile=True, has_touch=True).new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("document.documentElement.style.setProperty('--sat','59px'); document.documentElement.style.setProperty('--sab','34px')")
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(500)
    pg.screenshot(path="out/mobile_start.png")
    def boxes():
        return pg.evaluate("""(() => { const r = s => { const e = document.querySelector(s); if (!e) return null; const b = e.getBoundingClientRect(); return {t: Math.round(b.top), b: Math.round(b.bottom), l: Math.round(b.left), r: Math.round(b.right), w: Math.round(b.width)}; };
          const hand = [...document.querySelectorAll('#arena .ar-hcard')].map(e => e.getBoundingClientRect());
          return { top: r('#arena .ar-top'), oppAvatar: r('#arena .ar-hud.opp .ar-avatar'), phases: r('#arena .ar-phases'), act: r('#arena .ar-actions'), primary: r('#arPrimary'),
                   cz: r('#arena .ar-hud.you .ar-cz'), handBottom: Math.round(Math.max(...hand.map(h => h.bottom))), handW: Math.round(hand[0] ? hand[0].width : 0), vh: innerHeight }; })()""")
    m = boxes(); print(json.dumps(m))
    if m['top']['t'] < 59 or m['oppAvatar']['t'] < 59: bad.append('top elements under the status bar')
    if m['handBottom'] > m['vh'] - 34 + 8: bad.append('hand runs past the home bar')
    if m['handW'] > 92: bad.append('hand cards too big')
    if m['phases']['b'] > m['oppAvatar']['t'] + 2: bad.append('turn steps overlap the AI panel')
    # press and hold a hand card: big card shows while held, hides on release, no details pop-up
    lp = pg.evaluate("""async () => { const el = document.querySelector('#arena .ar-hcard'); const r = el.getBoundingClientRect();
      const mk = type => { const t = new Touch({ identifier: 1, target: el, clientX: r.left + 10, clientY: r.top + 20 });
        el.dispatchEvent(new TouchEvent(type, { bubbles: true, cancelable: true, touches: type === 'touchend' ? [] : [t], changedTouches: [t] })); };
      mk('touchstart'); await new Promise(ok => setTimeout(ok, 650));
      const shown = document.querySelector('.ai-card-hover-preview').classList.contains('visible');
      mk('touchend'); await new Promise(ok => setTimeout(ok, 100));
      const hidden = !document.querySelector('.ai-card-hover-preview').classList.contains('visible');
      const modal = !!document.querySelector('.modal-overlay.active');
      return { shown, hidden, modal }; }""")
    print("long press", lp)
    if not (lp['shown'] and lp['hidden'] and not lp['modal']): bad.append('press-and-hold preview')
    if m['cz'] and m['primary'] and not (m['primary']['t'] >= m['cz']['b'] - 2 or m['primary']['r'] <= m['cz']['l'] or m['primary']['l'] >= m['cz']['r']): bad.append('End turn covers the commander')
    # busier board
    pg.evaluate("""() => { const P = aiGame.player, A = aiGame.ai; const take = (S, f, n) => { for (let i = 0; i < n; i++) { const c = S.library.find(f); if (!c) break; aiRemove(S.library, c); aiEnterBattlefield(S === P ? 'player' : 'ai', c); } };
      take(P, aiIsLand, 5); take(P, aiIsCreature, 5); take(A, aiIsLand, 5); take(A, aiIsCreature, 4); aiRender(); }""")
    pg.wait_for_timeout(600); pg.screenshot(path="out/mobile_board.png")
    print("issues", bad)
    if bad: print("FAIL " + "; ".join(bad))
    b.close()
print("errors", errs)
