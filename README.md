# MTG Commander Knowledge Base

A phone-friendly web app for learning and building Magic: The Gathering Commander decks,
built around the **Wretched Ranks** precon (Ghoulcaller Gisa, mono-black zombies).

Live: https://mtg.davidsaga.com

## What it does

- **My Deck** – multiple named decks with a switcher. Create, rename, duplicate, delete,
  export (plain decklist text) and import (paste a list from Moxfield, Archidekt, etc.).
  Set any legendary creature as commander. 100-card check and type breakdown.
- **Inventory** – cards you own that aren't in the active deck. Swap cards in and out.
- **Wishlist** – cards you want to buy, with Scryfall prices and a running total.
  "Got it" moves a card into your inventory or straight into the deck.
- **Card Search** – Scryfall search with color filters, plus **Identify from photo**:
  snap a card with your phone and the server names it with Claude vision.
- **Test Draw** – shuffle the active deck and practice opening hands and mulligans.
- **Keywords / Rules / Strategy** – reference material.

Decks, inventory and wishlist are stored in the browser (`localStorage`). Card data comes
from Scryfall, cached in MySQL by the PHP API when the server is configured.

## Layout

```
index.html              the whole frontend (vanilla JS, no build step)
api/
  health.php            GET  – what the server can do; the app calls this on load
  cards.php             GET ?name= / ?q=,  POST {names:[…]} – card lookups with caching
  identify.php          POST image – photo → card names (Anthropic API) → Scryfall
  bootstrap.php         shared config, MySQL cache, Scryfall client
  config.example.php    copy to config.php on the server and fill in
  .htaccess             blocks direct access to config/bootstrap
.github/workflows/deploy.yml   FTPS deploy to cPanel on every push to main
```

The frontend works in three modes and picks one automatically on load:

| Mode | When | Behaviour |
|---|---|---|
| Direct Scryfall | no `api/` reachable (local file, API broken) | everything but photo lookup works |
| Server, no DB | `api/` deployed, no `config.php` or DB unreachable | same, requests proxied through PHP |
| Server cache | `config.php` with a working MySQL DB | repeat lookups served from MySQL; photo lookup if an Anthropic key is set |

## Deploying

Pushing to `main` runs `.github/workflows/deploy.yml`, which uploads changed files over
FTPS to the `/mtg` document root. Repo secrets `FTP_SERVER`, `FTP_USERNAME`, `FTP_PASSWORD`
must be set (they are). `api/config.php`, `.md` files and `.github/` are never uploaded.

## One-time server setup (cPanel)

1. **Database** – cPanel → *MySQL Databases*: create a database (e.g. `mtg`) and a user,
   add the user to the database with *All privileges*. Note the full prefixed names
   (`cpaneluser_mtg`).
2. **Config** – cPanel → *File Manager* → `/mtg/api/`: copy `config.example.php` to
   `config.php` and fill in the DB credentials. Tables are created automatically on first use.
3. **Photo lookup** (optional) – put an Anthropic API key in `config.php` under
   `anthropic.api_key`. Set `app_passcode` to something private so only you can use it;
   the app asks for the passcode once and remembers it on that device. `identify_limit_per_hour`
   caps usage per IP.
4. **Check** – open `https://mtg.davidsaga.com/api/health.php`. You want
   `"db": true` and, for photos, `"identify": true`. `db_error` tells you what's wrong otherwise.
5. **PHP version** – the API needs PHP 7.4+ with `curl` and `pdo_mysql` (standard on cPanel);
   `gd` is optional. Pick it in cPanel → *Select PHP Version* if needed.

## Local development

Open `index.html` directly or serve the folder (`python3 -m http.server 8765`). Without a
PHP server the app runs in direct-Scryfall mode. To exercise the API locally you need PHP:
`php -S localhost:8765` in the repo root works, with an optional local `api/config.php`.

## Costs

Scryfall is free. Photo lookup sends one image per call to the Anthropic API
(model set in `config.php`, default `claude-opus-5`); a phone photo downsized to 1200px is
roughly 1,500 input tokens, i.e. about a cent per lookup at Opus 5 prices.
