# MTG Commander Knowledge Base

A phone-friendly web app for learning and building Magic: The Gathering Commander decks,
built around the **Wretched Ranks** precon (Ghoulcaller Gisa, mono-black zombies).

Live: https://mtg.davidsaga.com

## What it does

- **My Deck** – multiple named decks with a switcher and a free-text description. Create,
  rename, duplicate, delete, export (plain decklist text) and import (paste a list from
  Moxfield, Archidekt, etc.). Find cards by typing, filter by type/mana/color/rarity, swap a
  card for one from the inventory in one step, set any legendary creature as commander.
  100-card check and type breakdown.
- **Inventory** – cards you own that aren't in the active deck. Swap cards in and out.
- **What you spent** – record one price for a precon bought as a sealed box (the *Cost*
  button on My Deck) and a price per card for singles. Scanned photos ask for the cost as
  they go into your inventory, prefilled with the Scryfall market price. The inventory
  header totals what you have invested across decks and singles.
- **Wishlist** – cards you want to buy, with Scryfall prices and a running total.
  "Got it" moves a card into your inventory or straight into the deck.
- **Compare** – pick two of your decks and Claude reads both lists, then reports how they
  differ, what each is good and bad at, and a few changes worth making.
- **Card Search** – Scryfall search with color filters, plus **Identify from photo**:
  snap a card with your phone and the server names it with Claude vision.
- **Scan** – batch intake: photograph cards singly or as a 3 × 3 spread (the camera button in
  the middle of the phone tab bar, or **Scan deck** on My Deck with step-by-step instructions).
  Every card found in a photo is listed to tick or untick, then added to the deck, inventory or
  wishlist at once. Basic lands have a quick-add box. Photos wait in the browser (IndexedDB)
  until added or removed.
- **New deck from a precon** – pick any official Commander precon (lists from MTGJSON via
  `api/precons.php`, cached in MySQL) and all 100 cards are filled in.
- **Test Draw** – shuffle the active deck and practice opening hands and mulligans.
- **Keywords / Rules / Strategy** – reference material.
- **Invites** – new profiles need an invitation link. Admins make and share them at
  `/admin/`.

My Deck and Inventory filter by type, mana value, color identity and rarity, and the card
preview has prev/next buttons that walk the list you opened it from.

- **Profiles** – create a profile (username + password) and your decks, inventory and wishlist
  are stored on the server and synced to every device you sign in on. Share a deck to get an
  8-character ID; anyone can paste it on their Compare tab (or open `?deck=ID`) to compare
  against it or import a copy. Shared decks always mirror your latest saved version.

Signed out, data stays in the browser (`localStorage`). Signed in, the server copy is the
source of truth and the browser keeps a working cache. Card data comes from Scryfall, cached
in MySQL by the PHP API.

On phones the tab bar is collapsed to just the camera button; drag it up (or tap the grabber)
for the rest of the tabs.

## Layout

```
index.html              the whole frontend (vanilla JS, no build step)
api/
  health.php            GET  – what the server can do; the app calls this on load
  cards.php             GET ?name= / ?q=,  POST {names:[…]} – card lookups with caching
  identify.php          POST image – photo → card names (Anthropic API) → Scryfall
  admin.php             GET/POST – invite links and players, for admins only
  compare.php           POST two decks – Claude explains how they differ
  auth.php              register / login / logout / me (token in X-Auth-Token)
  state.php             GET/POST the signed-in user's whole state (versioned)
  decks.php             share / unshare / list my shares / GET ?id= public deck
  precons.php           Commander precon index and decklists (MTGJSON, cached)
  compare.php           POST {decks:[…,…]} – two decklists → Claude → structured comparison
  bootstrap.php         shared config, MySQL cache, Scryfall client
  config.example.php    reference for config.php (generated from secrets on deploy)
  .htaccess             blocks direct access to config/bootstrap
.github/workflows/deploy.yml   FTPS deploy to cPanel on every push to main
```

The frontend works in three modes and picks one automatically on load:

| Mode | When | Behaviour |
|---|---|---|
| Direct Scryfall | no `api/` reachable (local file, API broken) | everything but photo lookup works |
| Server, no DB | `api/` deployed, no `config.php` or DB unreachable | same, requests proxied through PHP |
| Server cache | `config.php` with a working MySQL DB | repeat lookups served from MySQL; photo lookup and deck comparison if an Anthropic key is set |

## Invites and the admin panel

Anyone can use the app without signing in; a profile is only needed to sync across devices
and to share decks. Creating one needs an invitation, so the server stays yours.

- `/admin/` is the panel. It is a plain page that calls `api/admin.php`; all the enforcement
  is server side, and it shows nothing until an admin's token is accepted.
- An admin is a profile with `users.is_admin = 1`. The first profile on the server becomes
  one automatically, and an admin can promote or demote anyone else from the Players tab.
- An invite is one link for one profile: `https://mtg.davidsaga.com/?invite=<32 hex>`. It is
  claimed the moment somebody signs up with it, and the claim is a conditional update inside
  a transaction, so two people opening the same link cannot both get a profile. Links expire
  after `invite_valid_days` (30 by default) and can be cancelled while unused.
- The panel copies a link, opens WhatsApp with it, or hands it to the phone's share sheet.
  Nothing is emailed.
- Opening an invite link in the app opens the sign-up form with the invitation already
  attached. A used, expired or cancelled link says so instead.

## Deploying

Pushing to `main` runs `.github/workflows/deploy.yml`, which uploads changed files over
FTPS to the `/mtg` document root. Repo secrets `FTP_SERVER`, `FTP_USERNAME`, `FTP_PASSWORD`
must be set (they are). `.md` files and `.github/` are never uploaded; `api/config.php` is
generated from secrets during the run (see below).

## One-time server setup

1. **Database** – cPanel → *MySQL Databases*: create a database and a user, add the user to the
   database with *All privileges*. Note the full prefixed names (e.g. `cpaneluser_mtg`).
2. **Secrets** – the deploy workflow writes `api/config.php` on the server from repository
   secrets, so you never edit files in cPanel. From a terminal with the GitHub CLI logged in:

   ```bash
   gh secret set DB_NAME --repo davidsaga23/mgt-tester --body "cpaneluser_mtg"
   gh secret set DB_USER --repo davidsaga23/mgt-tester --body "cpaneluser_mtg"
   gh secret set DB_PASS --repo davidsaga23/mgt-tester        # prompts for the password
   ```

   Optional, for photo lookup and deck comparison:

   ```bash
   gh secret set ANTHROPIC_API_KEY --repo davidsaga23/mgt-tester   # prompts; key from platform.claude.com
   gh secret set APP_PASSCODE --repo davidsaga23/mgt-tester        # prompts; the app asks for it once per device
   ```

   Optional repository *variables* (`gh variable set NAME --body VALUE`): `ANTHROPIC_MODEL`
   (default `claude-sonnet-5`), `IDENTIFY_LIMIT_PER_HOUR` (60), `COMPARE_LIMIT_PER_HOUR` (10),
   `CARD_TTL_HOURS` and `SEARCH_TTL_HOURS` (24). `DB_HOST` secret defaults to `localhost`.
3. **Deploy** – push to `main` or run `gh workflow run deploy.yml`. The "Write api/config.php"
   step logs which values were set (never the values themselves). Tables are created on first use.
4. **Check** – open `https://mtg.davidsaga.com/api/health.php`. You want `"db": true` and,
   for the Claude features, `"identify": true` and `"compare": true`. `db_error` says what's
   wrong otherwise.
5. **PHP** – needs 7.4+ with `curl` and `pdo_mysql` (the server runs 8.3 with both plus `gd`).

If you'd rather manage the file by hand, copy `api/config.example.php` to `api/config.php` on
the server instead and leave the `DB_NAME` secret unset; the workflow then never writes or
removes it. (If `DB_NAME` was set once and is later removed, the next deploy deletes the
generated file from the server.)

## Local development

Open `index.html` directly or serve the folder (`python3 -m http.server 8765`). Without a
PHP server the app runs in direct-Scryfall mode. To exercise the API locally you need PHP:
`php -S localhost:8765` in the repo root works, with an optional local `api/config.php`.

## Costs

Scryfall is free. The two Claude features cost API credit (model set in `config.php`,
default `claude-sonnet-5`):

- **Photo lookup** sends one image per call. A phone photo downsized to 1200px is roughly
  1,500 input tokens, a fraction of a cent per lookup at Sonnet 5 prices ($2 per million
  input tokens, $10 per million output).
- **Deck comparison** sends both decklists with each card's mana cost, type, rarity and
  price, but no rules text. Two 100-card decks are roughly 5,000 input tokens, about a cent
  per comparison. It only runs when you press the button.

Set the `ANTHROPIC_MODEL` repository variable to change models; `claude-opus-5` costs
about 2.5x more and is the better reader of a blurry card photo.
