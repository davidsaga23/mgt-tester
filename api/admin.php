<?php
/**
 * Admin panel API. Only a user with users.is_admin = 1 gets past the gate, and the flag
 * is read from the database on every request rather than trusted from the session.
 *
 *   GET  api/admin.php                                   -> everything the panel shows
 *   POST api/admin.php {action: "create_invite", …}      -> {ok, url, token}
 *   POST api/admin.php {action: "revoke_invite", id}     -> {ok}
 *   POST api/admin.php {action: "set_admin", user_id, on}-> {ok}
 *
 * The token goes in the X-Auth-Token header, same as the rest of the account endpoints.
 */
require __DIR__ . '/bootstrap.php';

$cfg = config();
$pdo = db();
if (!$pdo) {
    fail('The admin panel needs the server database; it is not configured.', 503);
}
$me = require_admin();
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';

// ---------------------------------------------------------------- read

if ($method === 'GET') {
    $invites = $pdo->query('SELECT i.id, i.token, i.label, i.name_hint, i.created_at, i.expires_at,
            i.used_at, i.used_by, i.revoked_at, u.username AS used_username, u.display_name AS used_display
        FROM invites i LEFT JOIN users u ON u.id = i.used_by
        ORDER BY i.id DESC LIMIT 200')->fetchAll();

    $base = site_url();
    $now = time();
    $rows = [];
    foreach ($invites as $i) {
        $state = 'waiting';
        if ($i['revoked_at'] !== null) {
            $state = 'revoked';
        } elseif ($i['used_at'] !== null) {
            $state = 'used';
        } elseif (strtotime($i['expires_at']) < $now) {
            $state = 'expired';
        }
        $rows[] = [
            'id' => (int) $i['id'],
            'url' => $base . '/?invite=' . $i['token'],
            'label' => $i['label'],
            'name_hint' => $i['name_hint'],
            'created_at' => $i['created_at'],
            'expires_at' => $i['expires_at'],
            'used_at' => $i['used_at'],
            'used_username' => $i['used_username'],
            'used_display' => $i['used_display'],
            'revoked_at' => $i['revoked_at'],
            'state' => $state,
        ];
    }

    $month = gmdate('Y-m');
    $users = $pdo->query("SELECT u.id, u.username, u.display_name, u.created_at, u.last_login, u.is_admin,
            u.plan_until, u.plan_source, u.plan_uses, u.mp_status, u.mp_email, u.plan_free, (u.plan_until IS NOT NULL AND u.plan_until > NOW()) AS plan_active,
            (SELECT cu.uses FROM claude_usage cu WHERE cu.user_id = u.id AND cu.month = " . $pdo->quote($month) . ") AS uses_month,
            (SELECT COUNT(*) FROM shared_decks s WHERE s.user_id = u.id) AS shares,
            (SELECT i.label FROM invites i WHERE i.used_by = u.id ORDER BY i.id LIMIT 1) AS invite_label
        FROM users u ORDER BY u.id")->fetchAll();
    $people = array_map(fn($u) => [
        'id' => (int) $u['id'],
        'username' => $u['username'],
        'display_name' => $u['display_name'],
        'created_at' => $u['created_at'],
        'last_login' => $u['last_login'],
        'is_admin' => (bool) (int) $u['is_admin'],
        'shares' => (int) $u['shares'],
        'invite_label' => $u['invite_label'],
        'plan_active' => (bool) (int) $u['plan_active'],
        'plan_until' => $u['plan_until'],
        'plan_source' => $u['plan_source'],
        'plan_uses' => $u['plan_uses'] !== null ? (int) $u['plan_uses'] : null,
        'mp_status' => $u['mp_status'],
        'mp_email' => $u['mp_email'],
        'uses_month' => (int) ($u['uses_month'] ?? 0),
        'plan_free' => (bool) (int) $u['plan_free'],
    ], $users);

    $count = fn(string $sql) => (int) $pdo->query($sql)->fetchColumn();
    json_out([
        'ok' => true,
        'me' => public_user($me),
        'site_url' => $base,
        'invite_valid_days' => invite_valid_days(),
        'invites' => $rows,
        'users' => $people,
        'plan' => ['price_mxn' => (int) $cfg['claude_plan']['price_mxn'], 'monthly_uses' => (int) $cfg['claude_plan']['monthly_uses'],
            'mp_enabled' => $cfg['mercadopago']['access_token'] !== '', 'free_all' => claude_free_for_all()],
        'stats' => [
            'users' => count($people),
            'waiting' => count(array_filter($rows, fn($r) => $r['state'] === 'waiting')),
            'used' => count(array_filter($rows, fn($r) => $r['state'] === 'used')),
            'shared_decks' => $count('SELECT COUNT(*) FROM shared_decks'),
            'cards_cached' => $count('SELECT COUNT(*) FROM cards'),
            'lookups_24h' => $count('SELECT COUNT(*) FROM lookups WHERE created_at > NOW() - INTERVAL 1 DAY'),
            'photo_lookups_24h' => $count("SELECT COUNT(*) FROM lookups WHERE kind = 'photo' AND created_at > NOW() - INTERVAL 1 DAY"),
            'comparisons_24h' => $count("SELECT COUNT(*) FROM lookups WHERE kind = 'compare' AND created_at > NOW() - INTERVAL 1 DAY"),
        ],
    ]);
}

if ($method !== 'POST') {
    fail('Use GET or POST', 405);
}

// ---------------------------------------------------------------- write

$in = read_json_body();
$action = (string) ($in['action'] ?? '');

if ($action === 'create_invite') {
    $label = mb_substr(trim((string) ($in['label'] ?? '')), 0, 120);
    $hint = mb_substr(trim((string) ($in['name_hint'] ?? '')), 0, 64);
    $days = (int) ($in['days'] ?? invite_valid_days());
    $days = max(1, min(365, $days));
    $token = bin2hex(random_bytes(16));
    $pdo->prepare('INSERT INTO invites (token, label, name_hint, created_by, created_at, expires_at)
            VALUES (?, ?, ?, ?, NOW(), DATE_ADD(NOW(), INTERVAL ? DAY))')
        ->execute([$token, $label !== '' ? $label : null, $hint !== '' ? $hint : null, $me['id'], $days]);
    json_out([
        'ok' => true,
        'token' => $token,
        'url' => site_url() . '/?invite=' . $token,
        'expires_in_days' => $days,
    ], 201);
}

if ($action === 'revoke_invite') {
    $id = (int) ($in['id'] ?? 0);
    if ($id <= 0) {
        fail('Which invite?');
    }
    // Only an unused link can be cancelled; cancelling twice is silently fine.
    $pdo->prepare('UPDATE invites SET revoked_at = NOW() WHERE id = ? AND used_at IS NULL')->execute([$id]);
    json_out(['ok' => true]);
}

if ($action === 'set_admin') {
    $id = (int) ($in['user_id'] ?? 0);
    $on = !empty($in['on']);
    if ($id <= 0) {
        fail('Which profile?');
    }
    if (!$on && $id === (int) $me['id']) {
        fail('You cannot remove your own admin access.', 409);
    }
    if (!$on) {
        $others = (int) $pdo->query('SELECT COUNT(*) FROM users WHERE is_admin = 1')->fetchColumn();
        if ($others <= 1) {
            fail('Someone has to stay an admin.', 409);
        }
    }
    $pdo->prepare('UPDATE users SET is_admin = ? WHERE id = ?')->execute([$on ? 1 : 0, $id]);
    json_out(['ok' => true]);
}

if ($action === 'set_free') {
    // Claude plan free for one person, no end date and no monthly limit, until switched off
    $id = (int) ($in['user_id'] ?? 0);
    if ($id <= 0) {
        fail('Which profile?');
    }
    $pdo->prepare('UPDATE users SET plan_free = ? WHERE id = ?')->execute([!empty($in['on']) ? 1 : 0, $id]);
    json_out(['ok' => true]);
}

if ($action === 'set_free_all') {
    // Claude features free for every signed-in player, no monthly limit, until switched off
    set_app_setting('claude_free_all', !empty($in['on']) ? '1' : '0');
    json_out(['ok' => true, 'free_all' => claude_free_for_all()]);
}

if ($action === 'set_plan') {
    // Switch the paid Claude plan on by hand (for example after a cash or transfer payment), extend it, or end it.
    $id = (int) ($in['user_id'] ?? 0);
    $months = (int) ($in['months'] ?? 0);
    if ($id <= 0) {
        fail('Which profile?');
    }
    if ($months > 0) {
        $months = min($months, 24);
        $pdo->prepare("UPDATE users SET plan_until = DATE_ADD(GREATEST(COALESCE(plan_until, NOW()), NOW()), INTERVAL ? MONTH),
            plan_source = COALESCE(plan_source, 'manual') WHERE id = ?")->execute([$months, $id]);
    } elseif ($months === 0) {
        $pdo->prepare('UPDATE users SET plan_until = NULL, plan_source = NULL WHERE id = ?')->execute([$id]);
    }   // months < 0: only the monthly limit changes
    if (array_key_exists('uses', $in)) {
        $uses = $in['uses'] === null || $in['uses'] === '' ? null : max(0, (int) $in['uses']);
        $pdo->prepare('UPDATE users SET plan_uses = ? WHERE id = ?')->execute([$uses, $id]);
    }
    json_out(['ok' => true]);
}

fail('Unknown action; use create_invite, revoke_invite, set_admin, set_plan, set_free or set_free_all', 422);
