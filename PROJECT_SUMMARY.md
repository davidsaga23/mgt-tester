# MTG Commander Knowledge Base — Project Summary

## What It Is
A single-file web app (HTML/CSS/JS) for learning Magic: The Gathering Commander/EDH format. Built around the **Wretched Ranks** precon deck (mono-black zombies, Ghoulcaller Gisa commander).

## Live URL
**https://mtg.davidsaga.com is live.** DNS, HTTP and HTTPS all verified working 2026-12-06.

- **Content**: the served bytes are SHA-256 identical to `index.html` on `main`, confirming the
  subdomain's document root is the directory the FTP workflow deploys to. `api/health.php`
  answers over HTTPS too.
- **Certificate**: Let's Encrypt, `CN=mtg.davidsaga.com`, SAN covers `mtg.davidsaga.com`.
  Valid 2026-12-06 to 2027-03-06, chain verifies cleanly. Issued by cPanel AutoSSL, which
  renews it automatically.
- **Known gap**: plain HTTP still serves the site instead of redirecting to HTTPS. To close it,
  cPanel → *Domains* → the row for `mtg.davidsaga.com` → switch on **Force HTTPS Redirect**.

### DNS — fixed 2026-12-06
The subdomain was never a propagation delay. `davidsaga.com` is registered at **Squarespace
Domains** and delegated to **Google Cloud DNS** (`ns-cloud-e1..e4.googledomains.com`), but the
`mtg` A record had been created in **cPanel's Zone Editor**, whose nameservers
(`ns1/ns2.md-13.webhostbox.net`) are not the delegated ones. cPanel's zone is never served to the
public internet, so all four authoritative nameservers returned NXDOMAIN.

Resolved by adding the record in the Squarespace DNS panel:

| Host | Type | TTL | Data |
|------|------|------|-------------|
| `mtg` | `A` | 30 min | `208.91.198.80` |

Confirmed answering from all four authoritative nameservers and from Cloudflare and Google
public resolvers. The typo'd `mgt` name never existed at the authoritative source and needed no
cleanup. **If the subdomain ever stops resolving, edit DNS at Squarespace, not in cPanel.**

## Repo
- **GitHub**: `davidsaga23/mgt-tester` (public)
- **Branch**: `main`
- **Note**: Repo name has a typo (`mgt` instead of `mtg`), user chose to keep it.

## Hosting
- **Platform**: cPanel on davidsaga.com
- **Document root**: `/mtg`
- **Server IP**: 208.91.198.80
- **File**: `index.html` uploaded to document root

## Current Features (Completed)
1. **My Deck tab** — Multiple named decks with a switcher: new (empty or from precon), rename, duplicate, delete, export/import plain decklists, set any card as commander. Card images from Scryfall.
2. **Inventory tab** — Cards removed from a deck go here, can swap back into the active deck
3. **Wishlist tab** — "Want to buy" list with Scryfall USD prices and a running total; "Got it" moves a card to inventory or the deck
4. **Card Search tab** — Scryfall search with color filters; add cards to deck, inventory or wishlist
5. **Identify from photo** — Camera/file button; server identifies the card with the Anthropic API and resolves it via Scryfall (needs server config)
6. **Test Draw simulator** — Draw 7 random cards from the active deck, mulligan, draw +1
7. **Keywords tab** — 40+ MTG keywords with explanations
8. **Rules tab** — Commander format rules reference
9. **Strategy tab** — Mono-black zombie strategy guide (Wretched Ranks specific)
10. **Deck count warning** — Green at exactly 100 cards, orange otherwise

## Tech Stack (Current)
- Frontend: single self-contained `index.html` (~1770 lines), vanilla JS, no build step
- Deck/inventory/wishlist state in localStorage (`mtg_state_v2`; v1 keys are migrated automatically)
- Backend: PHP 7.4+ in `api/` (server runs PHP 8.3), raw curl, no Composer
  - `health.php` capability probe, `cards.php` lookups/search/batch, `identify.php` photo lookup
  - MySQL cache (tables auto-created): `cards`, `search_cache`, `rate_limits`, `lookups`
  - `api/config.php` holds DB creds + Anthropic key + optional passcode; git-ignored, never deployed
- Frontend auto-detects the API on load and falls back to calling Scryfall directly
- Photo lookup: Anthropic Messages API, vision + JSON structured output, model `claude-opus-5` by default, `effort: low`, server-side refusal fallbacks; per-IP hourly rate limit + optional passcode

## Server Setup Still Needed (user, in cPanel)
See README.md "One-time server setup":
- [ ] Create MySQL database + user in cPanel
- [ ] Create `/mtg/api/config.php` from `config.example.php` with DB creds
- [ ] (Optional) Add Anthropic API key + `app_passcode` to enable photo lookup
- [ ] Check `https://mtg.davidsaga.com/api/health.php` shows `"db": true`

Until then the live app runs in "server on, no database" mode: everything works except photo lookup, nothing is cached.

## Verified 2026-12-06
Deployed API tested against the server by IP (`curl --resolve mtg.davidsaga.com:80:208.91.198.80 ...`): health, exact/fuzzy/search/batch lookups, 404 handling, htaccess blocks on config/bootstrap all work.

## Pending Issues
- [x] ~~DNS for `mtg.davidsaga.com`~~ — fixed 2026-12-06. The A record had to be added at
      **Squarespace**, not cPanel. See "DNS — fixed 2026-12-06" above. The name now resolves
      publicly and HTTP serves the app.
- [x] ~~SSL certificate~~ — done 2026-12-06. cPanel AutoSSL issued a Let's Encrypt certificate
      for `mtg.davidsaga.com`; `https://mtg.davidsaga.com` returns 200 and the chain verifies.
      AutoSSL handles renewal.
- [ ] **Force HTTPS redirect** — plain HTTP currently serves the site rather than redirecting.
      cPanel → *Domains* → `mtg.davidsaga.com` → **Force HTTPS Redirect**. Low risk, do it once
      you are happy HTTPS is stable.
- [ ] MySQL database + `api/config.php` on the server (see "Server Setup Still Needed")
- [ ] Photo lookup not yet exercised end-to-end with a real Anthropic key (endpoint deployed and returns the configured 503 until a key is set)
- [ ] Repo name typo — `mgt-tester` instead of `mtg-tester` (cosmetic, user accepted)

## Key Files
- Local repo: `/home/davids/Documents/mgt-tester`
- `index.html` — the complete frontend
- `api/` — PHP backend (`health.php`, `cards.php`, `identify.php`, `bootstrap.php`, `config.example.php`)
- `README.md` — setup and architecture notes
- GitHub: `https://github.com/davidsaga23/mgt-tester`

## Artifact
- Claude artifact published at: `https://claude.ai/artifact/TvrA9fdhH8JvFrVtLCZ8ue`
- Note: Card images don't load in artifact preview (CSP blocks external images), but work fine on own hosting.
