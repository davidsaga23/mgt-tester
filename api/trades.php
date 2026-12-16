<?php
/**
 * Phase 5.3: Trade Matching Within Playgroups
 *
 * Endpoints:
 *   GET  ?action=matches&playgroup_id=N         -> trade match opportunities
 *   POST ?action=propose  {playgroup_id, receiver_id, offer[], want[], notes?}
 *   GET  ?action=list&playgroup_id=N            -> pending/active trades
 *   GET  ?action=history&playgroup_id=N         -> completed/cancelled trades
 *   POST ?action=accept   {trade_id}
 *   POST ?action=decline  {trade_id}
 *   POST ?action=cancel   {trade_id}
 *   POST ?action=complete {trade_id}
 */

require __DIR__ . '/bootstrap.php';

$user = require_user();
$method = $_SERVER['REQUEST_METHOD'];
$action = $_GET['action'] ?? $_POST['action'] ?? '';

$pdo = db();

// --- helper: verify membership ---
function require_member($pdo, $pg_id, $user_id) {
    $st = $pdo->prepare('SELECT * FROM playgroup_members WHERE playgroup_id = ? AND user_id = ?');
    $st->execute([$pg_id, $user_id]);
    $row = $st->fetch(PDO::FETCH_ASSOC);
    if (!$row) { http_response_code(403); echo json_encode(['ok' => false, 'error' => 'Not a member of this playgroup']); exit; }
    return $row;
}

// --- helper: get a user's wishlist & inventory from synced state ---
function get_user_collections($pdo, $user_id) {
    $st = $pdo->prepare('SELECT state FROM user_state WHERE user_id = ?');
    $st->execute([$user_id]);
    $row = $st->fetch(PDO::FETCH_ASSOC);
    if (!$row) return ['wishlist' => [], 'inventory' => []];
    $state = json_decode($row['state'], true);
    if (!$state) return ['wishlist' => [], 'inventory' => []];
    return [
        'wishlist'  => $state['wishlist'] ?? [],
        'inventory' => $state['inventory'] ?? []
    ];
}

// --- helper: get user display info ---
function get_user_info($pdo, $user_id) {
    $st = $pdo->prepare('SELECT id, username, display_name FROM users WHERE id = ?');
    $st->execute([$user_id]);
    return $st->fetch(PDO::FETCH_ASSOC) ?: ['id' => $user_id, 'username' => '?', 'display_name' => '?'];
}

// ===================== FIND TRADE MATCHES =====================
if ($method === 'GET' && $action === 'matches') {
    $pg_id = (int)($_GET['playgroup_id'] ?? 0);
    if (!$pg_id) { echo json_encode(['ok' => false, 'error' => 'playgroup_id required']); exit; }
    require_member($pdo, $pg_id, $user['id']);

    // Get all members of the playgroup
    $st = $pdo->prepare('
        SELECT m.user_id, u.display_name, u.username
        FROM playgroup_members m
        JOIN users u ON u.id = m.user_id
        WHERE m.playgroup_id = ?
    ');
    $st->execute([$pg_id]);
    $members = $st->fetchAll(PDO::FETCH_ASSOC);

    // Load each member's collections
    $collections = [];
    foreach ($members as $m) {
        $collections[$m['user_id']] = array_merge(
            get_user_collections($pdo, $m['user_id']),
            ['display_name' => $m['display_name'], 'username' => $m['username']]
        );
    }

    // Find matches: "You want card X, member B has it in inventory"
    // And the reverse: "Member B wants card Y, you have it in inventory"
    $myId = $user['id'];
    $myWish = $collections[$myId]['wishlist'] ?? [];
    $myInv  = $collections[$myId]['inventory'] ?? [];

    // Index my collections by name for fast lookup
    $myWishNames = [];
    foreach ($myWish as $c) $myWishNames[strtolower($c['name'])] = $c;
    $myInvNames = [];
    foreach ($myInv as $c) $myInvNames[strtolower($c['name'])] = $c;

    $matches = [];
    foreach ($members as $m) {
        if ($m['user_id'] == $myId) continue;
        $theirId = $m['user_id'];
        $theirWish = $collections[$theirId]['wishlist'] ?? [];
        $theirInv  = $collections[$theirId]['inventory'] ?? [];

        // Index their stuff
        $theirInvNames = [];
        foreach ($theirInv as $c) $theirInvNames[strtolower($c['name'])] = $c;
        $theirWishNames = [];
        foreach ($theirWish as $c) $theirWishNames[strtolower($c['name'])] = $c;

        // Cards I want that they have
        $theyHaveIWant = [];
        foreach ($myWishNames as $key => $wc) {
            if (isset($theirInvNames[$key])) {
                $theyHaveIWant[] = ['name' => $wc['name'], 'price' => $wc['price'] ?? null];
            }
        }

        // Cards they want that I have
        $iHaveTheyWant = [];
        foreach ($theirWishNames as $key => $wc) {
            if (isset($myInvNames[$key])) {
                $iHaveTheyWant[] = ['name' => $wc['name'], 'price' => $wc['price'] ?? null];
            }
        }

        if (!empty($theyHaveIWant) || !empty($iHaveTheyWant)) {
            $matches[] = [
                'user_id'      => $theirId,
                'display_name' => $m['display_name'],
                'username'     => $m['username'],
                'they_have_i_want' => $theyHaveIWant,
                'i_have_they_want' => $iHaveTheyWant,
                'mutual_count' => min(count($theyHaveIWant), count($iHaveTheyWant))
            ];
        }
    }

    // Sort by mutual match count (best trades first)
    usort($matches, fn($a, $b) => $b['mutual_count'] - $a['mutual_count']);

    echo json_encode(['ok' => true, 'matches' => $matches, 'my_wishlist_count' => count($myWish), 'my_inventory_count' => count($myInv)]);
    exit;
}

// ===================== PROPOSE TRADE =====================
if ($method === 'POST' && $action === 'propose') {
    $body = json_decode(file_get_contents('php://input'), true) ?: $_POST;
    $pg_id = (int)($body['playgroup_id'] ?? 0);
    $receiver_id = (int)($body['receiver_id'] ?? 0);
    $offer = $body['offer'] ?? []; // cards I'm offering [{name, qty?, price?}]
    $want  = $body['want'] ?? [];  // cards I want [{name, qty?, price?}]
    $notes = trim($body['notes'] ?? '');

    if (!$pg_id || !$receiver_id) { echo json_encode(['ok' => false, 'error' => 'playgroup_id and receiver_id required']); exit; }
    if (empty($offer) && empty($want)) { echo json_encode(['ok' => false, 'error' => 'Must include at least one card to offer or want']); exit; }
    if ($receiver_id === $user['id']) { echo json_encode(['ok' => false, 'error' => 'Cannot trade with yourself']); exit; }

    require_member($pdo, $pg_id, $user['id']);
    require_member($pdo, $pg_id, $receiver_id);

    try {
        $pdo->beginTransaction();
        $now = date('Y-m-d H:i:s');
        $st = $pdo->prepare('INSERT INTO trades (playgroup_id, proposer_id, receiver_id, status, notes, created_at, updated_at) VALUES (?, ?, ?, "proposed", ?, ?, ?)');
        $st->execute([$pg_id, $user['id'], $receiver_id, $notes ?: null, $now, $now]);
        $trade_id = $pdo->lastInsertId();

        $ins = $pdo->prepare('INSERT INTO trade_items (trade_id, giver_id, card_name, qty, price_usd) VALUES (?, ?, ?, ?, ?)');
        // Cards I'm offering (I'm the giver)
        foreach ($offer as $c) {
            $ins->execute([$trade_id, $user['id'], $c['name'], $c['qty'] ?? 1, $c['price'] ?? null]);
        }
        // Cards I want (they're the giver)
        foreach ($want as $c) {
            $ins->execute([$trade_id, $receiver_id, $c['name'], $c['qty'] ?? 1, $c['price'] ?? null]);
        }

        $pdo->commit();
        echo json_encode(['ok' => true, 'trade_id' => (int)$trade_id]);
    } catch (Exception $e) {
        $pdo->rollBack();
        http_response_code(500);
        echo json_encode(['ok' => false, 'error' => 'Server error: ' . $e->getMessage()]);
    }
    exit;
}

// ===================== LIST ACTIVE TRADES =====================
if ($method === 'GET' && $action === 'list') {
    $pg_id = (int)($_GET['playgroup_id'] ?? 0);
    if (!$pg_id) { echo json_encode(['ok' => false, 'error' => 'playgroup_id required']); exit; }
    require_member($pdo, $pg_id, $user['id']);

    $st = $pdo->prepare('
        SELECT t.*,
               p.display_name AS proposer_name, p.username AS proposer_username,
               r.display_name AS receiver_name, r.username AS receiver_username
        FROM trades t
        JOIN users p ON p.id = t.proposer_id
        JOIN users r ON r.id = t.receiver_id
        WHERE t.playgroup_id = ? AND t.status IN ("proposed", "accepted")
        ORDER BY t.updated_at DESC
        LIMIT 50
    ');
    $st->execute([$pg_id]);
    $trades = $st->fetchAll(PDO::FETCH_ASSOC);

    // Load items for each trade
    $item_st = $pdo->prepare('SELECT * FROM trade_items WHERE trade_id = ?');
    foreach ($trades as &$t) {
        $item_st->execute([$t['id']]);
        $t['items'] = $item_st->fetchAll(PDO::FETCH_ASSOC);
        $t['id'] = (int)$t['id'];
        $t['proposer_id'] = (int)$t['proposer_id'];
        $t['receiver_id'] = (int)$t['receiver_id'];
    }

    echo json_encode(['ok' => true, 'trades' => $trades]);
    exit;
}

// ===================== TRADE HISTORY =====================
if ($method === 'GET' && $action === 'history') {
    $pg_id = (int)($_GET['playgroup_id'] ?? 0);
    if (!$pg_id) { echo json_encode(['ok' => false, 'error' => 'playgroup_id required']); exit; }
    require_member($pdo, $pg_id, $user['id']);

    $st = $pdo->prepare('
        SELECT t.*,
               p.display_name AS proposer_name, p.username AS proposer_username,
               r.display_name AS receiver_name, r.username AS receiver_username
        FROM trades t
        JOIN users p ON p.id = t.proposer_id
        JOIN users r ON r.id = t.receiver_id
        WHERE t.playgroup_id = ? AND t.status IN ("completed", "cancelled", "declined")
        ORDER BY t.updated_at DESC
        LIMIT 100
    ');
    $st->execute([$pg_id]);
    $trades = $st->fetchAll(PDO::FETCH_ASSOC);

    $item_st = $pdo->prepare('SELECT * FROM trade_items WHERE trade_id = ?');
    foreach ($trades as &$t) {
        $item_st->execute([$t['id']]);
        $t['items'] = $item_st->fetchAll(PDO::FETCH_ASSOC);
        $t['id'] = (int)$t['id'];
        $t['proposer_id'] = (int)$t['proposer_id'];
        $t['receiver_id'] = (int)$t['receiver_id'];
    }

    echo json_encode(['ok' => true, 'trades' => $trades]);
    exit;
}

// ===================== ACCEPT / DECLINE / CANCEL / COMPLETE =====================
if ($method === 'POST' && in_array($action, ['accept', 'decline', 'cancel', 'complete'])) {
    $body = json_decode(file_get_contents('php://input'), true) ?: $_POST;
    $trade_id = (int)($body['trade_id'] ?? 0);
    if (!$trade_id) { echo json_encode(['ok' => false, 'error' => 'trade_id required']); exit; }

    $st = $pdo->prepare('SELECT * FROM trades WHERE id = ?');
    $st->execute([$trade_id]);
    $trade = $st->fetch(PDO::FETCH_ASSOC);
    if (!$trade) { echo json_encode(['ok' => false, 'error' => 'Trade not found']); exit; }

    require_member($pdo, $trade['playgroup_id'], $user['id']);

    $now = date('Y-m-d H:i:s');

    switch ($action) {
        case 'accept':
            if ($trade['receiver_id'] != $user['id']) { echo json_encode(['ok' => false, 'error' => 'Only the receiver can accept']); exit; }
            if ($trade['status'] !== 'proposed') { echo json_encode(['ok' => false, 'error' => 'Trade is not in proposed status']); exit; }
            $pdo->prepare('UPDATE trades SET status = "accepted", updated_at = ? WHERE id = ?')->execute([$now, $trade_id]);
            break;

        case 'decline':
            if ($trade['receiver_id'] != $user['id']) { echo json_encode(['ok' => false, 'error' => 'Only the receiver can decline']); exit; }
            if ($trade['status'] !== 'proposed') { echo json_encode(['ok' => false, 'error' => 'Trade is not in proposed status']); exit; }
            $pdo->prepare('UPDATE trades SET status = "declined", updated_at = ? WHERE id = ?')->execute([$now, $trade_id]);
            break;

        case 'cancel':
            if ($trade['proposer_id'] != $user['id']) { echo json_encode(['ok' => false, 'error' => 'Only the proposer can cancel']); exit; }
            if (!in_array($trade['status'], ['proposed', 'accepted'])) { echo json_encode(['ok' => false, 'error' => 'Cannot cancel this trade']); exit; }
            $pdo->prepare('UPDATE trades SET status = "cancelled", updated_at = ? WHERE id = ?')->execute([$now, $trade_id]);
            break;

        case 'complete':
            // Either party can mark as complete
            if ($trade['proposer_id'] != $user['id'] && $trade['receiver_id'] != $user['id']) {
                echo json_encode(['ok' => false, 'error' => 'Only trade participants can complete']); exit;
            }
            if (!in_array($trade['status'], ['proposed', 'accepted'])) { echo json_encode(['ok' => false, 'error' => 'Cannot complete this trade']); exit; }
            $pdo->prepare('UPDATE trades SET status = "completed", updated_at = ? WHERE id = ?')->execute([$now, $trade_id]);
            break;
    }

    echo json_encode(['ok' => true, 'status' => $action === 'accept' ? 'accepted' : ($action . 'd')]);
    exit;
}

echo json_encode(['ok' => false, 'error' => 'Unknown action: ' . $action]);
