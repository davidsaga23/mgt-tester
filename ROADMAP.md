# Roadmap

Ordered by expected value for the way the app is used (phone at the table, building and
tuning Commander decks). Nothing here is committed to a date.

## Next (small, high value)
1. **Field-test spread scanning.** Photograph a few 3 × 3 spreads; if accuracy is poor,
   either tile the photo server-side (3 crops → 3 identify calls) or route spreads to the
   stronger model while single cards stay on Sonnet.
2. **Per-deck strategy notes.** Replace the fixed Wretched Ranks guide with notes stored on
   the deck (and optionally a Claude-written first draft from the decklist).
3. **One Share button.** Fold "Copy Deck URL" and "Share URL…" into one action: share sheet
   on phones, copy on desktop.
4. **Commander-first quick add.** After choosing a commander, pre-filter search to its color
   identity and add cards with one tap (a "+" on search results), remembering the last
   destination.

## Soon
5. **Import from a URL.** Paste a Moxfield / Archidekt / Scryfall deck link instead of
   exporting text first.
6. **EDHREC suggestions.** "Cards often played with this commander" as a tab in the deck,
   with one-tap add and wishlist.
7. **Inventory-aware deck building.** Mark cards in search results that are already owned
   (inventory or other decks), and show which other deck a card is in.
8. **Price alerts and totals.** Deck value from Scryfall prices, wishlist price drops.
9. **Print / proxy sheet.** Export a deck as a printable sheet of card images.

## Payments
10. **Payment system.** Let players pay for the AI features (photo identification, deck
    comparison) instead of the owner carrying the Anthropic bill. Suggested shape:
    - Stripe Checkout for a small monthly plan or a pack of credits; the app only needs a
      "Buy" button and a webhook (`api/stripe_webhook.php`) that marks the user as paid or
      adds credits. No card data ever touches the server.
    - A `plans` / `credits` column on `users`; `identify.php` and `compare.php` check it
      before calling Anthropic, with the admin able to grant free credits.
    - Usage already lands in `lookups`, so per-user spend and remaining credits can be shown
      in the profile sheet; the admin dashboard gets revenue vs. API cost.
    - Free tier: everything that costs nothing (Scryfall, decks, sharing) stays free; the
      invite system can stay as the gate until payments make open sign-up safe.

## Platform
11. **Split `index.html`** into `app.js`, `theme.css` and a few modules once a second
    regular contributor appears; keep the no-build-step rule by using plain ES modules.
12. **PWA.** Manifest + service worker so the app installs on the home screen and the
    reference tabs work offline. Caching Scryfall images is out of scope.
13. **Admin dashboard growth.** Per-user API spend (from `lookups`), invite usage, and a
    switch to disable photo lookup globally if credit runs low.
14. **Backups.** Nightly export of `user_state` and `shared_decks` to a file in cPanel.

## Decided against (for now)
- Open registration while AI calls are free to the user (invite only, see DECISIONS D10;
  payments would change this).
- Per-row relational deck storage (one document per user is enough, D8).
- A separate hosting provider or framework (D2, D1).
