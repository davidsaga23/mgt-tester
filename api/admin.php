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

/**
 * What Claude cost this month, from the real token counts of every call: total, per feature, per model, the 10 most
 * expensive players, the app-wide limit, and what one subscription leaves (net of IVA and Mercado Pago, and the most
 * one subscriber's Claude may cost to keep the minimum margin).
 */
function claude_cost_summary(PDO $pdo, float $fx): array
{
    $from = gmdate('Y-m-01 00:00:00');
    $q = function (string $col) use ($pdo, $from, $fx) {
        $st = $pdo->prepare("SELECT $col AS k, COUNT(*) AS calls, SUM(in_tok) AS in_tok, SUM(out_tok) AS out_tok, SUM(cost_usd) AS usd
            FROM claude_calls WHERE created_at >= ? GROUP BY $col ORDER BY usd DESC");
        $st->execute([$from]);
        return array_map(fn($r) => ['name' => $r['k'], 'calls' => (int) $r['calls'], 'in_tok' => (int) $r['in_tok'], 'out_tok' => (int) $r['out_tok'],
            'mxn' => round((float) $r['usd'] * $fx, 2)], $st->fetchAll());
    };
    $top = $pdo->prepare('SELECT u.id, u.username, u.display_name, cu.cost_usd, cu.uses FROM claude_usage cu JOIN users u ON u.id = cu.user_id
        WHERE cu.month = ? AND cu.cost_usd > 0 ORDER BY cu.cost_usd DESC LIMIT 10');
    $top->execute([gmdate('Y-m')]);
    $total = claude_month_spend_usd();
    return [
        'month' => gmdate('Y-m'),
        'total_mxn' => round($total * $fx, 2),
        'total_usd' => round($total, 4),
        'by_feature' => $q('feature'),
        'by_model' => $q('model'),
        'top_users' => array_map(fn($r) => ['id' => (int) $r['id'], 'name' => $r['display_name'] ?: $r['username'], 'uses' => (int) $r['uses'],
            'mxn' => round((float) $r['cost_usd'] * $fx, 2)], $top->fetchAll()),
        'limit_mxn' => claude_app_limit_mxn(),
        'paused' => claude_app_paused(),
        'net_per_sub_mxn' => round(claude_plan_net_mxn(), 2),
        'fair_cap_mxn' => round(claude_fair_cap_mxn(), 2),
        'fx_mxn' => $fx,
    ];
}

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
    $fx = (float) $cfg['claude_plan']['fx_mxn'];
    $users = $pdo->query("SELECT u.id, u.username, u.display_name, u.created_at, u.last_login, u.is_admin,
            u.plan_until, u.plan_source, u.plan_uses, u.mp_status, u.mp_email, u.plan_free, (u.plan_until IS NOT NULL AND u.plan_until > NOW()) AS plan_active,
            (SELECT cu.uses FROM claude_usage cu WHERE cu.user_id = u.id AND cu.month = " . $pdo->quote($month) . ") AS uses_month,
            (SELECT cu.cost_usd FROM claude_usage cu WHERE cu.user_id = u.id AND cu.month = " . $pdo->quote($month) . ") AS cost_month,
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
        'cost_month_mxn' => round((float) ($u['cost_month'] ?? 0) * $fx, 2),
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
        'plan' => ['price_mxn' => (int) $cfg['claude_plan']['price_mxn'], 'allow' => claude_allowances(),
            'mp_enabled' => $cfg['mercadopago']['access_token'] !== '', 'free_all' => claude_free_for_all()],
        'costs' => claude_cost_summary($pdo, $fx),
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
    }   // months < 0: only the allowance size changes
    // uses: this player's allowances in percent of the normal plan (100 = normal, 200 = double); empty = normal
    if (array_key_exists('uses', $in)) {
        $uses = $in['uses'] === null || $in['uses'] === '' ? null : max(0, (int) $in['uses']);
        $pdo->prepare('UPDATE users SET plan_uses = ? WHERE id = ?')->execute([$uses, $id]);
    }
    json_out(['ok' => true]);
}

if ($action === 'set_claude_limit') {
    // The most Claude may cost the whole app in a calendar month (MXN); 0 = no limit. When reached, Claude features
    // pause for everyone but admins until the 1st, and the classic AI plays.
    $mxn = max(0, round((float) ($in['mxn'] ?? 0), 2));
    set_app_setting('claude_month_limit_mxn', (string) $mxn);
    json_out(['ok' => true, 'limit_mxn' => claude_app_limit_mxn(), 'paused' => claude_app_paused()]);
}

if ($action === 'set_allowances') {
    // What one month of the plan includes, per feature (games count once each)
    $allow = is_array($in['allow'] ?? null) ? $in['allow'] : [];
    $cur = claude_allowances();
    foreach (CLAUDE_FEATURES as $k) {
        if (array_key_exists($k, $allow)) {
            $cur[$k] = max(0, min(10000, (int) $allow[$k]));
        }
    }
    set_app_setting('claude_allow', json_encode($cur));
    json_out(['ok' => true, 'allow' => claude_allowances()]);
}

fail('Unknown action; use create_invite, revoke_invite, set_admin, set_plan, set_free, set_free_all, set_claude_limit or set_allowances', 422);
