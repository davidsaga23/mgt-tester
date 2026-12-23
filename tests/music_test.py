"""Match music: starts with the match, mute toggle is remembered, stops when the match ends. Also renders a preview."""
from playwright.sync_api import sync_playwright
import json, base64, sys
exec(open('game_test.py').read().split('errors, results')[0])
errs = []
PREVIEW = '--preview' in sys.argv
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox", "--autoplay-policy=no-user-gesture-required"])
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1500)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(400)
    r1 = pg.evaluate("arMusic.playing()")
    pg.click(".ar-music-btn"); pg.wait_for_timeout(300)
    r2 = pg.evaluate("[arMusic.playing(), JSON.parse(localStorage.getItem('mtg_music')).on, document.querySelector('.ar-music-btn').classList.contains('off')]")
    pg.click(".ar-music-btn"); pg.wait_for_timeout(300)
    r3 = pg.evaluate("arMusic.playing()")
    pg.evaluate("aiEndGame()"); pg.wait_for_timeout(300)
    r4 = pg.evaluate("arMusic.playing()")
    print("on at start", r1, "| after mute", r2, "| unmute", r3, "| after end", r4)
    if not (r1 and r2 == [False, False, True] and r3 and not r4): print("FAIL music state")
    if PREVIEW:
        for name, sec, ten in [("calm", 45, 0), ("combat", 30, 0.8)]:
            b64 = pg.evaluate("""async ([sec, ten]) => {
              const buf = await arMusic.renderOffline(sec, ten);
              const n = buf.length, ch = 2, out = new DataView(new ArrayBuffer(44 + n * ch * 2));
              const w = (o, s) => [...s].forEach((c, i) => out.setUint8(o + i, c.charCodeAt(0)));
              w(0, 'RIFF'); out.setUint32(4, 36 + n * ch * 2, true); w(8, 'WAVEfmt '); out.setUint32(16, 16, true); out.setUint16(20, 1, true); out.setUint16(22, ch, true);
              out.setUint32(24, 44100, true); out.setUint32(28, 44100 * ch * 2, true); out.setUint16(32, ch * 2, true); out.setUint16(34, 16, true); w(36, 'data'); out.setUint32(40, n * ch * 2, true);
              const L = buf.getChannelData(0), R = buf.getChannelData(1);
              for (let i = 0; i < n; i++) { out.setInt16(44 + i * 4, Math.max(-1, Math.min(1, L[i])) * 32767, true); out.setInt16(46 + i * 4, Math.max(-1, Math.min(1, R[i])) * 32767, true); }
              let s = ''; const u = new Uint8Array(out.buffer); for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode.apply(null, u.subarray(i, i + 32768));
              return btoa(s);
            }""", [sec, ten])
            open(f"out/music_{name}.wav", "wb").write(base64.b64decode(b64))
            print("rendered", name)
    b.close()
print("errors", errs)
