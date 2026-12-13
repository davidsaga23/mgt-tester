<?php
/**
 * Deck Evolution Timeline API — Phase 3.2
 * Tracks deck versions over time: snapshots, diffs, notes, win-rate per version.
 */
require __DIR__ . '/bootstrap.php';

$action = $_GET['action'] ?? '';
$method = $_SERVER['REQUEST_METHOD'];

switch ($action) {

// ---------------------------------------------------------------- save version
case 'save':
    if ($method !== 'POST') fail('POST required', 405);
    $user = require_user();
    $body = read_json_body();
    $deckId   = trim((string) ($body['deck_id'] ?? ''));
    $deckName = trim((string) ($body['deck_name'] ?? 'Deck'));
    $cards    = $body['cards'] ?? [];
    $notes    = trim((string) ($body['notes'] ?? ''));

    if ($deckId === '') fail('deck_id required');
    if (!is_array($cards)) fail('cards must be an array');

    $pdo = db();

    // Get the latest version for this deck
    $st = $pdo->prepare('SELECT version_num, snapshot FROM deck_versions
        WHERE user_id = ? AND deck_id = ? ORDER BY version_num DESC LIMIT 1');
    $st->execute([$user['id'], $deckId]);
    $prev = $st->fetch();

    $nextVer = $prev ? (int) $prev['version_num'] + 1 : 1;

    // Build compact card list for snapshot
    $snapCards = [];
    foreach ($cards as $c) {
        if (empty($c['name'])) continue;
        $entry = [
            'name' => mb_substr((string) $c['name'], 0, 191),
            'qty'  => max(1, min(999, (int) ($c['qty'] ?? 1))),
        ];
        if (!empty($c['type']))       $entry['type'] = mb_substr((string) $c['type'], 0, 32);
        if (!empty($c['isCommander'])) $entry['isCommander'] = true;
        if (!empty($c['category']))   $entry['category'] = mb_substr((string) $c['category'], 0, 64);
        $snapCards[] = $entry;
    }

    $cardCount = 0;
    foreach ($snapCards as $sc) $cardCount += $sc['qty'];

    // Calculate diff against previous version
    $added = [];
    $removed = [];
    if ($prev) {
        $prevCards = json_decode($prev['snapshot'], true) ?: [];
        $prevMap = [];
        foreach ($prevCards as $pc) {
            $k = mb_strtolower($pc['name']);
            $prevMap[$k] = ($prevMap[$k] ?? 0) + ($pc['qty'] ?? 1);
        }
        $currMap = [];
        foreach ($snapCards as $sc) {
            $k = mb_strtolower($sc['name']);
            $currMap[$k] = ($currMap[$k] ?? 0) + $sc['qty'];
        }
        // Find added
        foreach ($currMap as $k => $qty) {
            $prevQty = $prevMap[$k] ?? 0;
            if ($qty > $prevQty) {
                // Find the display name
                $displayName = $k;
                foreach ($snapCards as $sc) {
                    if (mb_strtolower($sc['name']) === $k) { $displayName = $sc['name']; break; }
                }
                $added[] = ['name' => $displayName, 'qty' => $qty - $prevQty];
            }
        }
        // Find removed
        foreach ($prevMap as $k => $qty) {
            $currQty = $currMap[$k] ?? 0;
            if ($qty > $currQty) {
                $displayName = $k;
                foreach ($prevCards as $pc) {
                    if (mb_strtolower($pc['name']) === $k) { $displayName = $pc['name']; break; }
                }
                $removed[] = ['name' => $displayName, 'qty' => $qty - $currQty];
            }
        }

        // If nothing changed, don't save unless notes provided
        if (empty($added) && empty($removed) && $notes === '') {
            json_out(['ok' => true, 'skipped' => true, 'reason' => 'No changes detected',
                       'version_num' => (int) $prev['version_num']]);
        }
    }

    // Cap versions at 200 per deck
    $st = $pdo->prepare('SELECT COUNT(*) FROM deck_versions WHERE user_id = ? AND deck_id = ?');
    $st->execute([$user['id'], $deckId]);
    if ((int) $st->fetchColumn() >= 200) {
        // Delete the oldest
        $pdo->prepare('DELETE FROM deck_versions WHERE user_id = ? AND deck_id = ?
            ORDER BY version_num ASC LIMIT 1')->execute([$user['id'], $deckId]);
    }

    $st = $pdo->prepare('INSERT INTO deck_versions
        (user_id, deck_id, version_num, deck_name, card_count, cards_added, cards_removed, snapshot, notes, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NOW())');
    $st->execute([
        $user['id'], $deckId, $nextVer,
        mb_substr($deckName, 0, 120),
        $cardCount,
        $added ? json_encode($added, JSON_UNESCAPED_UNICODE) : null,
        $removed ? json_encode($removed, JSON_UNESCAPED_UNICODE) : null,
        json_encode($snapCards, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES),
        $notes !== '' ? mb_substr($notes, 0, 500) : null,
    ]);

    json_out([
        'ok' => true,
        'version_num' => $nextVer,
        'card_count' => $cardCount,
        'added_count' => count($added),
        'removed_count' => count($removed),
    ]);

// ---------------------------------------------------------------- list versions
case 'list':
    if ($method !== 'GET') fail('GET required', 405);
    $user = require_user();
    $deckId = trim($_GET['deck_id'] ?? '');
    if ($deckId === '') fail('deck_id required');

    $pdo = db();
    $st = $pdo->prepare('SELECT id, version_num, deck_name, card_count, cards_added, cards_removed, notes, created_at
        FROM deck_versions WHERE user_id = ? AND deck_id = ? ORDER BY version_num DESC');
    $st->execute([$user['id'], $deckId]);
    $versions = [];
    foreach ($st as $row) {
        $versions[] = [
            'id' => (int) $row['id'],
            'version_num' => (int) $row['version_num'],
            'deck_name' => $row['deck_name'],
            'card_count' => (int) $row['card_count'],
            'cards_added' => $row['cards_added'] ? json_decode($row['cards_added'], true) : [],
            'cards_removed' => $row['cards_removed'] ? json_decode($row['cards_removed'], true) : [],
            'notes' => $row['notes'],
            'created_at' => $row['created_at'],
        ];
    }
    json_out(['ok' => true, 'versions' => $versions]);

// ---------------------------------------------------------------- get snapshot
case 'get':
    if ($method !== 'GET') fail('GET required', 405);
    $user = require_user();
    $deckId = trim($_GET['deck_id'] ?? '');
    $verNum = (int) ($_GET['version_num'] ?? 0);
    if ($deckId === '' || $verNum < 1) fail('deck_id and version_num required');

    $pdo = db();
    $st = $pdo->prepare('SELECT snapshot, deck_name, card_count, notes, created_at
        FROM deck_versions WHERE user_id = ? AND deck_id = ? AND version_num = ?');
    $st->execute([$user['id'], $deckId, $verNum]);
    $row = $st->fetch();
    if (!$row) fail('Version not found', 404);

    json_out([
        'ok' => true,
        'version_num' => $verNum,
        'deck_name' => $row['deck_name'],
        'card_count' => (int) $row['card_count'],
        'cards' => json_decode($row['snapshot'], true) ?: [],
        'notes' => $row['notes'],
        'created_at' => $row['created_at'],
    ]);

// ---------------------------------------------------------------- compare two versions
case 'compare':
    if ($method !== 'GET') fail('GET required', 405);
    $user = require_user();
    $deckId = trim($_GET['deck_id'] ?? '');
    $v1 = (int) ($_GET['v1'] ?? 0);
    $v2 = (int) ($_GET['v2'] ?? 0);
    if ($deckId === '' || $v1 < 1 || $v2 < 1) fail('deck_id, v1 and v2 required');
    if ($v1 === $v2) fail('v1 and v2 must be different');

    $pdo = db();
    $st = $pdo->prepare('SELECT version_num, snapshot, deck_name, card_count, notes, created_at
        FROM deck_versions WHERE user_id = ? AND deck_id = ? AND version_num IN (?, ?)');
    $st->execute([$user['id'], $deckId, $v1, $v2]);
    $rows = $st->fetchAll();
    if (count($rows) < 2) fail('One or both versions not found', 404);

    $byVer = [];
    foreach ($rows as $r) $byVer[(int) $r['version_num']] = $r;

    $cards1 = json_decode($byVer[$v1]['snapshot'], true) ?: [];
    $cards2 = json_decode($byVer[$v2]['snapshot'], true) ?: [];

    // Build maps
    $map1 = []; $map2 = [];
    foreach ($cards1 as $c) { $k = mb_strtolower($c['name']); $map1[$k] = ['name' => $c['name'], 'qty' => ($map1[$k]['qty'] ?? 0) + ($c['qty'] ?? 1)]; }
    foreach ($cards2 as $c) { $k = mb_strtolower($c['name']); $map2[$k] = ['name' => $c['name'], 'qty' => ($map2[$k]['qty'] ?? 0) + ($c['qty'] ?? 1)]; }

    $allKeys = array_unique(array_merge(array_keys($map1), array_keys($map2)));
    sort($allKeys);

    $added = []; $removed = []; $unchanged = [];
    foreach ($allKeys as $k) {
        $q1 = $map1[$k]['qty'] ?? 0;
        $q2 = $map2[$k]['qty'] ?? 0;
        $name = $map2[$k]['name'] ?? $map1[$k]['name'] ?? $k;
        if ($q1 === 0) {
            $added[] = ['name' => $name, 'qty' => $q2];
        } elseif ($q2 === 0) {
            $removed[] = ['name' => $name, 'qty' => $q1];
        } elseif ($q1 !== $q2) {
            $added[] = ['name' => $name, 'qty' => $q2 - $q1, 'note' => "qty {$q1}→{$q2}"];
        } else {
            $unchanged[] = ['name' => $name, 'qty' => $q1];
        }
    }

    $vInfo = function($v) use ($byVer) {
        return [
            'version_num' => (int) $byVer[$v]['version_num'],
            'deck_name' => $byVer[$v]['deck_name'],
            'card_count' => (int) $byVer[$v]['card_count'],
            'notes' => $byVer[$v]['notes'],
            'created_at' => $byVer[$v]['created_at'],
        ];
    };

    json_out([
        'ok' => true,
        'v1' => $vInfo($v1),
        'v2' => $vInfo($v2),
        'added' => $added,
        'removed' => $removed,
        'unchanged_count' => count($unchanged),
    ]);

// ---------------------------------------------------------------- update notes
case 'update_notes':
    if ($method !== 'POST') fail('POST required', 405);
    $user = require_user();
    $body = read_json_body();
    $deckId = trim((string) ($body['deck_id'] ?? ''));
    $verNum = (int) ($body['version_num'] ?? 0);
    $notes  = trim((string) ($body['notes'] ?? ''));
    if ($deckId === '' || $verNum < 1) fail('deck_id and version_num required');

    $pdo = db();
    $st = $pdo->prepare('UPDATE deck_versions SET notes = ? WHERE user_id = ? AND deck_id = ? AND version_num = ?');
    $st->execute([mb_substr($notes, 0, 500), $user['id'], $deckId, $verNum]);
    if ($st->rowCount() === 0) fail('Version not found', 404);
    json_out(['ok' => true]);

// ---------------------------------------------------------------- delete version
case 'delete':
    if ($method !== 'POST') fail('POST required', 405);
    $user = require_user();
    $body = read_json_body();
    $deckId = trim((string) ($body['deck_id'] ?? ''));
    $verNum = (int) ($body['version_num'] ?? 0);
    if ($deckId === '' || $verNum < 1) fail('deck_id and version_num required');

    $pdo = db();
    $st = $pdo->prepare('DELETE FROM deck_versions WHERE user_id = ? AND deck_id = ? AND version_num = ?');
    $st->execute([$user['id'], $deckId, $verNum]);
    if ($st->rowCount() === 0) fail('Version not found', 404);
    json_out(['ok' => true]);

// ---------------------------------------------------------------- version win rates (cross-ref games)
case 'win_rates':
    if ($method !== 'GET') fail('GET required', 405);
    $user = require_user();
    $deckId  = trim($_GET['deck_id'] ?? '');
    $deckName = trim($_GET['deck_name'] ?? '');
    if ($deckId === '' || $deckName === '') fail('deck_id and deck_name required');

    $pdo = db();

    // Get all versions with their date ranges
    $st = $pdo->prepare('SELECT version_num, created_at FROM deck_versions
        WHERE user_id = ? AND deck_id = ? ORDER BY version_num ASC');
    $st->execute([$user['id'], $deckId]);
    $vers = $st->fetchAll();
    if (!$vers) { json_out(['ok' => true, 'rates' => []]); }

    // Get all games where user played this deck name
    $st = $pdo->prepare('SELECT g.played_at, gp.placement
        FROM game_players gp JOIN games g ON g.id = gp.game_id
        WHERE gp.user_id = ? AND LOWER(gp.deck_name) = LOWER(?)
        ORDER BY g.played_at ASC');
    $st->execute([$user['id'], $deckName]);
    $games = $st->fetchAll();

    // Map games to versions by date
    $rates = [];
    foreach ($vers as $i => $v) {
        $from = $v['created_at'];
        $to = isset($vers[$i + 1]) ? $vers[$i + 1]['created_at'] : '9999-12-31';
        $wins = 0; $total = 0;
        foreach ($games as $gm) {
            if ($gm['played_at'] >= $from && $gm['played_at'] < $to) {
                $total++;
                if ((int) $gm['placement'] === 1) $wins++;
            }
        }
        $rates[] = [
            'version_num' => (int) $v['version_num'],
            'games' => $total,
            'wins' => $wins,
            'rate' => $total > 0 ? round($wins / $total * 100) : null,
        ];
    }
    json_out(['ok' => true, 'rates' => $rates]);

default:
    fail('Unknown action: ' . $action, 404);
}
