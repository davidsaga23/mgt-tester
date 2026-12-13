<?php
/**
 * Playgroup / Pod Management API  (Phase 3.1)
 *
 *   POST  ?action=create        {name}                            -> {ok, group}
 *   GET   ?action=list                                            -> {ok, groups[]}
 *   GET   ?action=get&id=N                                        -> {ok, group, members[], recentGames[]}
 *   POST  ?action=join           {code}                           -> {ok, group}
 *   POST  ?action=leave          {id}                             -> {ok}
 *   POST  ?action=delete         {id}                             -> {ok}
 *   POST  ?action=log_game       {playgroup_id, played_at?, duration_minutes?, notes?, players[]}
 *                                                                 -> {ok, game}
 *   POST  ?action=delete_game    {id}                             -> {ok}
 *   GET   ?action=games&id=N&offset=0&limit=20                    -> {ok, games[], total}
 *   GET   ?action=stats&id=N                                      -> {ok, stats}
 *   POST  ?action=poll_create    {playgroup_id, message?, hours?} -> {ok, poll}
 *   GET   ?action=poll&id=N      (playgroup_id)                   -> {ok, poll, responses[]}
 *   POST  ?action=poll_respond   {poll_id, status, note?}         -> {ok}
 *   GET   ?action=member_decks&id=N&user_id=M                     -> {ok, decks[]}
 */
require __DIR__ . '/bootstrap.php';

$pdo = db();
if (!$pdo) {
    fail('Database not configured.', 503);
}
$action = (string) ($_GET['action'] ?? '');
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';

// ---------------------------------------------------------------- helpers

function pg_code(): string
{
    return share_code(); // reuse the 8-char generator from bootstrap
}

/** Verify user belongs to a playgroup; returns the membership row or fails. */
function require_membership(PDO $pdo, int $userId, int $pgId): array
{
    $st = $pdo->prepare('SELECT * FROM playgroup_members WHERE playgroup_id = ? AND user_id = ?');
    $st->execute([$pgId, $userId]);
    $row = $st->fetch();
    if (!$row) {
        fail('You are not a member of this playgroup.', 403);
    }
    return $row;
}

/** Compact group object for API responses. */
function group_summary(PDO $pdo, int $pgId): array
{
    $st = $pdo->prepare('SELECT p.*, COUNT(m.id) AS member_count
        FROM playgroups p LEFT JOIN playgroup_members m ON m.playgroup_id = p.id
        WHERE p.id = ? GROUP BY p.id');
    $st->execute([$pgId]);
    $row = $st->fetch();
    if (!$row) {
        fail('Playgroup not found.', 404);
    }
    return [
        'id'           => (int) $row['id'],
        'name'         => $row['name'],
        'code'         => $row['code'],
        'created_by'   => (int) $row['created_by'],
        'created_at'   => $row['created_at'],
        'member_count' => (int) $row['member_count'],
    ];
}

// ================================================================ actions

// ---- CREATE playgroup
if ($action === 'create' && $method === 'POST') {
    $u = require_user();
    $body = read_json_body();
    $name = trim((string) ($body['name'] ?? ''));
    if ($name === '' || mb_strlen($name) > 120) {
        fail('Playgroup name is required (max 120 chars).');
    }
    // Limit: max 20 playgroups per user
    $st = $pdo->prepare('SELECT COUNT(*) FROM playgroup_members WHERE user_id = ?');
    $st->execute([$u['id']]);
    if ((int) $st->fetchColumn() >= 20) {
        fail('You can be in at most 20 playgroups.');
    }
    $code = pg_code();
    // Ensure unique code (extremely unlikely collision)
    for ($i = 0; $i < 5; $i++) {
        $chk = $pdo->prepare('SELECT id FROM playgroups WHERE code = ?');
        $chk->execute([$code]);
        if (!$chk->fetch()) break;
        $code = pg_code();
    }
    $pdo->beginTransaction();
    try {
        $pdo->prepare('INSERT INTO playgroups (name, code, created_by, created_at) VALUES (?, ?, ?, NOW())')
            ->execute([$name, $code, $u['id']]);
        $pgId = (int) $pdo->lastInsertId();
        $pdo->prepare('INSERT INTO playgroup_members (playgroup_id, user_id, role, joined_at) VALUES (?, ?, "owner", NOW())')
            ->execute([$pgId, $u['id']]);
        $pdo->commit();
    } catch (Throwable $e) {
        $pdo->rollBack();
        fail('Could not create playgroup.', 500);
    }
    json_out(['ok' => true, 'group' => group_summary($pdo, $pgId)]);
}

// ---- LIST user's playgroups
if ($action === 'list') {
    $u = require_user();
    $st = $pdo->prepare('SELECT p.id, p.name, p.code, p.created_by, p.created_at,
            COUNT(m2.id) AS member_count,
            (SELECT COUNT(*) FROM games g WHERE g.playgroup_id = p.id) AS game_count
        FROM playgroup_members m
        JOIN playgroups p ON p.id = m.playgroup_id
        LEFT JOIN playgroup_members m2 ON m2.playgroup_id = p.id
        WHERE m.user_id = ?
        GROUP BY p.id
        ORDER BY p.name');
    $st->execute([$u['id']]);
    $groups = [];
    foreach ($st as $row) {
        $groups[] = [
            'id'           => (int) $row['id'],
            'name'         => $row['name'],
            'code'         => $row['code'],
            'created_by'   => (int) $row['created_by'],
            'created_at'   => $row['created_at'],
            'member_count' => (int) $row['member_count'],
            'game_count'   => (int) $row['game_count'],
        ];
    }
    json_out(['ok' => true, 'groups' => $groups]);
}

// ---- GET playgroup detail
if ($action === 'get') {
    $u = require_user();
    $pgId = (int) ($_GET['id'] ?? 0);
    if ($pgId <= 0) fail('Missing playgroup id.');
    require_membership($pdo, $u['id'], $pgId);
    $group = group_summary($pdo, $pgId);

    // Members
    $st = $pdo->prepare('SELECT m.user_id, m.role, m.joined_at, u.username, u.display_name
        FROM playgroup_members m JOIN users u ON u.id = m.user_id
        WHERE m.playgroup_id = ? ORDER BY m.joined_at');
    $st->execute([$pgId]);
    $members = [];
    foreach ($st as $row) {
        $members[] = [
            'user_id'      => (int) $row['user_id'],
            'username'     => $row['username'],
            'display_name' => $row['display_name'],
            'role'         => $row['role'],
            'joined_at'    => $row['joined_at'],
        ];
    }

    // Recent games (last 5)
    $st = $pdo->prepare('SELECT g.*, u.display_name AS logged_by_name
        FROM games g JOIN users u ON u.id = g.logged_by
        WHERE g.playgroup_id = ? ORDER BY g.played_at DESC LIMIT 5');
    $st->execute([$pgId]);
    $recentGames = [];
    foreach ($st as $row) {
        $gameId = (int) $row['id'];
        $ps = $pdo->prepare('SELECT * FROM game_players WHERE game_id = ? ORDER BY placement');
        $ps->execute([$gameId]);
        $players = [];
        foreach ($ps as $p) {
            $players[] = [
                'user_id'     => $p['user_id'] ? (int) $p['user_id'] : null,
                'player_name' => $p['player_name'],
                'deck_name'   => $p['deck_name'],
                'commander'   => $p['commander'],
                'placement'   => (int) $p['placement'],
            ];
        }
        $recentGames[] = [
            'id'               => $gameId,
            'played_at'        => $row['played_at'],
            'duration_minutes' => $row['duration_minutes'] ? (int) $row['duration_minutes'] : null,
            'notes'            => $row['notes'],
            'logged_by'        => (int) $row['logged_by'],
            'logged_by_name'   => $row['logged_by_name'],
            'players'          => $players,
        ];
    }

    // Active poll
    $st = $pdo->prepare('SELECT * FROM playgroup_polls WHERE playgroup_id = ? AND expires_at > NOW() ORDER BY created_at DESC LIMIT 1');
    $st->execute([$pgId]);
    $poll = $st->fetch();
    $activePoll = null;
    if ($poll) {
        $rs = $pdo->prepare('SELECT pr.*, u.display_name FROM poll_responses pr JOIN users u ON u.id = pr.user_id WHERE pr.poll_id = ?');
        $rs->execute([$poll['id']]);
        $responses = [];
        foreach ($rs as $r) {
            $responses[] = [
                'user_id'      => (int) $r['user_id'],
                'display_name' => $r['display_name'],
                'status'       => $r['status'],
                'note'         => $r['note'],
                'responded_at' => $r['responded_at'],
            ];
        }
        $activePoll = [
            'id'         => (int) $poll['id'],
            'message'    => $poll['message'],
            'created_by' => (int) $poll['created_by'],
            'created_at' => $poll['created_at'],
            'expires_at' => $poll['expires_at'],
            'responses'  => $responses,
        ];
    }

    json_out(['ok' => true, 'group' => $group, 'members' => $members,
        'recentGames' => $recentGames, 'activePoll' => $activePoll]);
}

// ---- JOIN playgroup by code
if ($action === 'join' && $method === 'POST') {
    $u = require_user();
    $body = read_json_body();
    $code = strtoupper(trim((string) ($body['code'] ?? '')));
    if (!preg_match('/^[A-Z0-9]{8}$/', $code)) {
        fail('Invalid join code.');
    }
    $st = $pdo->prepare('SELECT id FROM playgroups WHERE code = ?');
    $st->execute([$code]);
    $pg = $st->fetch();
    if (!$pg) {
        fail('No playgroup found with that code.', 404);
    }
    $pgId = (int) $pg['id'];
    // Already a member?
    $st = $pdo->prepare('SELECT id FROM playgroup_members WHERE playgroup_id = ? AND user_id = ?');
    $st->execute([$pgId, $u['id']]);
    if ($st->fetch()) {
        fail('You are already in this playgroup.', 409);
    }
    // Max 20 groups per user
    $st = $pdo->prepare('SELECT COUNT(*) FROM playgroup_members WHERE user_id = ?');
    $st->execute([$u['id']]);
    if ((int) $st->fetchColumn() >= 20) {
        fail('You can be in at most 20 playgroups.');
    }
    // Max 50 members per group
    $st = $pdo->prepare('SELECT COUNT(*) FROM playgroup_members WHERE playgroup_id = ?');
    $st->execute([$pgId]);
    if ((int) $st->fetchColumn() >= 50) {
        fail('This playgroup is full (max 50 members).');
    }
    $pdo->prepare('INSERT INTO playgroup_members (playgroup_id, user_id, role, joined_at) VALUES (?, ?, "member", NOW())')
        ->execute([$pgId, $u['id']]);
    json_out(['ok' => true, 'group' => group_summary($pdo, $pgId)]);
}

// ---- LEAVE playgroup
if ($action === 'leave' && $method === 'POST') {
    $u = require_user();
    $body = read_json_body();
    $pgId = (int) ($body['id'] ?? 0);
    if ($pgId <= 0) fail('Missing playgroup id.');
    $mem = require_membership($pdo, $u['id'], $pgId);

    // If owner, transfer ownership to next member or delete group
    if ($mem['role'] === 'owner') {
        $next = $pdo->prepare('SELECT id, user_id FROM playgroup_members WHERE playgroup_id = ? AND user_id != ? ORDER BY joined_at LIMIT 1');
        $next->execute([$pgId, $u['id']]);
        $nextMem = $next->fetch();
        if ($nextMem) {
            $pdo->prepare('UPDATE playgroup_members SET role = "owner" WHERE id = ?')->execute([$nextMem['id']]);
            $pdo->prepare('UPDATE playgroups SET created_by = ? WHERE id = ?')->execute([$nextMem['user_id'], $pgId]);
        } else {
            // Last member, delete the group and all data
            $pdo->prepare('DELETE FROM poll_responses WHERE poll_id IN (SELECT id FROM playgroup_polls WHERE playgroup_id = ?)')->execute([$pgId]);
            $pdo->prepare('DELETE FROM playgroup_polls WHERE playgroup_id = ?')->execute([$pgId]);
            $pdo->prepare('DELETE FROM game_players WHERE game_id IN (SELECT id FROM games WHERE playgroup_id = ?)')->execute([$pgId]);
            $pdo->prepare('DELETE FROM games WHERE playgroup_id = ?')->execute([$pgId]);
            $pdo->prepare('DELETE FROM playgroup_members WHERE playgroup_id = ?')->execute([$pgId]);
            $pdo->prepare('DELETE FROM playgroups WHERE id = ?')->execute([$pgId]);
            json_out(['ok' => true, 'deleted' => true]);
        }
    }
    $pdo->prepare('DELETE FROM playgroup_members WHERE playgroup_id = ? AND user_id = ?')->execute([$pgId, $u['id']]);
    json_out(['ok' => true]);
}

// ---- DELETE playgroup (owner only)
if ($action === 'delete' && $method === 'POST') {
    $u = require_user();
    $body = read_json_body();
    $pgId = (int) ($body['id'] ?? 0);
    if ($pgId <= 0) fail('Missing playgroup id.');
    $mem = require_membership($pdo, $u['id'], $pgId);
    if ($mem['role'] !== 'owner') {
        fail('Only the group owner can delete it.', 403);
    }
    $pdo->prepare('DELETE FROM poll_responses WHERE poll_id IN (SELECT id FROM playgroup_polls WHERE playgroup_id = ?)')->execute([$pgId]);
    $pdo->prepare('DELETE FROM playgroup_polls WHERE playgroup_id = ?')->execute([$pgId]);
    $pdo->prepare('DELETE FROM game_players WHERE game_id IN (SELECT id FROM games WHERE playgroup_id = ?)')->execute([$pgId]);
    $pdo->prepare('DELETE FROM games WHERE playgroup_id = ?')->execute([$pgId]);
    $pdo->prepare('DELETE FROM playgroup_members WHERE playgroup_id = ?')->execute([$pgId]);
    $pdo->prepare('DELETE FROM playgroups WHERE id = ?')->execute([$pgId]);
    json_out(['ok' => true]);
}

// ---- LOG GAME
if ($action === 'log_game' && $method === 'POST') {
    $u = require_user();
    $body = read_json_body();
    $pgId = (int) ($body['playgroup_id'] ?? 0);
    if ($pgId <= 0) fail('Missing playgroup_id.');
    require_membership($pdo, $u['id'], $pgId);

    $playedAt = trim((string) ($body['played_at'] ?? ''));
    if ($playedAt === '') $playedAt = date('Y-m-d H:i:s');
    $duration = isset($body['duration_minutes']) ? (int) $body['duration_minutes'] : null;
    $notes = trim((string) ($body['notes'] ?? ''));
    $players = $body['players'] ?? [];

    if (!is_array($players) || count($players) < 2) {
        fail('A game needs at least 2 players.');
    }
    if (count($players) > 8) {
        fail('Max 8 players per game.');
    }

    $pdo->beginTransaction();
    try {
        $pdo->prepare('INSERT INTO games (playgroup_id, played_at, duration_minutes, notes, logged_by, created_at)
            VALUES (?, ?, ?, ?, ?, NOW())')
            ->execute([$pgId, $playedAt, $duration, $notes ?: null, $u['id']]);
        $gameId = (int) $pdo->lastInsertId();

        $ins = $pdo->prepare('INSERT INTO game_players (game_id, user_id, player_name, deck_name, commander, placement)
            VALUES (?, ?, ?, ?, ?, ?)');
        foreach ($players as $p) {
            $ins->execute([
                $gameId,
                !empty($p['user_id']) ? (int) $p['user_id'] : null,
                mb_substr(trim((string) ($p['player_name'] ?? 'Unknown')), 0, 64),
                mb_substr(trim((string) ($p['deck_name'] ?? '')), 0, 120) ?: null,
                mb_substr(trim((string) ($p['commander'] ?? '')), 0, 191) ?: null,
                max(0, min(8, (int) ($p['placement'] ?? 0))),
            ]);
        }
        $pdo->commit();
    } catch (Throwable $e) {
        $pdo->rollBack();
        error_log('mtg-api log_game: ' . $e->getMessage());
        fail('Could not log game.', 500);
    }

    // Return the game
    $st = $pdo->prepare('SELECT * FROM game_players WHERE game_id = ? ORDER BY placement');
    $st->execute([$gameId]);
    $gamePlayers = [];
    foreach ($st as $p) {
        $gamePlayers[] = [
            'user_id'     => $p['user_id'] ? (int) $p['user_id'] : null,
            'player_name' => $p['player_name'],
            'deck_name'   => $p['deck_name'],
            'commander'   => $p['commander'],
            'placement'   => (int) $p['placement'],
        ];
    }
    json_out(['ok' => true, 'game' => [
        'id'               => $gameId,
        'playgroup_id'     => $pgId,
        'played_at'        => $playedAt,
        'duration_minutes' => $duration,
        'notes'            => $notes ?: null,
        'players'          => $gamePlayers,
    ]]);
}

// ---- DELETE GAME
if ($action === 'delete_game' && $method === 'POST') {
    $u = require_user();
    $body = read_json_body();
    $gameId = (int) ($body['id'] ?? 0);
    if ($gameId <= 0) fail('Missing game id.');
    $st = $pdo->prepare('SELECT g.*, m.role FROM games g
        JOIN playgroup_members m ON m.playgroup_id = g.playgroup_id AND m.user_id = ?
        WHERE g.id = ?');
    $st->execute([$u['id'], $gameId]);
    $game = $st->fetch();
    if (!$game) fail('Game not found or you are not in that group.', 404);
    if ((int) $game['logged_by'] !== $u['id'] && $game['role'] !== 'owner') {
        fail('Only the person who logged it or the group owner can delete a game.', 403);
    }
    $pdo->prepare('DELETE FROM game_players WHERE game_id = ?')->execute([$gameId]);
    $pdo->prepare('DELETE FROM games WHERE id = ?')->execute([$gameId]);
    json_out(['ok' => true]);
}

// ---- GAMES list (paginated)
if ($action === 'games') {
    $u = require_user();
    $pgId = (int) ($_GET['id'] ?? 0);
    if ($pgId <= 0) fail('Missing playgroup id.');
    require_membership($pdo, $u['id'], $pgId);

    $offset = max(0, (int) ($_GET['offset'] ?? 0));
    $limit  = max(1, min(50, (int) ($_GET['limit'] ?? 20)));

    $st = $pdo->prepare('SELECT COUNT(*) FROM games WHERE playgroup_id = ?');
    $st->execute([$pgId]);
    $total = (int) $st->fetchColumn();

    $st = $pdo->prepare('SELECT g.*, u.display_name AS logged_by_name
        FROM games g JOIN users u ON u.id = g.logged_by
        WHERE g.playgroup_id = ? ORDER BY g.played_at DESC LIMIT ? OFFSET ?');
    $st->execute([$pgId, $limit, $offset]);
    $games = [];
    foreach ($st as $row) {
        $gid = (int) $row['id'];
        $ps = $pdo->prepare('SELECT * FROM game_players WHERE game_id = ? ORDER BY placement');
        $ps->execute([$gid]);
        $players = [];
        foreach ($ps as $p) {
            $players[] = [
                'user_id'     => $p['user_id'] ? (int) $p['user_id'] : null,
                'player_name' => $p['player_name'],
                'deck_name'   => $p['deck_name'],
                'commander'   => $p['commander'],
                'placement'   => (int) $p['placement'],
            ];
        }
        $games[] = [
            'id'               => $gid,
            'played_at'        => $row['played_at'],
            'duration_minutes' => $row['duration_minutes'] ? (int) $row['duration_minutes'] : null,
            'notes'            => $row['notes'],
            'logged_by'        => (int) $row['logged_by'],
            'logged_by_name'   => $row['logged_by_name'],
            'players'          => $players,
        ];
    }
    json_out(['ok' => true, 'games' => $games, 'total' => $total]);
}

// ---- STATS for a playgroup
if ($action === 'stats') {
    $u = require_user();
    $pgId = (int) ($_GET['id'] ?? 0);
    if ($pgId <= 0) fail('Missing playgroup id.');
    require_membership($pdo, $u['id'], $pgId);

    // Total games
    $st = $pdo->prepare('SELECT COUNT(*) FROM games WHERE playgroup_id = ?');
    $st->execute([$pgId]);
    $totalGames = (int) $st->fetchColumn();

    // Average game duration
    $st = $pdo->prepare('SELECT AVG(duration_minutes) FROM games WHERE playgroup_id = ? AND duration_minutes IS NOT NULL');
    $st->execute([$pgId]);
    $avgDuration = $st->fetchColumn();
    $avgDuration = $avgDuration !== null ? round((float) $avgDuration) : null;

    // Win rates per player (placement = 1 means winner)
    $st = $pdo->prepare('SELECT gp.player_name, gp.user_id,
            COUNT(*) AS games_played,
            SUM(CASE WHEN gp.placement = 1 THEN 1 ELSE 0 END) AS wins
        FROM game_players gp
        JOIN games g ON g.id = gp.game_id
        WHERE g.playgroup_id = ?
        GROUP BY COALESCE(gp.user_id, gp.player_name)
        ORDER BY wins DESC, games_played DESC');
    $st->execute([$pgId]);
    $playerStats = [];
    foreach ($st as $row) {
        $played = (int) $row['games_played'];
        $wins = (int) $row['wins'];
        $playerStats[] = [
            'player_name'  => $row['player_name'],
            'user_id'      => $row['user_id'] ? (int) $row['user_id'] : null,
            'games_played' => $played,
            'wins'         => $wins,
            'win_rate'     => $played > 0 ? round($wins / $played * 100, 1) : 0,
        ];
    }

    // Most-played commanders
    $st = $pdo->prepare('SELECT gp.commander, COUNT(*) AS times_played
        FROM game_players gp
        JOIN games g ON g.id = gp.game_id
        WHERE g.playgroup_id = ? AND gp.commander IS NOT NULL AND gp.commander != ""
        GROUP BY gp.commander
        ORDER BY times_played DESC
        LIMIT 10');
    $st->execute([$pgId]);
    $topCommanders = [];
    foreach ($st as $row) {
        $topCommanders[] = [
            'commander'    => $row['commander'],
            'times_played' => (int) $row['times_played'],
        ];
    }

    // Recent activity: games per month (last 6 months)
    $st = $pdo->prepare('SELECT DATE_FORMAT(played_at, "%Y-%m") AS month, COUNT(*) AS count
        FROM games WHERE playgroup_id = ? AND played_at >= DATE_SUB(NOW(), INTERVAL 6 MONTH)
        GROUP BY month ORDER BY month');
    $st->execute([$pgId]);
    $monthlyGames = [];
    foreach ($st as $row) {
        $monthlyGames[] = ['month' => $row['month'], 'count' => (int) $row['count']];
    }

    json_out(['ok' => true, 'stats' => [
        'total_games'     => $totalGames,
        'avg_duration'    => $avgDuration,
        'player_stats'    => $playerStats,
        'top_commanders'  => $topCommanders,
        'monthly_games'   => $monthlyGames,
    ]]);
}

// ---- MEMBER DECKS (shared decks of a specific member)
if ($action === 'member_decks') {
    $u = require_user();
    $pgId = (int) ($_GET['id'] ?? 0);
    $targetUserId = (int) ($_GET['user_id'] ?? 0);
    if ($pgId <= 0 || $targetUserId <= 0) fail('Missing playgroup or user id.');
    require_membership($pdo, $u['id'], $pgId);
    require_membership($pdo, $targetUserId, $pgId);

    $st = $pdo->prepare('SELECT share_id, name, created_at, updated_at FROM shared_decks WHERE user_id = ? ORDER BY name');
    $st->execute([$targetUserId]);
    $decks = [];
    foreach ($st as $row) {
        $decks[] = [
            'share_id'   => $row['share_id'],
            'name'       => $row['name'],
            'created_at' => $row['created_at'],
            'updated_at' => $row['updated_at'],
        ];
    }
    json_out(['ok' => true, 'decks' => $decks]);
}

// ---- CREATE POLL
if ($action === 'poll_create' && $method === 'POST') {
    $u = require_user();
    $body = read_json_body();
    $pgId = (int) ($body['playgroup_id'] ?? 0);
    if ($pgId <= 0) fail('Missing playgroup_id.');
    require_membership($pdo, $u['id'], $pgId);

    $message = trim((string) ($body['message'] ?? ''));
    if ($message === '') $message = "Who's playing tonight?";
    $message = mb_substr($message, 0, 255);
    $hours = max(1, min(168, (int) ($body['hours'] ?? 24))); // 1h to 7 days

    // Expire any existing active polls for this group
    $pdo->prepare('UPDATE playgroup_polls SET expires_at = NOW() WHERE playgroup_id = ? AND expires_at > NOW()')
        ->execute([$pgId]);

    $pdo->prepare('INSERT INTO playgroup_polls (playgroup_id, message, created_by, created_at, expires_at)
        VALUES (?, ?, ?, NOW(), DATE_ADD(NOW(), INTERVAL ? HOUR))')
        ->execute([$pgId, $message, $u['id'], $hours]);
    $pollId = (int) $pdo->lastInsertId();

    json_out(['ok' => true, 'poll' => [
        'id'         => $pollId,
        'message'    => $message,
        'created_by' => $u['id'],
        'expires_at' => date('Y-m-d H:i:s', time() + $hours * 3600),
        'responses'  => [],
    ]]);
}

// ---- GET POLL
if ($action === 'poll') {
    $u = require_user();
    $pgId = (int) ($_GET['id'] ?? 0);
    if ($pgId <= 0) fail('Missing playgroup id.');
    require_membership($pdo, $u['id'], $pgId);

    $st = $pdo->prepare('SELECT * FROM playgroup_polls WHERE playgroup_id = ? AND expires_at > NOW() ORDER BY created_at DESC LIMIT 1');
    $st->execute([$pgId]);
    $poll = $st->fetch();
    if (!$poll) {
        json_out(['ok' => true, 'poll' => null, 'responses' => []]);
    }

    $rs = $pdo->prepare('SELECT pr.*, u.display_name FROM poll_responses pr JOIN users u ON u.id = pr.user_id WHERE pr.poll_id = ?');
    $rs->execute([$poll['id']]);
    $responses = [];
    foreach ($rs as $r) {
        $responses[] = [
            'user_id'      => (int) $r['user_id'],
            'display_name' => $r['display_name'],
            'status'       => $r['status'],
            'note'         => $r['note'],
            'responded_at' => $r['responded_at'],
        ];
    }
    json_out(['ok' => true, 'poll' => [
        'id'         => (int) $poll['id'],
        'message'    => $poll['message'],
        'created_by' => (int) $poll['created_by'],
        'created_at' => $poll['created_at'],
        'expires_at' => $poll['expires_at'],
    ], 'responses' => $responses]);
}

// ---- RESPOND TO POLL
if ($action === 'poll_respond' && $method === 'POST') {
    $u = require_user();
    $body = read_json_body();
    $pollId = (int) ($body['poll_id'] ?? 0);
    if ($pollId <= 0) fail('Missing poll_id.');

    // Verify poll exists, is active, and user is in the group
    $st = $pdo->prepare('SELECT p.* FROM playgroup_polls p WHERE p.id = ? AND p.expires_at > NOW()');
    $st->execute([$pollId]);
    $poll = $st->fetch();
    if (!$poll) fail('Poll not found or expired.', 404);
    require_membership($pdo, $u['id'], (int) $poll['playgroup_id']);

    $status = (string) ($body['status'] ?? 'in');
    if (!in_array($status, ['in', 'out', 'maybe'], true)) {
        fail('Status must be: in, out, or maybe.');
    }
    $note = mb_substr(trim((string) ($body['note'] ?? '')), 0, 255) ?: null;

    $pdo->prepare('INSERT INTO poll_responses (poll_id, user_id, status, note, responded_at)
        VALUES (?, ?, ?, ?, NOW())
        ON DUPLICATE KEY UPDATE status = VALUES(status), note = VALUES(note), responded_at = NOW()')
        ->execute([$pollId, $u['id'], $status, $note]);

    json_out(['ok' => true]);
}

fail('Unknown action.');
