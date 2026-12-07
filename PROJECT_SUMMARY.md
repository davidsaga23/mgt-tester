# MTG Commander Knowledge Base — Project Summary

## What It Is
A single-file web app (HTML/CSS/JS) for learning Magic: The Gathering Commander/EDH format. Built around the **Wretched Ranks** precon deck (mono-black zombies, Ghoulcaller Gisa commander).

## Live URL (pending)
- **Target**: `https://mtg.davidsaga.com`
- **Status**: DNS record was corrected (`mgt` → `mtg` typo fix), waiting for propagation. SSL not yet configured.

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
- [ ] DNS propagation for `mtg.davidsaga.com` — A record was just corrected, needs time
- [ ] SSL certificate — Will configure via cPanel AutoSSL once HTTP is working
- [ ] Repo name typo — `mgt-tester` instead of `mtg-tester` (cosmetic, user accepted)

## Key Files
- `/home/claude/mtg-commander-kb/index.html` — The complete app
- GitHub: `https://github.com/davidsaga23/mgt-tester`

## Artifact
- Claude artifact published at: `https://claude.ai/artifact/TvrA9fdhH8JvFrVtLCZ8ue`
- Note: Card images don't load in artifact preview (CSP blocks external images), but work fine on own hosting.
