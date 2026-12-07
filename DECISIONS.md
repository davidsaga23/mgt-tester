# Decisions

Architecture and product decisions for the MTG Commander Knowledge Base, with the reasoning
at the time. Newest at the bottom. Dates are 2026-12-06 unless noted.

## D1 · One HTML file, no build step
The whole frontend is `index.html` (vanilla JS, inline CSS). It deploys as a single file over
FTP and can be opened from disk. The file is large (about 5,500 lines) but there is no
toolchain to maintain, and every feature so far fit the model. Revisit if two people need to
edit the frontend at the same time or the file passes ~10k lines (see ROADMAP).

## D2 · PHP backend on the existing cPanel host
The site already lived on cPanel at `mtg.davidsaga.com`. PHP 8.3, MySQL and curl were there,
so the API is plain PHP in `api/` with no Composer dependencies, raw curl for Scryfall and
the Anthropic API, and PDO for MySQL. Cheaper and simpler than a second host. The trade-off
is no local PHP for development: changes are verified by deploying and calling the live
endpoints (`curl --resolve` works even when DNS is down).

## D3 · Deploy on every push to `main` over FTPS
GitHub Actions (`.github/workflows/deploy.yml`) uploads changed files in about ten seconds.
`.md`, `.github/` and `.claude/` never deploy. Work goes straight to `main`; there is no
staging environment. Acceptable for a personal app with one or two developers.

## D4 · Server secrets come from repository secrets, not from files on the server
`api/config.php` is generated during deploy by `.github/scripts/write-config.py` from
`DB_NAME`, `DB_USER`, `DB_PASS`, `ANTHROPIC_API_KEY`, `APP_PASSCODE` (and optional repository
variables). Nobody edits files in cPanel, the secrets never pass through chat or git, and
rotating a key is one `gh secret set` plus a deploy. If `DB_NAME` is unset no config is
written and the API runs as a plain Scryfall proxy.

## D5 · Every endpoint degrades without the database
`cards.php`, `identify.php`, `compare.php` and `precons.php` work with no `config.php`;
they just skip caching. The frontend probes `health.php` on load and chooses: server cache,
server proxy, or direct Scryfall. This kept the app usable through the whole setup period
and still covers a broken DB today.

## D6 · Card data layer: one normalized record, cache in three places
Scryfall cards are flattened to a small record (name, type line, oracle text, cost, images,
price, legality) by `normalize_scryfall()` in PHP and `normalizeScryfall()` in JS so both
sides speak the same shape. Records are cached in MySQL (24 h, prices refresh), in memory,
and in `localStorage` (capped at 800, 24 h). Thumbnails come from Scryfall's image CDN once
the record is known, resolved in one batch, because the API image redirect is rate-limited
and left thumbnails blank.

## D7 · Photo identification through the Anthropic API with structured output
`identify.php` sends one downsized photo with a JSON schema and asks for exact English card
names, then resolves each name through the Scryfall cache (exact, then fuzzy). The model
reads the picture; Scryfall is the source of truth for what a card is. Model is configurable;
it started on Claude Opus 5 and was switched to Claude Sonnet 5 for cost. Guarded by an
optional passcode (`X-App-Key`) and a per-IP hourly limit, because every call costs credit.

## D8 · Accounts are token based, state is one document per user
`auth.php` issues 64-hex tokens (180-day sliding expiry) sent as `X-Auth-Token`; passwords
use `password_hash`. `state.php` stores the user's whole app state (decks, inventory,
wishlist) as one versioned JSON document, with `409` and the server copy on conflicts. The
browser keeps the same document in `localStorage` as a working cache, so the app is instant
and works offline, and newer server data is adopted when the tab regains focus. Chosen over
per-row tables because the state is small (tens of KB), the client already had the document
model, and last-write-wins is fine for one person on two devices. Revisit if decks are ever
edited collaboratively.

## D9 · Deck sharing by short ID, snapshots refreshed on every save
A shared deck gets an 8-character ID (`A-Z2-9`). The snapshot is rewritten every time the
owner's state is saved, so the link always shows the latest version without the owner
doing anything. Anyone with the ID can view, compare against or import the deck; nothing
else about the owner is exposed beyond username and display name.

## D10 · Sign-up is invite only
Open registration would let strangers run up the Anthropic bill. An admin (`users.is_admin`)
creates single-use invite links from `/admin/`; `auth.php` requires a valid invite to
register. The admin flag is re-read from the database on every request.

## D11 · Phone-first navigation with the camera in the middle
On phones the tabs form a fixed bottom bar with the camera button on the centre line
(order: My Deck, Inventory, camera, Compare, Search, More). Less-used sections (Test Draw,
Keywords, Rules, Wishlist) live under More. The bar was briefly collapsible; it is now
always open because dragging to reveal it tested badly.

## D12 · Design language
Dark "glass" theme: system font stack, hairline borders, 14–20 px radii, translucent
blurred header, restrained violet/gold accents, subtle motion, and a hero treatment for the
commander. Class names were kept through the restyle so no JavaScript had to change.

## D13 · Precon lists from MTGJSON, not Scryfall
Scryfall has no decklists. MTGJSON publishes every official precon (206 Commander decks)
with CORS enabled. `precons.php` proxies and caches the index (7 days) and each deck
(30 days) in MySQL; the frontend falls back to MTGJSON directly if the API is down.

## D14 · Whole-deck scanning uses spreads, not tiles
A photo may contain a 3 × 3 spread; the model lists every card it sees and each becomes a
row to confirm. Photos are sent at 1600 px so names stay legible. Server-side tiling was
considered and deferred until real spreads show the model struggling.
