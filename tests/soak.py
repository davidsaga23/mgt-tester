from playwright.sync_api import sync_playwright
exec(open('game_test.py').read().split('errors, results')[0])
LOOP = r"""
() => {
  const notes = [];
  const unstick = () => { for (let k = 0; k < 40 && !aiGame.over; k++) {
      if (aiGame.mode === 'priority') arResolve();
      else if (aiGame.mode === 'block') aiConfirmBlocks(Math.random() < .5);
      else if (aiGame.mode === 'target') arCancelTarget();
      else if (aiGame.mode === 'choose') { const ch = aiGame.choosing; ch.sel = aiGame.player.battlefield.filter(ch.action.choose.test).slice(0, ch.need).map(c => c.uid); arConfirmChoose(); }
      else if (aiGame.mode === 'discard') aiDiscard(aiGame.player.hand[0].uid);
      else break; } };
  for (let t = 0; t < 30 && !aiGame.over; t++) {
    unstick();
    if (aiGame.over) break;
    if (aiGame.activePlayer !== 'player') { notes.push('stuck on AI turn, mode=' + aiGame.mode); break; }
    (aiGame.reminders || []).slice().forEach(() => { if (aiGame.reminders[0].actions?.length) aiApplyReminder(0); else aiDismissReminder(0); });
    const P = aiGame.player;
    const land = P.hand.find(c => aiIsLand(c)); if (land) aiPlayerPlayCard(land.uid);
    for (let k = 0; k < 6; k++) { const c = P.hand.find(x => arCanPlay(x) && !aiIsLand(x)); if (!c) break; aiPlayerPlayCard(c.uid); }
    if (P.commandZone[0] && arCanCastCommander(P.commandZone[0])) aiPlayerCastCommander(P.commandZone[0].uid);
    if (P.battlefield.some(aiCanAttack)) { aiGoToCombat(); if (aiGame.mode === 'attack') { aiAttackAll(); aiConfirmAttack(); } }
    unstick();
    aiEndPlayerTurn();
    if (aiGame.step === 'main2' && aiGame.endAck) { (aiGame.reminders||[]).length = 0; aiEndPlayerTurn(); }
    unstick();
    notes.push(`T${aiGame.turn} you ${P.life} ai ${aiGame.ai.life} yourBF ${P.battlefield.length} aiBF ${aiGame.ai.battlefield.length}`);
  }
  return {notes, over: aiGame.over, logTail: aiGame.log.slice(-6).map(l=>l.msg)};
}
"""
errs=[]
with sync_playwright() as p:
    b=p.chromium.launch(args=["--no-sandbox"])
    for lab,(w,h) in {"desktop":(1440,900),"mobile":(390,844)}.items():
        pg=b.new_page(viewport={"width":w,"height":h})
        pg.on("pageerror",lambda e,l=lab: errs.append(f"{l}: {e} @ {(e.stack or "")[:400]}")); pg.on("dialog", lambda d: d.accept())
        pg.goto("http://localhost:8787/"); pg.wait_for_timeout(500); pg.evaluate(SEED_JS); pg.reload(); pg.wait_for_timeout(1000)
        pg.evaluate("activateTab('draw')"); pg.evaluate("aiSelectedDeckId=state.decks[0].id; aiStartGame()"); pg.wait_for_timeout(1300)
        pg.evaluate("aiPlayerKeep()"); pg.wait_for_timeout(200)
        r=pg.evaluate(LOOP)
        print(lab, r["notes"][-3:], r["over"])
        pg.screenshot(path=f"out/{lab}_soak.png")
    b.close()
print("errors", errs)
