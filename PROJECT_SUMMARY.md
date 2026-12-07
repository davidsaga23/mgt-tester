# MTG Commander Knowledge Base — Project Summary

## What It Is
A single-file web app (HTML/CSS/JS) for learning Magic: The Gathering Commander/EDH format. Built around the **Wretched Ranks** precon deck (mono-black zombies, Ghoulcaller Gisa commander).

## Live URL (blocked on DNS)
- **Target**: `https://mtg.davidsaga.com`
- **Status**: **Not resolving publicly.** The app is deployed and the cPanel vhost serves it
  correctly, but no `mtg` record exists at the domain's authoritative nameservers, so the
  hostname is NXDOMAIN everywhere. This is *not* a propagation delay.
- **Verified working by IP** (2026-12-06):
  `curl --resolve mtg.davidsaga.com:80:208.91.198.80 http://mtg.davidsaga.com/` → HTTP 200,
  and the served bytes are SHA-256 identical to `index.html` in this repo, which confirms the
  subdomain's document root is the same directory the FTP workflow deploys to (`/mtg`).

### Why it does not resolve
`davidsaga.com` is registered at **Squarespace Domains** and delegated to **Google Cloud DNS**
(`ns-cloud-e1..e4.googledomains.com`). The `mtg` A record was added in **cPanel's Zone Editor**,
whose nameservers (`ns1/ns2.md-13.webhostbox.net`) are *not* the delegated ones — so that record
is never served to the public internet. All four Google nameservers return authoritative
NXDOMAIN for both `mtg.` and `mgt.davidsaga.com`.

### The fix (must be done in the Squarespace DNS panel)
Add an A record where `davidsaga.com` and `www` already live:
- **Host/Name**: `mtg`   **Type**: `A`   **Value**: `208.91.198.80`   **TTL**: `3600`

No `mgt` record exists at the authoritative source, so there is nothing to delete.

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
1. **My Deck tab** — Full 100-card Wretched Ranks precon with card images from Scryfall API
2. **Inventory tab** — Cards removed from deck go here, can swap back and forth
3. **Card Search tab** — Scryfall API search with color filters, add cards to deck or inventory
4. **Test Draw simulator** — Draw 7 random cards to practice opening hands
5. **Keywords tab** — 40+ MTG keywords with explanations
6. **Rules tab** — Commander format rules reference
7. **Strategy tab** — Mono-black zombie strategy guide
8. **Deck count warning** — Shows green (100 cards) or orange warning when over/under

## Tech Stack (Current)
- Single self-contained HTML file (~1221 lines)
- Vanilla JS, no frameworks
- Scryfall API for card data and images (no auth required)
- localStorage for deck and inventory persistence
- No backend

## Planned Features (Next Phase)
The app needs to evolve from a single-file tool to a proper frontend + backend architecture.

### Feature Requests
1. **Card lookup with caching** — Search by photo (using Anthropic Vision API) or by name (Scryfall). Cache results in a database so repeat lookups are instant.
2. **Card swapping** — Already partially built in inventory system. Needs polish.
3. **Wishlist** — A "want to buy" list for cards to acquire.
4. **Multiple decks** — Create, name, organize, and switch between multiple Commander decks.

### Proposed Architecture
- **Frontend**: HTML/JS app (single file, calls PHP API endpoints)
- **Backend**: PHP scripts on cPanel handling card search, storage, deck management
- **Database**: MySQL via cPanel (phpMyAdmin for inspection)
- **External APIs**: Scryfall (card data), Anthropic (photo card identification)

### Suggested Build Order
1. Multiple decks + wishlist (high value, moderate effort)
2. Card caching in MySQL (makes everything faster)
3. Photo lookup via Anthropic API (needs API key + costs)

## Pending Issues
- [ ] **DNS — `mtg` A record missing at the authoritative nameservers.** Diagnosed 2026-12-06:
      the record lives only in cPanel's Zone Editor, but the domain is delegated to Google Cloud
      DNS via Squarespace, so cPanel's zone is ignored. Must be added in the **Squarespace**
      DNS panel as `mtg` → `A` → `208.91.198.80`. Blocks everything below.
- [ ] **SSL certificate** — cPanel AutoSSL (Let's Encrypt), via *SSL/TLS Status* → tick
      `mtg.davidsaga.com` → **Run AutoSSL**. Cannot succeed until the A record above is live,
      because the ACME HTTP-01 check resolves the hostname from public DNS.
      Prerequisites already confirmed: no CAA record on `davidsaga.com` restricts Let's Encrypt,
      and `/.well-known/acme-challenge/` on the vhost returns a clean 404 with no redirect.
      The server currently presents only the shared `*.webhostbox.net` certificate, which does
      not cover this subdomain.
- [ ] Repo name typo — `mgt-tester` instead of `mtg-tester` (cosmetic, user accepted)

### Verification commands (after the A record is added)
```
getent hosts mtg.davidsaga.com          # expect 208.91.198.80
curl -I http://mtg.davidsaga.com        # expect HTTP 200
curl -I https://mtg.davidsaga.com       # expect HTTP 200 after AutoSSL runs
```

## Key Files
- `/home/claude/mtg-commander-kb/index.html` — The complete app
- GitHub: `https://github.com/davidsaga23/mgt-tester`

## Artifact
- Claude artifact published at: `https://claude.ai/artifact/TvrA9fdhH8JvFrVtLCZ8ue`
- Note: Card images don't load in artifact preview (CSP blocks external images), but work fine on own hosting.
