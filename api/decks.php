<?php
/**
 * Deck sharing.
 *   POST api/decks.php?action=share   {deck_id}   (signed in) -> {ok, share_id}
 *   POST api/decks.php?action=unshare {deck_id}   (signed in) -> {ok}
 *   GET  api/decks.php?action=mine                (signed in) -> {ok, shares: [{deck_id, share_id, views}]}
 *   GET  api/decks.php?id=ABCD2345                (public)    -> {ok, deck: {share_id, name, description, cards, owner, updated_at}}
 * A shared deck always mirrors the owner's latest saved state (see state.php).
 */
require __DIR__ . '/bootstrap.php';

if (!db()) {
    fail('Deck sharing needs the server database; it is not configured.', 503);
}
$pdo = db();
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';
$action = (string) ($_GET['action'] ?? '');

if ($method === 'GET' && isset($_GET['id'])) {
    $id = strtoupper(trim((string) $_GET['id']));
    if (!preg_match('/^[A-Z2-9]{8}$/', $id)) {
        fail('Deck IDs are 8 letters and digits', 400);
    }
    $st = $pdo->prepare('SELECT s.share_id, s.deck, s.updated_at, u.username, u.display_name FROM shared_decks s JOIN users u ON u.id = s.user_id WHERE s.share_id = ?');
    $st->execute([$id]);
    $row = $st->fetch();
    if (!$row) {
        fail('No shared deck with that ID', 404);
    }
    $pdo->prepare('UPDATE shared_decks SET views = views + 1 WHERE share_id = ?')->execute([$id]);
    $deck = json_decode($row['deck'], true) ?: ['name' => 'Deck', 'cards' => []];
    $deck['share_id'] = $row['share_id'];
    $deck['owner'] = ['username' => $row['username'], 'display_name' => $row['display_name']];
    $deck['updated_at'] = $row['updated_at'];
    json_out(['ok' => true, 'deck' => $deck]);
}

$user = require_user();

if ($method === 'GET' && $action === 'mine') {
    $st = $pdo->prepare('SELECT deck_id, share_id, name, views, updated_at FROM shared_decks WHERE user_id = ? ORDER BY updated_at DESC');
    $st->execute([$user['id']]);
    json_out(['ok' => true, 'shares' => $st->fetchAll()]);
}

if ($method !== 'POST') {
    fail('POST required', 405);
}
$body = read_json_body();
$deckId = trim((string) ($body['deck_id'] ?? ''));
if ($deckId === '' || strlen($deckId) > 40) {
    fail('deck_id required');
}

if ($action === 'unshare') {
    $pdo->prepare('DELETE FROM shared_decks WHERE user_id = ? AND deck_id = ?')->execute([$user['id'], $deckId]);
    json_out(['ok' => true]);
}

if ($action === 'share') {
    // The deck comes from the user's saved state so the snapshot matches what is synced.
    $st = $pdo->prepare('SELECT state FROM user_state WHERE user_id = ?');
    $st->execute([$user['id']]);
    $row = $st->fetch();
    $state = $row ? json_decode($row['state'], true) : null;
    $deck = null;
    foreach (($state['decks'] ?? []) as $d) {
        if ((string) ($d['id'] ?? '') === $deckId) {
            $deck = $d;
            break;
        }
    }
    if (!$deck && is_array($body['deck'] ?? null)) {
        $deck = $body['deck']; // first save may still be in flight; accept the client copy
    }
    if (!$deck) {
        fail('That deck has not been saved to your profile yet; try again in a moment.', 404);
    }
    $snap = deck_snapshot($deck);
    $json = json_encode($snap, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);

    $st = $pdo->prepare('SELECT share_id FROM shared_decks WHERE user_id = ? AND deck_id = ?');
    $st->execute([$user['id'], $deckId]);
    $existing = $st->fetchColumn();
    if ($existing) {
        $pdo->prepare('UPDATE shared_decks SET name = ?, deck = ?, updated_at = NOW() WHERE share_id = ?')->execute([$snap['name'], $json, $existing]);
        json_out(['ok' => true, 'share_id' => $existing]);
    }
    for ($try = 0; $try < 5; $try++) {
        $code = share_code();
        try {
            $pdo->prepare('INSERT INTO shared_decks (share_id, user_id, deck_id, name, deck, created_at, updated_at) VALUES (?, ?, ?, ?, ?, NOW(), NOW())')
                ->execute([$code, $user['id'], $deckId, $snap['name'], $json]);
            json_out(['ok' => true, 'share_id' => $code]);
        } catch (PDOException $e) {
            if ($try === 4) {
                throw $e;
            }
        }
    }
}

fail('Unknown action; use share, unshare, mine or ?id=');
