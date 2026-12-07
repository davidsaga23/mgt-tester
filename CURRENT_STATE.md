# Current state

Snapshot as of 2026-12-06 (evening). Live at https://mtg.davidsaga.com, deployed from `main`.

## What a user can do today

**Decks**
- Several named decks with a switcher; new decks start from an official Commander precon
  (206 available), the built-in Wretched Ranks list, or empty.
- Rename, duplicate, delete, export (plain decklist), import (pasted list), description,
  find-as-you-type search, filters (type, mana value, color, rarity), set any card as
  commander, one-step swap with an inventory card, strategy guide panel.
- Cost tracking: what each card and the whole deck cost.
- Share a deck: 8-character ID, Copy Deck URL, native share sheet on phones; stop sharing.

**Cards in and out**
- Inventory (owned, not in the active deck) and Wishlist (to buy, with Scryfall prices and a
  running total; "Got it" moves a card over).
- Search Scryfall with color filters; take a photo or upload one to identify a card.
- Scan: photograph cards singly or as a 3 × 3 spread; every card found is a row to confirm;
  add all to deck, inventory or wishlist; basic-lands quick-add; "Scan deck" guide.
- Card popup: image, oracle text with mana/tap icons, price, legality, prev/next, swipe.
- Test Draw: opening hands and mulligans from the active deck.

**Compare**
- Two of your decks, or your deck against another player's by ID (or `?deck=ID` link).
  Claude writes the comparison; it can be downloaded or shared as a PDF. A shared deck can
  also be imported as a copy.

**Profiles**
- Create a profile with an invite link; sign in on any device and decks, inventory and
  wishlist follow you. Header dot shows sync state. Admin panel at `/admin/` for invites.

**Reference**: Keywords, Rules (under More).

## Architecture in one paragraph
`index.html` (vanilla JS) talks to `api/*.php` on cPanel. MySQL caches Scryfall cards and
searches, stores user state, sessions, shared decks, invites and lookups. External services:
Scryfall (card data and images), Anthropic API (photo identification, deck comparison),
MTGJSON (precon lists). GitHub Actions deploys on push and writes `api/config.php` from
repository secrets. Details in DECISIONS.md and README.md.

## Endpoints
| File | Purpose |
|---|---|
| `health.php` | capability probe + counts (cards cached, users, states, shares) |
| `cards.php` | exact / fuzzy / search / batch card lookups, MySQL-cached |
| `identify.php` | photo → card names (Anthropic, structured output) → Scryfall |
| `compare.php` | two decks → structured comparison (Anthropic) |
| `auth.php` | register (invite) / login / logout / me / invite lookup |
| `state.php` | GET/POST the user's whole state, versioned |
| `decks.php` | share / unshare / mine / public GET by ID |
| `precons.php` | Commander precon index and decklists (MTGJSON, cached) |
| `admin.php` | invites and players, admins only |

## Database tables (auto-created)
`cards`, `search_cache`, `rate_limits`, `lookups`, `users`, `sessions`, `user_state`,
`shared_decks`, plus the invites table from the admin feature.

## Configuration
Repository secrets: `FTP_SERVER`, `FTP_USERNAME`, `FTP_PASSWORD`, `DB_NAME`, `DB_USER`,
`DB_PASS`, `ANTHROPIC_API_KEY`, `APP_PASSCODE`. Optional variables: `ANTHROPIC_MODEL`
(default `claude-sonnet-5`), `IDENTIFY_LIMIT_PER_HOUR` (60), `CARD_TTL_HOURS`,
`SEARCH_TTL_HOURS`.

## Verified
- All API endpoints on the live server with valid, invalid and unauthenticated requests.
- Cache hits for name, search and batch lookups; precon list served from cache in ~0.3 s.
- The first real profile was created on 2026-12-06 and its state saved and shared.
- Frontend flows in the browser pane at desktop and phone widths: decks, swap, filters,
  wishlist, scan rows and batch add, precon creation, More menu, profile sheet, PDF export.

## Not yet verified with real use
- Photo identification of a 3 × 3 spread on a phone (single cards work).
- Deck comparison output quality on Claude Sonnet 5 (it was built on Opus 5).
- Two devices editing while offline, then reconnecting (last-write-wins by design).

## Known limitations
- No local PHP: backend changes are tested by deploying.
- One state document per user: no per-deck permissions, no collaborative editing.
- Strategy guide content is still the Wretched Ranks text for every deck.
- `index.html` is a single large file; see ROADMAP for splitting.
- Thumbnails depend on Scryfall's CDN being reachable.
