# The AI opponent: how it decides

This file documents the AI match opponent in plain language. The rules themselves live in code in `index.html`
(function names in brackets) and in `api/ai_opponent.php`; this page is the readable reference. **When you change how
the AI decides, update this file in the same commit.**

There are three opponent strengths, chosen in the AI deck picker under *Opponent strength* (saved in the browser as
`mtg_ai_level`): **Classic**, **Smart** (Claude Haiku) and **Smart+** (Claude Sonnet for key moves, Haiku for the rest).

The game engine is always the referee. Neither AI can make an illegal move: the engine lists what is legal, applies
costs, targets and timing, and resolves everything.

---

## 1. Classic AI (rules of thumb, free, no network)

### Mulligan (`aiMulliganAI`)
- Keeps an opening hand with **2 to 5 lands**; otherwise mulligans (London mulligan), **at most twice**.
- After a second mulligan it puts its **most expensive non-land card** on the bottom.

### Land drop (`aiPlayBestLand`)
- Plays one land per turn: the one that adds a **colour its hand and commander need but it doesn't have yet**.
- Slight preference for lands that enter **untapped**.

### Main phase casting (`aiCastLoop`)
1. Lists everything it could cast: hand, commander from the command zone, cards playable from exile,
   graveyard casts (flashback and similar), and copies of the spells of its **prepared** creatures.
2. Drops anything it **can't pay for**, that has **no legal target**, or whose extra costs it can't meet.
3. **Board wipes** (`aiWipeImpact`): adds up what each side would lose and only casts the wipe when **you lose more**.
4. **Holds targeted instants** (removal, counterspells) for your turn, and keeps enough mana open for the cheapest
   one when it has 4+ mana.
5. Casts the **most expensive remaining option first** (creatures get a small tie-break bonus), lets the spell resolve,
   then repeats until nothing is left. X spells use the largest X it can pay.
6. **Paying**: it taps free mana sources first, then uses rocks that cost mana to activate (Signets, Orb of
   Dragonkind) when the free ones aren't enough. Mana with a spending limit (the Orb's "only for Dragons") is only
   counted for the spells or abilities it allows, and is spent first on those.

### Activated abilities (`aiAIUseAbilities`)
Uses its abilities when they're available, with brakes:
- It won't sacrifice a mana rock (including rocks with a mana cost, like Signets) or land for value until it has
  **7 (rocks) or 6 (lands) lands**.
- When an effect lets it look at the top cards and take one that fits ("you may reveal a Dragon card from among them"),
  it takes the one with the highest mana value.
- It only feeds sacrifice costs with **tokens and non-creatures**, unless the ability makes tokens.
- It won't pay life below **12**, and won't discard with fewer than **4 cards** in hand.
- It equips Equipment that isn't already on one of its creatures.
- It also uses abilities that work **from its graveyard** ("return this card from your graveyard to the battlefield",
  Razorlash Transmogrant) whenever it can pay, including any cost discount the card allows.
- **Boast** (Baron Helmut Zemo): uses it after combat when the creature attacked. For the "exile black cards with 15
  black mana symbols" cost it exiles the cards with the most symbols first, just enough to reach 15, then casts the
  copies with the highest mana value first (up to three).

### Attacking (`aiAICombat`)
- Attacks with **everything** when its total power is lethal.
- Otherwise a creature attacks unless one of your untapped blockers could **kill it and survive**.
- Indestructible creatures always attack. Vigilance creatures stay untapped.
- A **menace** creature attacks when you have fewer than two untapped creatures that could block it.
- A **0-power** creature normally stays home, except one with pack tactics (Minion of the Mighty) when its other
  ready attackers add up to the power the card asks for.

### Blocking your attack (`aiChooseBlocksAI`)
For each attacker, strongest first:
1. Block with a creature that **kills it and survives**; otherwise
2. one that **survives**; otherwise
3. a **trade**: a blocker that kills it and costs no more than the attacker.
4. **Chump block** (smallest creature) only when the incoming damage would be **lethal**.
- It doesn't block menace attackers.

### Responding during your turn
- **Counterspells** (`aiAIRespond`): counters your spell if it costs **3+**, is your **commander**, or targets the
  AI's things.
- **Held removal** (`aiAICastHeldInstant`): fires at your attackers, or at the end of your turn.

### Choices inside effects
- **Targets** (`aiAutoTarget`): harmful effects hit **your most valuable** permanent; helpful ones go on its own
  best. A general "target creature" is never turned on its own creatures. When a card forces it to hit its own
  ("target creature you control"), it picks its **least valuable** one, tokens first.
- **Value score** (`aiPermValue`): power + toughness + mana value, plus 6 for a commander.
- **Sacrifice** (`aiSacrificeAction`): gives up its weakest permanents first.
- **Discard** (`aiLeastUseful`): spare lands first once it has enough, then its cheapest spells. Never its commander.
  Random only when the card says "at random".
- **Ward** (`aiWardResolve`): when its spell or ability hits your ward creature, it pays life only if it keeps more
  than 5 life above the cost, discards if it has the cards (its least useful), and pays mana whenever it can.
  Otherwise its spell is countered.
- **"Pay any amount of {R}"** (Leyline Tyrant, `aiOptionalPay`): pays all the red it can make.
- **Hideaway** (`aiHideaway`): hides its most expensive nonland card among the cards it looks at.
- **Extra combat costs** ("you may pay {5}{R}{R}", Hellkite Charger): pays whenever it can, like other optional costs.
- **Modes in triggers** (`aiPickMode`): same scoring as modal spells; a mode that does nothing in a one-on-one game
  ("4 damage to each other opponent") is picked only when nothing better is left. Modes already chosen this turn
  ("choose one that hasn't been chosen this turn", Parapet Thrasher) and modes with no legal target are skipped.
- **Copies** ("become a copy of any creature", Cursed Mirror, `aiCloneOnEntry`): copies the most valuable creature on
  the battlefield, yours or its own.
- **"Any number" choices** (`aiAnyNumberPick`, The Elder Dragon War chapter II, God-Eternal Bontu): discards spare
  lands once it has 7 out (counting the lands it keeps in hand) and spells costing more than its lands + 3; sacrifices
  lands beyond 8, noncreature tokens other than Treasures, and token creatures with power 1 or less. Then draws that many.
- **Sagas with read ahead** (`aiSagaEnter`): always starts at chapter I.
- **"Choose X or Y" as it enters** (Outpost Siege, `aiChooseModeOnEntry`): picks the first option (Khans).
- **"You may put it into its owner's library third from the top"** (God-Eternals): always does.
- **"Put a Dragon creature card from your hand onto the battlefield tapped and attacking"** (Minion of the Mighty,
  `aiPutFromHand`): always does, with its most valuable fitting card.
- **Connive** (`aiConnive`): discards its least useful card, like other discards.

### Known weaknesses
- No look-ahead: it decides one step at a time.
- No hand reading or bluffing; it doesn't play around your tricks.
- Value is a score, not a plan: it doesn't know its deck's combos or synergies.

---

## 2. Smart opponent

Needs the paid Claude plan (or the shared passcode). A game counts once against its own monthly allowance (60 Smart and
40 Smart+ games by default, changed on the admin page). When the Smart+ games run out, the game plays as Smart; when
both run out, or the player's monthly fair-use ceiling is reached, the classic AI plays the game.
 (Claude picks among legal moves)

Front end: `aiSmartMain`, `aiSmartAttackers`, `aiSmartBlocks`, `aiSmartAsk`, `aiSmartState`. Server: `api/ai_opponent.php`.

- **Decision points:** what to cast next in the main phase (or stop), which creatures attack, how to block.
  Everything else (mulligans, lands, abilities, targets, responses) still uses the classic rules above.
- **What Claude sees** (`aiSmartState`): turn and step, both life totals, commander damage, the AI's hand,
  both battlefields with card texts (up to 160 characters for permanents, 320 for the AI's hand and its choices),
  power and toughness, and tapped state, graveyard counts plus the 5 most recent cards, and library sizes. **Your hand is never sent, only how many cards you hold.**
- **What it returns:** an option id from the list, attacker ids, or blocker and attacker pairs, plus a one-sentence
  reason that appears on the board and in the log ("AI's thinking: …").
- **Validation:** anything not in the legal list is ignored (unknown ids, illegal blocks, menace with one blocker).
- **Fallback:** a slow (over 20 s) or failed answer falls back to the classic decision. After two failures in a game,
  or on a limit or no-key error, Smart pauses for that game.
- **Models:** Smart uses `claude-haiku-5-5` for every decision. Smart+ uses `claude-sonnet-5-6` for the moves that
  shape the game: every block, attacks with two or more possible attackers, and the first choice of each main phase
  when there are two or more spells to choose from (the front end sends `first: true` for it). The rest of the phase
  and one-creature attacks use Haiku. This keeps about 65% of Smart+ decisions on Sonnet and costs about 40% less.
  The instructions part of the prompt is marked for caching. Every call's real tokens and cost are logged (`claude_calls`).
- **Limits:** signed-in users only; 600 decisions per user per day (3,000 for admins). Uses the server's Anthropic key
  (`config['anthropic']['api_key']`, the same one the deck comparison uses).

---

## 3. Game records (built 24 Dec 2026, groundwork for learning)
- Every AI match that ends (or that you leave after turn 3) is saved by `aiRecordGame` to `api/ai_games.php`
  (MySQL table `ai_games`): opponent strength at the start, winner, reason, turns, decks, commanders, final life,
  duration and the last 150 log lines (which include the Smart opponent's "AI's thinking" lines).
- Signed-in players only; 60 records per player per day. Your record per strength is shown in the AI deck picker.
- Admins can fetch full records with `GET api/ai_games.php?recent=N` and overall win rates with `?stats=1`.

## 4. Ideas not built yet
- **Learning from past games:** after 10 to 20 Smart games, have Claude read the records and keep a short, readable
  playbook (per commander, per matchup, mistakes to avoid) that the Smart opponent receives with its instructions.
  Track Smart's win rate before and after; remove lessons that make it worse.
- **Look-ahead for the classic AI:** simulate your likely blocks and responses before attacking.
