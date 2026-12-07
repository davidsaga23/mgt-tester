<?php
/**
 * Card lookup with MySQL caching in front of Scryfall.
 *
 *   GET  api/cards.php?name=Sol%20Ring          exact name  -> { ok, card, cached }
 *   GET  api/cards.php?name=sol%20rng&fuzzy=1   fuzzy name  -> { ok, card, cached }
 *   GET  api/cards.php?q=zombie%20c:B           search      -> { ok, cards, cached }
 *   POST api/cards.php  {"names": ["Sol Ring", ...]}        -> { ok, cards, not_found, cached }
 *
 * Works without a database (then every call goes straight to Scryfall).
 */
require __DIR__ . '/bootstrap.php';

$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';

if ($method === 'POST') {
    $body = read_json_body();
    $names = $body['names'] ?? null;
    if (!is_array($names) || !$names) {
        fail('Send JSON like {"names": ["Sol Ring"]}');
    }
    if (count($names) > 300) {
        fail('At most 300 names per request');
    }
    [$cards, $notFound, $hits] = lookup_cards($names);
    log_lookup('collection', count($names) . ' names', $hits === count($names));
    json_out([
        'ok' => true,
        'cards' => array_values(array_filter($cards)),
        'not_found' => $notFound,
        'cached' => $hits,
    ]);
}

if ($method !== 'GET') {
    fail('Method not allowed', 405);
}

if (isset($_GET['name'])) {
    $name = trim((string) $_GET['name']);
    if ($name === '' || mb_strlen($name) > 191) {
        fail('Invalid card name');
    }
    $fuzzy = !empty($_GET['fuzzy']);
    [$card, $cached] = lookup_card($name, $fuzzy);
    log_lookup('name', $name, $cached);
    if (!$card) {
        fail('Card not found', 404);
    }
    json_out(['ok' => true, 'card' => $card, 'cached' => $cached]);
}

if (isset($_GET['q'])) {
    $q = trim((string) $_GET['q']);
    if (mb_strlen($q) < 2 || mb_strlen($q) > 300) {
        fail('Query must be 2-300 characters');
    }
    try {
        [$cards, $cached] = search_cards($q, 30);
    } catch (RuntimeException $e) {
        fail('Search failed: ' . $e->getMessage(), 502);
    }
    log_lookup('search', $q, $cached);
    json_out(['ok' => true, 'cards' => $cards, 'cached' => $cached, 'count' => count($cards)]);
}

fail('Use ?name=, ?q=, or POST {"names": [...]}');
