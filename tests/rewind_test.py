"""Rewind and learning mode (Dec 28): a light copy of the board is kept at every log line; the viewer steps through
the game with plain-words explanations and shows what changed; 'Back to now' leaves the game untouched; learning
mode opens by itself on new events; 'Ask Claude why' calls api/explain.php."""
from playwright.sync_api import sync_playwright
import json, re
exec(open('game_test.py').read().split('errors, results')[0])
LOOP = open('soak.py').read().split('LOOP = r"""')[1].split('"""')[0]
errs, bad = [], []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)
asked = []
def explain(route):
    asked.append(json.loads(route.request.post_data or '{}'))
    route.fulfill(body=json.dumps({"ok": True, "answer": "Because its toughness was 2 and it took 3 damage."}), content_type='application/json')
def start(pg):
    pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1300)
    pg.evaluate("aiGame.starting='player'; aiPlayerKeep()"); pg.wait_for_timeout(300)
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_context(viewport={"width": 1366, "height": 820}, service_workers='block').new_page()
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("dialog", lambda d: d.accept())
    pg.route(re.compile(r".*/api/explain\.php.*"), explain)
    pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
    pg.evaluate("localStorage.removeItem('mtg-learn')")
    start(pg)
    pg.evaluate(LOOP)
    pg.evaluate("arFxClear()")
    r = pg.evaluate("({ lines: aiGame.log.length, snaps: (aiGame.snaps || []).filter(Boolean).length })")
    ok(r['lines'] > 20 and r['snaps'] == r['lines'], f"every log line has a board copy: {r}")
    bad_expl = pg.evaluate("aiGame.log.map((l, i) => { try { const [t, x] = rvExplain(l.msg, i); return t && x ? null : l.msg; } catch (e) { return 'ERR ' + l.msg + ' ' + e.message; } }).filter(Boolean)")
    ok(not bad_expl, f"every step gets an explanation: {bad_expl[:3]}")
    before = pg.evaluate("JSON.stringify({ l: [aiGame.player.life, aiGame.ai.life], bf: aiGame.player.battlefield.map(c => c.uid), turn: aiGame.turn, log: aiGame.log.length })")
    pg.evaluate("rvOpen(aiGame.log.findIndex(l => l.turn === 3))"); pg.wait_for_timeout(300)
    r = pg.evaluate("({ open: !!document.getElementById('rvView'), chip: document.querySelector('.rv-turns button.on')?.textContent, line: document.querySelector('.rv-line')?.textContent })")
    ok(r['open'] and r['chip'] == 'T3', f"Rewind opens on the chosen turn: {r}")
    n0 = pg.evaluate("rv.pos"); pg.evaluate("rvStep(1)"); 
    ok(pg.evaluate("rv.pos") == n0 + 1, "Next goes one step forward")
    k = pg.evaluate("rv.steps.findIndex(i => / dies$/.test(aiGame.log[i].msg))")
    if k > 0:
        pg.evaluate(f"rv.pos = {k} - 1; rvDraw(false); rvStep(1)"); pg.wait_for_timeout(150)
        r = pg.evaluate("({ gone: document.querySelectorAll('.rv-card.gone').length, tag: document.querySelector('.rv-card.gone .rv-tag')?.textContent, title: document.querySelector('.rv-explain b')?.textContent })")
        ok(r['gone'] >= 1 and r['tag'] == 'Died' and r['title'] == 'A creature dies', f"a death step shows the card leaving, tagged Died, with its explanation: {r}")
    every, key = pg.evaluate("(() => { const p = rvPrefs(); rvSavePrefs({ ...p, every: true }); const a = rvSteps().length; rvSavePrefs({ ...p, every: false }); return [a, rvSteps().length]; })()")
    ok(every > key > 0, f"'Every event' shows more steps than 'Key moments': {every} vs {key}")
    pg.evaluate("auth = { token: 'x', user: { username: 'tester', display_name: 'Tester' } }")
    pg.click(".rv-ask"); pg.wait_for_timeout(400)
    r = pg.evaluate("document.querySelector('.rv-answer')?.textContent")
    ok(r and r.startswith('Because') and asked and asked[-1].get('step') and isinstance(asked[-1].get('before'), list) and asked[-1].get('game'), f"Ask Claude why shows Claude's answer: {r}")
    pg.click(".rv-now"); pg.wait_for_timeout(200)
    after = pg.evaluate("JSON.stringify({ l: [aiGame.player.life, aiGame.ai.life], bf: aiGame.player.battlefield.map(c => c.uid), turn: aiGame.turn, log: aiGame.log.length })")
    ok(after == before and not pg.evaluate("!!document.getElementById('rvView')"), "Back to now closes it and the game is exactly as it was")
    # learning mode: after your turn ends, the AI's turn is walked through
    pg.evaluate("aiEndGame()"); pg.wait_for_timeout(200)
    pg.evaluate("localStorage.setItem('mtg-learn', JSON.stringify({ learn: true, every: false }))")
    start(pg); pg.wait_for_timeout(900)
    if pg.evaluate("!!document.getElementById('rvView')"): pg.evaluate("rvClose()"); pg.wait_for_timeout(100)
    pg.evaluate("aiEndPlayerTurn(); if (aiGame.step === 'main2' && aiGame.endAck) aiEndPlayerTurn();"); pg.wait_for_timeout(1400)
    r = pg.evaluate("({ open: !!document.querySelector('#rvView.learning'), title: document.querySelector('.rv-title')?.textContent, line: document.querySelector('.rv-line')?.textContent, active: aiGame.activePlayer })")
    ok(r['open'] and r['title'] == 'Learning mode' and r['active'] == 'player', f"learning mode opens on the AI's turn once it's your turn again: {r}")
    pg.evaluate("rv.pos = rv.steps.length - 1; rvDraw(false)")
    ok(pg.evaluate("document.querySelector('.rv-nav .primary').textContent") == 'Continue playing', "the last step offers Continue playing")
    pg.click(".rv-nav .primary"); pg.wait_for_timeout(1200)
    ok(not pg.evaluate("!!document.getElementById('rvView')") and pg.evaluate("aiGame.learnSeen === aiGame.log.length - 1"), "Continue closes it and it doesn't reopen on the same events")
    pg.evaluate("localStorage.removeItem('mtg-learn')")
    b.close()
print("errors", errs)
if errs: print("FAIL page errors: " + "; ".join(errs[:3]))
