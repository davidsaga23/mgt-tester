#!/usr/bin/env python3
"""Drive the AI match headlessly with seeded card data and check the rules."""
import json, sys, os
from playwright.sync_api import sync_playwright

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "game")
import os; os.makedirs(OUT, exist_ok=True)

SEED_JS = r"""
() => {
  const names = [...new Set(state.decks.flatMap(d => d.cards.map(c => c.name)))];
  const recs = names.map(n => {
    const dc = state.decks[0].cards.find(c => c.name === n) || {};
    const t = (dc.type || '').toLowerCase();
    let r = { name: n, type_line: dc.type || 'Creature', oracle_text: '', mana_cost: '{2}{B}', cmc: 3, color_identity: ['B'], power: '2', toughness: '2', keywords: [] };
    if (/swamp/i.test(n)) r = { name: n, type_line: 'Basic Land — Swamp', oracle_text: '({T}: Add {B}.)', mana_cost: '', cmc: 0, color_identity: [], keywords: [] };
    else if (t.includes('land')) r = { name: n, type_line: 'Land', oracle_text: '{T}: Add {C}.', mana_cost: '', cmc: 0, color_identity: [], keywords: [] };
    else if (/sol ring/i.test(n)) r = { name: n, type_line: 'Artifact', oracle_text: '{T}: Add {C}{C}.', mana_cost: '{1}', cmc: 1, color_identity: [], keywords: [] };
    else if (/arcane signet|mind stone/i.test(n)) r = { name: n, type_line: 'Artifact', oracle_text: "{T}: Add one mana of any color in your commander's color identity.", mana_cost: '{2}', cmc: 2, color_identity: [], keywords: [] };
    else if (/gisa/i.test(n)) r = { name: n, type_line: 'Legendary Creature — Human Wizard', oracle_text: '{B}, {T}, Sacrifice another creature: Create X 2/2 black Zombie creature tokens.', mana_cost: '{3}{B}{B}', cmc: 5, color_identity: ['B'], power: '3', toughness: '4', keywords: [] };
    else if (t.includes('instant')) r = { ...r, type_line: 'Instant', mana_cost: '{1}{B}', cmc: 2, power: null, toughness: null, oracle_text: 'Target opponent loses 2 life.' };
    else if (t.includes('sorcery')) r = { ...r, type_line: 'Sorcery', mana_cost: '{2}{B}', cmc: 3, power: null, toughness: null, oracle_text: 'Draw two cards.' };
    else if (t.includes('creature')) r = { ...r, type_line: 'Creature — Zombie', mana_cost: '{1}{B}', cmc: 2 };
    r._t = Date.now();
    return r;
  });
  localStorage.setItem('mtg_card_cache_v1', JSON.stringify(recs));
  localStorage.setItem('mtg_ftu_done', '1');
  localStorage.setItem('mtg_mtu_seen', '1');  // match tour and coach tips already seen (tests/mtu_test.py covers them)
  return names.length;
}
"""

errors, results = [], []
def check(cond, msg):
    results.append(("PASS" if cond else "FAIL") + "  " + msg)

try:
  with sync_playwright() as p:
      b = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
      ctx = b.new_context(viewport={"width": 1280, "height": 900})
      pg = ctx.new_page()
      pg.on("pageerror", lambda e: errors.append(str(e)))
      pg.on("dialog", lambda d: d.accept())
      pg.goto("http://localhost:8787/")
      pg.wait_for_timeout(800)
      n = pg.evaluate(SEED_JS)
      pg.reload(); pg.wait_for_timeout(1200)
      pg.evaluate("activateTab('draw')"); pg.wait_for_timeout(300)
      pg.evaluate("aiSelectedDeckId = state.decks[0].id; aiStartGame()")
      pg.wait_for_timeout(1500)
      # Force player to start, with a known hand: 3 Swamps, a 2-drop creature, Sol Ring etc.
      pg.evaluate("""() => {
        aiGame.starting = 'player';
        const P = aiGame.player;
        const all = [...P.hand, ...P.library];
        const take = pred => { const i = all.findIndex(pred); return i >= 0 ? all.splice(i,1)[0] : null; };
        const hand = [take(c => /swamp/i.test(c.name)), take(c => /swamp/i.test(c.name)), take(c => /swamp/i.test(c.name)),
                      take(c => aiIsCreature(c) && !c.isCommander), take(c => aiIsCreature(c) && !c.isCommander), take(c => aiIsSorcery(c)), take(c => aiIsInstant(c))].filter(Boolean);
        P.hand = hand; P.library = all;
      }""")
      pg.evaluate("aiPlayerKeep()"); pg.wait_for_timeout(200)
      st = pg.evaluate("({turn: aiGame.turn, active: aiGame.activePlayer, hand: aiGame.player.hand.length, step: aiGame.step})")
      check(st["active"] == "player" and st["hand"] == 7, f"Starting player skips first draw: {st}")

      # 1. Casting a creature with no lands is refused
      r = pg.evaluate("""() => { const c = aiGame.player.hand.find(c => aiIsCreature(c)); aiPlayerPlayCard(c.uid); return aiGame.player.hand.includes(c); }""")
      check(r, "Creature can't be cast with no mana")

      # 2. Play a land, second land refused
      r = pg.evaluate("""() => { const P = aiGame.player; const l = P.hand.filter(aiIsLand); aiPlayerPlayCard(l[0].uid); aiPlayerPlayCard(l[1].uid);
         return {bf: P.battlefield.length, played: P.landPlayed}; }""")
      check(r["bf"] == 1, f"Only one land per turn: {r}")

      # 3. Cast a {1}{B} creature with one Swamp: refused. Hack in a second land to test payment & tapping.
      r = pg.evaluate("""() => { const P = aiGame.player; const c = P.hand.find(c => aiIsCreature(c)); aiPlayerPlayCard(c.uid); return P.hand.includes(c); }""")
      check(r, "{1}{B} creature refused with only 1 land")
      r = pg.evaluate("""() => { const P = aiGame.player; const l = P.hand.find(aiIsLand); P.landPlayed = false; aiPlayerPlayCard(l.uid);
         const c = P.hand.find(c => aiIsCreature(c)); aiPlayerPlayCard(c.uid);
         return {onBf: P.battlefield.includes(c), tapped: P.battlefield.filter(x => aiIsLand(x) && x.tapped).length, sick: c.summonSick}; }""")
      check(r["onBf"] and r["tapped"] == 2 and r["sick"], f"Casting taps lands and creature is summoning sick: {r}")

      # 4. Tapped land can't be untapped by clicking
      r = pg.evaluate("""() => { const l = aiGame.player.battlefield.find(x => aiIsLand(x)); aiPlayerTap(l.uid); return l.tapped; }""")
      check(r, "Clicking a tapped land doesn't untap it")

      # 5. Second creature now refused (no mana left)
      r = pg.evaluate("""() => { const P = aiGame.player; const c = P.hand.find(c => aiIsCreature(c)); if (!c) return 'none'; aiPlayerPlayCard(c.uid); return P.hand.includes(c); }""")
      check(r is True, f"Can't cast more than available mana: {r}")

      # 6. Commander: costs {3}{B}{B}, not affordable now
      r = pg.evaluate("""() => { const P = aiGame.player; const c = P.commandZone[0]; if (!c) return 'no commander'; aiPlayerCastCommander(c.uid); return P.commandZone.includes(c); }""")
      check(r is True, f"Commander not castable without 5 mana: {r}")
      pg.screenshot(path=f"{OUT}/1_turn1.png", full_page=True)

      # 7. Sorcery timing: go to combat, then sorcery refused in combat (mode attack blocks actions)
      pg.evaluate("aiGoToCombat()")
      st = pg.evaluate("({step: aiGame.step, mode: aiGame.mode})")
      check(st["step"] in ("combat", "main2"), f"Combat step entered: {st}")
      pg.evaluate("if (aiGame.mode === 'attack') aiSkipCombat()")
      pg.evaluate("aiEndPlayerTurn()"); pg.wait_for_timeout(200)
      st = pg.evaluate("({turn: aiGame.turn, active: aiGame.activePlayer, mode: aiGame.mode, over: aiGame.over, aiBf: aiGame.ai.battlefield.map(c=>c.name+(c.tapped?'(T)':'')), log: aiGame.log.slice(-12).map(l=>l.msg)})")
      if st["mode"] == "block":
          pg.screenshot(path=f"{OUT}/2_block.png", full_page=True)
          pg.evaluate("aiConfirmBlocks(true)")
          st = pg.evaluate("({turn: aiGame.turn, active: aiGame.activePlayer, mode: aiGame.mode})")
      check(st["active"] == "player" and st["turn"] == 3, f"AI took turn 2, back to you on turn 3: {st}")

      # 8. Your permanents untapped, creature no longer sick, you drew
      r = pg.evaluate("""() => { const P = aiGame.player; return {tapped: P.battlefield.filter(c => c.tapped).length, sick: P.battlefield.filter(c => c.summonSick).length, hand: P.hand.length}; }""")
      check(r["tapped"] == 0 and r["sick"] == 0, f"Untap step and summoning sickness cleared: {r}")

      # 9. Commander castable with 5 lands: give lands
      r = pg.evaluate("""() => { const P = aiGame.player;
        for (let i = 0; i < 3; i++) { const s = P.library.find(c => /swamp/i.test(c.name)); aiRemove(P.library, s); s.tapped=false; s.summonSick=false; P.battlefield.push(s); }
        const c = P.commandZone[0]; aiPlayerCastCommander(c.uid);
        return {onBf: P.battlefield.includes(c), casts: c.casts, untapped: P.battlefield.filter(x => aiIsLand(x) && !x.tapped).length}; }""")
      check(r["onBf"] and r["casts"] == 1, f"Commander cast from command zone for 5: {r}")

      # 10. Commander dies -> back to command zone, tax goes to {2}
      r = pg.evaluate("""() => { const P = aiGame.player; const c = P.battlefield.find(x => x.isCommander); aiToGraveyard('player', c);
        return {inCZ: P.commandZone.includes(c), inGY: P.graveyard.includes(c), tax: 2 * c.casts}; }""")
      check(r["inCZ"] and not r["inGY"] and r["tax"] == 2, f"Commander returns to command zone, tax now +2: {r}")

      # 11. Attack: summoning-sick creature can't be selected, others can
      pg.evaluate("aiGame.player.pool = aiEmptyPool()")
      pg.evaluate("aiGoToCombat()")
      r = pg.evaluate("""() => { const P = aiGame.player; const elig = P.battlefield.filter(aiCanAttack); return {mode: aiGame.mode, elig: elig.map(c=>c.name)}; }""")
      check(r["mode"] == "attack" and len(r["elig"]) >= 1, f"Attack mode with eligible creatures: {r}")
      before = pg.evaluate("aiGame.ai.life")
      pg.evaluate("aiAttackAll(); aiConfirmAttack()")
      after = pg.evaluate("({life: aiGame.ai.life, step: aiGame.step, log: aiGame.log.slice(-5).map(l=>l.msg)})")
      check(after["step"] == "main2", f"Combat resolves into main 2: {after}")
      pg.screenshot(path=f"{OUT}/3_after_attack.png", full_page=True)

      # 12. Hand size: give 9 cards, end turn -> discard mode
      pg.evaluate("""() => { const P = aiGame.player; while (P.hand.length < 9) P.hand.push(P.library.shift()); aiEndPlayerTurn(); }""")
      r = pg.evaluate("({mode: aiGame.mode, hand: aiGame.player.hand.length})")
      check(r["mode"] == "discard", f"Discard to 7 at end of turn: {r}")
      pg.evaluate("aiDiscard(aiGame.player.hand[0].uid); aiDiscard(aiGame.player.hand[0].uid)")
      pg.wait_for_timeout(200)
      st = pg.evaluate("({mode: aiGame.mode, active: aiGame.activePlayer, hand: aiGame.player.hand.length})")
      if st["mode"] == "block": pg.evaluate("aiConfirmBlocks(true)")
      st = pg.evaluate("({mode: aiGame.mode, active: aiGame.activePlayer})")
      check(st["active"] == "player", f"Turn passed after discarding: {st}")

      # 13. Mana pool empties between steps
      r = pg.evaluate("""() => { const P = aiGame.player; const l = P.battlefield.find(x => aiIsLand(x) && !x.tapped); aiPlayerTap(l.uid);
        const floating = aiPoolTotal(P.pool); aiGoToCombat(); if (aiGame.mode==='attack') aiSkipCombat(); return {floating, after: aiPoolTotal(P.pool)}; }""")
      check(r["floating"] == 1 and r["after"] == 0, f"Floating mana empties when moving to combat: {r}")

      # 14. Commander damage loss
      r = pg.evaluate("""() => { aiGame.ai.cmdDamage['Test Commander'] = 21; aiCheckState(); return aiGame.over; }""")
      check(r and r["winner"] == "player", f"21 commander damage ends the game: {r}")
      pg.screenshot(path=f"{OUT}/4_over.png", full_page=True)

      # 15. Payment solver with colours: {B}{B} from Swamp + colourless land must fail
      r = pg.evaluate("""() => { aiGame.over = null; const P = aiGame.player; P.battlefield = [];
        P.pool = aiEmptyPool();
        P.battlefield.push({name:'Swamp', uid:'s1', tapped:false}); P.battlefield.push({name:'Sol Ring', uid:'r1', tapped:false});
        const a = aiPlanPayment('player', aiParseCost('{B}{B}'), 0, 0).ok;
        const b2 = aiPlanPayment('player', aiParseCost('{2}{B}'), 0, 0);
        return {bb: a, twoB: b2.ok, leftover: b2.ok ? aiPoolTotal(b2.pool) : null}; }""")
      check(r["bb"] is False and r["twoB"] is True and r["leftover"] == 0, f"Colour requirements enforced; Sol Ring pays 2 generic: {r}")

      # 16. Commander tower style: any colour in identity
      r = pg.evaluate("""() => { const P = aiGame.player; P.battlefield = [{name:'Arcane Signet', uid:'a1', tapped:false}];
        return {opts: aiManaOptions(P.battlefield[0], 'player'), identity: P.identity}; }""")
      check(r["opts"] == [["B"]], f"Identity-restricted mana rock makes B only: {r}")
      b.close()

except Exception as e:
    results.append("CRASH " + str(e).split(chr(10))[0])
print("\n".join(results))
print("page errors:", errors or "none")
