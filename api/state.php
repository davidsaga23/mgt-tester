<?php
/**
 * The signed-in user's whole app state (decks, inventory, wishlist), stored as one document.
 *   GET  api/state.php                              -> {ok, state|null, version, updated_at}
 *   POST api/state.php {state, base_version}        -> {ok, version, updated_at}
 *        409 {ok:false, conflict:true, state, version} when base_version is behind the server
 * Shared decks are refreshed from the new state on every save.
 */
require __DIR__ . '/bootstrap.php';

$user = require_user();
$pdo = db();
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';

function state_row(PDO $pdo, int $userId): ?array
{
    $st = $pdo->prepare('SELECT state, version, updated_at FROM user_state WHERE user_id = ?');
    $st->execute([$userId]);
    $row = $st->fetch();
    return $row ?: null;
}

if ($method === 'GET') {
    $row = state_row($pdo, $user['id']);
    if (!$row) {
        json_out(['ok' => true, 'state' => null, 'version' => 0, 'updated_at' => null]);
    }
    json_out(['ok' => true, 'state' => json_decode($row['state'], true), 'version' => (int) $row['version'], 'updated_at' => $row['updated_at']]);
}

if ($method !== 'POST' && $method !== 'PUT') {
    fail('GET or POST', 405);
}

$raw = file_get_contents('php://input');
if (strlen((string) $raw) > 4 * 1024 * 1024) {
    fail('State is too large (4 MB limit)', 413);
}
$body = json_decode((string) $raw, true);
$state = is_array($body) ? ($body['state'] ?? null) : null;
if (!is_array($state) || !isset($state['decks']) || !is_array($state['decks'])) {
    fail('Send {"state": {decks: [...], inventory: [...], wishlist: [...]}}');
}
$baseVersion = isset($body['base_version']) ? (int) $body['base_version'] : null;

$pdo->beginTransaction();
try {
    $st = $pdo->prepare('SELECT state, version FROM user_state WHERE user_id = ? FOR UPDATE');
    $st->execute([$user['id']]);
    $row = $st->fetch();
    $current = $row ? (int) $row['version'] : 0;
    if ($baseVersion !== null && $row && $baseVersion < $current) {
        $pdo->rollBack();
        json_out(['ok' => false, 'conflict' => true, 'error' => 'Newer data exists on the server', 'state' => json_decode($row['state'], true), 'version' => $current], 409);
    }
    $json = json_encode($state, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    $next = $current + 1;
    if ($row) {
        $pdo->prepare('UPDATE user_state SET state = ?, version = ?, updated_at = NOW() WHERE user_id = ?')->execute([$json, $next, $user['id']]);
    } else {
        $pdo->prepare('INSERT INTO user_state (user_id, state, version, updated_at) VALUES (?, ?, ?, NOW())')->execute([$user['id'], $json, $next]);
    }
    $pdo->commit();
} catch (Throwable $e) {
    $pdo->rollBack();
    throw $e;
}

refresh_shared_decks($user['id'], $state);
json_out(['ok' => true, 'version' => $next, 'updated_at' => date('Y-m-d H:i:s')]);
