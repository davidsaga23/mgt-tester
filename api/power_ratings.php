<?php
/**
 * Phase 3.3 — Power Level & Bracket Rating API
 * Endpoints: rate, list, stats, recommend, calibration, delete
 */
declare(strict_types=1);
require __DIR__ . '/bootstrap.php';

$user   = require_user();
$body   = read_json_body();
$action = $_GET['action'] ?? $body['action'] ?? '';

switch ($action) {

// ---------------------------------------------------------------- rate
case 'rate':
    $deckId   = trim($body['deck_id'] ?? '');
    $bracket  = (int) ($body['bracket'] ?? 2);
    $power    = (int) ($body['power_level'] ?? 5);
    $gcCount  = (int) ($body['game_changers_count'] ?? 0);
    $gcList   = $body['game_changers_list'] ?? null;
    $context  = trim($body['context'] ?? 'general');
    $gameId   = !empty($body['game_id']) ? (int) $body['game_id'] : null;
    $notes    = trim($body['notes'] ?? '');

    if ($deckId === '') fail('deck_id required');
    if ($bracket < 1 || $bracket > 5) fail('bracket must be 1-5');
    if ($power < 1 || $power > 10) fail('power_level must be 1-10');
    if (!in_array($context, ['general', 'pregame', 'postgame'])) $context = 'general';
    if (strlen($notes) > 500) $notes = substr($notes, 0, 500);

    $pdo = db();
    // Cap at 100 ratings per deck
    $cnt = $pdo->prepare('SELECT COUNT(*) FROM power_ratings WHERE user_id = ? AND deck_id = ?');
    $cnt->execute([$user['id'], $deckId]);
    if ((int) $cnt->fetchColumn() >= 100) {
        // delete oldest
        $pdo->prepare('DELETE FROM power_ratings WHERE id = (
            SELECT id FROM (SELECT id FROM power_ratings WHERE user_id = ? AND deck_id = ? ORDER BY created_at ASC LIMIT 1) t
        )')->execute([$user['id'], $deckId]);
    }

    $st = $pdo->prepare('INSERT INTO power_ratings
        (user_id, deck_id, bracket, power_level, game_changers_count, game_changers_list, context, game_id, notes, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NOW())');
    $st->execute([
        $user['id'], $deckId, $bracket, $power, $gcCount,
        $gcList ? json_encode($gcList) : null,
        $context, $gameId, $notes ?: null
    ]);

    json_out(['ok' => true, 'id' => (int) $pdo->lastInsertId()]);

// ---------------------------------------------------------------- list
case 'list':
    $deckId = trim($_GET['deck_id'] ?? '');
    if ($deckId === '') fail('deck_id required');

    $pdo = db();
    $st = $pdo->prepare('SELECT id, bracket, power_level, game_changers_count, game_changers_list,
        context, game_id, notes, created_at
        FROM power_ratings WHERE user_id = ? AND deck_id = ? ORDER BY created_at DESC LIMIT 50');
    $st->execute([$user['id'], $deckId]);
    $rows = $st->fetchAll(PDO::FETCH_ASSOC);
    foreach ($rows as &$r) {
        $r['id'] = (int) $r['id'];
        $r['bracket'] = (int) $r['bracket'];
        $r['power_level'] = (int) $r['power_level'];
        $r['game_changers_count'] = (int) $r['game_changers_count'];
        $r['game_changers_list'] = $r['game_changers_list'] ? json_decode($r['game_changers_list'], true) : [];
        $r['game_id'] = $r['game_id'] ? (int) $r['game_id'] : null;
    }
    json_out(['ok' => true, 'ratings' => $rows]);

// ---------------------------------------------------------------- stats
case 'stats':
    $deckId = trim($_GET['deck_id'] ?? '');
    if ($deckId === '') fail('deck_id required');

    $pdo = db();

    // Average bracket and power level
    $st = $pdo->prepare('SELECT
        COUNT(*) as total_ratings,
        ROUND(AVG(bracket), 1) as avg_bracket,
        ROUND(AVG(power_level), 1) as avg_power,
        ROUND(AVG(game_changers_count), 1) as avg_gc,
        MIN(bracket) as min_bracket, MAX(bracket) as max_bracket,
        MIN(power_level) as min_power, MAX(power_level) as max_power
        FROM power_ratings WHERE user_id = ? AND deck_id = ?');
    $st->execute([$user['id'], $deckId]);
    $stats = $st->fetch(PDO::FETCH_ASSOC);

    // Bracket distribution
    $st2 = $pdo->prepare('SELECT bracket, COUNT(*) as cnt
        FROM power_ratings WHERE user_id = ? AND deck_id = ?
        GROUP BY bracket ORDER BY bracket');
    $st2->execute([$user['id'], $deckId]);
    $dist = [];
    while ($r = $st2->fetch(PDO::FETCH_ASSOC)) {
        $dist[(int)$r['bracket']] = (int)$r['cnt'];
    }

    // Power level over time (last 20 ratings)
    $st3 = $pdo->prepare('SELECT power_level, bracket, created_at
        FROM power_ratings WHERE user_id = ? AND deck_id = ?
        ORDER BY created_at DESC LIMIT 20');
    $st3->execute([$user['id'], $deckId]);
    $trend = array_reverse($st3->fetchAll(PDO::FETCH_ASSOC));

    json_out(['ok' => true, 'stats' => $stats, 'distribution' => $dist, 'trend' => $trend]);

// ---------------------------------------------------------------- calibration
case 'calibration':
    $deckId = trim($_GET['deck_id'] ?? '');
    if ($deckId === '') fail('deck_id required');

    $pdo = db();

    // Get all pre-game ratings linked to games
    $st = $pdo->prepare('SELECT pr.id, pr.bracket, pr.power_level, pr.game_id, pr.created_at,
        gp.placement
        FROM power_ratings pr
        LEFT JOIN game_players gp ON gp.game_id = pr.game_id AND gp.user_id = pr.user_id
        WHERE pr.user_id = ? AND pr.deck_id = ? AND pr.game_id IS NOT NULL
        ORDER BY pr.created_at DESC LIMIT 50');
    $st->execute([$user['id'], $deckId]);
    $rows = $st->fetchAll(PDO::FETCH_ASSOC);

    // Also get win rates by bracket
    $st2 = $pdo->prepare('SELECT pr.bracket,
        COUNT(*) as games,
        SUM(CASE WHEN gp.placement = 1 THEN 1 ELSE 0 END) as wins
        FROM power_ratings pr
        JOIN game_players gp ON gp.game_id = pr.game_id AND gp.user_id = pr.user_id
        WHERE pr.user_id = ? AND pr.deck_id = ? AND pr.game_id IS NOT NULL
        GROUP BY pr.bracket ORDER BY pr.bracket');
    $st2->execute([$user['id'], $deckId]);
    $byBracket = [];
    while ($r = $st2->fetch(PDO::FETCH_ASSOC)) {
        $byBracket[(int)$r['bracket']] = [
            'games' => (int)$r['games'],
            'wins' => (int)$r['wins'],
            'rate' => (int)$r['games'] > 0 ? round((int)$r['wins'] / (int)$r['games'] * 100) : 0
        ];
    }

    // Win rate by power level
    $st3 = $pdo->prepare('SELECT pr.power_level,
        COUNT(*) as games,
        SUM(CASE WHEN gp.placement = 1 THEN 1 ELSE 0 END) as wins
        FROM power_ratings pr
        JOIN game_players gp ON gp.game_id = pr.game_id AND gp.user_id = pr.user_id
        WHERE pr.user_id = ? AND pr.deck_id = ? AND pr.game_id IS NOT NULL
        GROUP BY pr.power_level ORDER BY pr.power_level');
    $st3->execute([$user['id'], $deckId]);
    $byPower = [];
    while ($r = $st3->fetch(PDO::FETCH_ASSOC)) {
        $byPower[(int)$r['power_level']] = [
            'games' => (int)$r['games'],
            'wins' => (int)$r['wins'],
            'rate' => (int)$r['games'] > 0 ? round((int)$r['wins'] / (int)$r['games'] * 100) : 0
        ];
    }

    json_out(['ok' => true, 'games' => $rows, 'by_bracket' => $byBracket, 'by_power' => $byPower]);

// ---------------------------------------------------------------- recommend
case 'recommend':
    $gcCount = (int) ($_GET['gc_count'] ?? 0);
    $cardCount = (int) ($_GET['card_count'] ?? 0);

    // Bracket recommendation based on Game Changers count
    // Bracket 1 & 2: 0 Game Changers
    // Bracket 3: up to 3 Game Changers
    // Bracket 4+: any number
    if ($gcCount === 0) {
        $rec = ['min_bracket' => 1, 'max_bracket' => 2,
            'reason' => 'No Game Changers detected. This deck fits Bracket 1 (Exhibition) or Bracket 2 (Core).'];
    } elseif ($gcCount <= 3) {
        $rec = ['min_bracket' => 3, 'max_bracket' => 3,
            'reason' => "$gcCount Game Changer(s) detected. This deck fits Bracket 3 (Upgraded), which allows up to 3 Game Changers."];
    } else {
        $rec = ['min_bracket' => 4, 'max_bracket' => 5,
            'reason' => "$gcCount Game Changers detected. This deck fits Bracket 4 (Optimized) or Bracket 5 (cEDH)."];
    }
    $rec['gc_count'] = $gcCount;
    json_out(['ok' => true, 'recommendation' => $rec]);

// ---------------------------------------------------------------- delete
case 'delete':
    $ratingId = (int) ($body['id'] ?? 0);
    if (!$ratingId) fail('id required');

    $pdo = db();
    $st = $pdo->prepare('DELETE FROM power_ratings WHERE id = ? AND user_id = ?');
    $st->execute([$ratingId, $user['id']]);
    json_out(['ok' => true, 'deleted' => $st->rowCount()]);

default:
    fail('Unknown action: ' . $action);
}
