<?php
/**
 * AI match records, so the Smart opponent can later learn from real games (see docs/AI.md).
 *
 *   POST api/ai_games.php  {level, aiDeck, playerDeck, aiCommander, playerCommander, winner, reason, turns,
 *                           finalLife: {player, ai}, durationSec, log: [lines]}        -> {ok, id}
 *   GET  api/ai_games.php?stats=1   -> {ok, mine: {level: {won, lost, other}}, all?: {...}}  (all = admins only)
 *   GET  api/ai_games.php?recent=N  -> {ok, games: [...]}  (admins only; full records for lesson writing)
 *
 * Signed-in users only; 60 recorded games per user per day.
 */
require __DIR__ . '/bootstrap.php';

$pdo = db();
if (!$pdo) {
    fail('Game records need the server database; it is not configured.', 503);
}
$pdo->exec('CREATE TABLE IF NOT EXISTS ai_games (
    id               INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id          INT UNSIGNED NOT NULL,
    level            VARCHAR(16)  NOT NULL,
    ai_deck          VARCHAR(160) DEFAULT NULL,
    player_deck      VARCHAR(160) DEFAULT NULL,
    ai_commander     VARCHAR(160) DEFAULT NULL,
    player_commander VARCHAR(160) DEFAULT NULL,
    winner           VARCHAR(8)   NOT NULL,
    reason           VARCHAR(200) DEFAULT NULL,
    turns            SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    data             MEDIUMTEXT   DEFAULT NULL,
    created_at       DATETIME     NOT NULL,
    INDEX ag_user (user_id, created_at),
    INDEX ag_level (level)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci');

$user = require_user();
$uid = (int) $user['id'];

if ($_SERVER['REQUEST_METHOD'] === 'GET') {
    $tally = function (array $rows): array {
        $out = [];
        foreach ($rows as $r) {
            $lv = $r['level'];
            $out[$lv] = $out[$lv] ?? ['won' => 0, 'lost' => 0, 'other' => 0];
            $key = $r['winner'] === 'player' ? 'won' : ($r['winner'] === 'ai' ? 'lost' : 'other');
            $out[$lv][$key] += (int) $r['n'];
        }
        return $out;
    };
    if (isset($_GET['recent'])) {
        if (!is_admin($uid)) {
            fail('Admins only', 403);
        }
        $n = max(1, min(100, (int) $_GET['recent']));
        $st = $pdo->prepare('SELECT id, level, ai_deck, player_deck, ai_commander, player_commander, winner, reason, turns, data, created_at FROM ai_games ORDER BY id DESC LIMIT ' . $n);
        $st->execute();
        $games = array_map(function ($g) { $g['data'] = json_decode((string) $g['data'], true); return $g; }, $st->fetchAll());
        json_out(['ok' => true, 'games' => $games]);
    }
    $st = $pdo->prepare('SELECT level, winner, COUNT(*) n FROM ai_games WHERE user_id = ? GROUP BY level, winner');
    $st->execute([$uid]);
    $res = ['ok' => true, 'mine' => $tally($st->fetchAll())];
    if (is_admin($uid)) {
        $res['all'] = $tally($pdo->query('SELECT level, winner, COUNT(*) n FROM ai_games GROUP BY level, winner')->fetchAll());
    }
    json_out($res);
}

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    fail('Use POST', 405);
}
if (!rate_limit_allow('ai_games:' . $uid, 60, 86400)) {
    fail('Too many games recorded today', 429);
}
$in = read_json_body();
$s = fn($k, $max) => mb_substr(trim((string) ($in[$k] ?? '')), 0, $max);
$level = in_array($in['level'] ?? '', ['classic', 'smart', 'smart_plus'], true) ? $in['level'] : 'classic';
$winner = in_array($in['winner'] ?? '', ['player', 'ai', 'none'], true) ? $in['winner'] : 'none';
$log = array_slice(array_map(fn($l) => mb_substr((string) $l, 0, 200), is_array($in['log'] ?? null) ? $in['log'] : []), -150);
$data = [
    'finalLife' => ['player' => (int) ($in['finalLife']['player'] ?? 0), 'ai' => (int) ($in['finalLife']['ai'] ?? 0)],
    'durationSec' => max(0, (int) ($in['durationSec'] ?? 0)),
    'log' => $log,
];
$pdo->prepare('INSERT INTO ai_games (user_id, level, ai_deck, player_deck, ai_commander, player_commander, winner, reason, turns, data, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NOW())')
    ->execute([$uid, $level, $s('aiDeck', 160), $s('playerDeck', 160), $s('aiCommander', 160), $s('playerCommander', 160), $winner, $s('reason', 200),
        max(0, min(999, (int) ($in['turns'] ?? 0))), json_encode($data, JSON_UNESCAPED_UNICODE)]);
json_out(['ok' => true, 'id' => (int) $pdo->lastInsertId()]);
