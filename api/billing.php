<?php
/**
 * Paid Claude plan.
 *
 *   GET  api/billing.php                       → your plan: paid?, until, uses this month, cap, price, Mercado Pago on?
 *   POST api/billing.php {action:"subscribe", email}  → creates a Mercado Pago monthly subscription, returns its checkout link
 *   POST api/billing.php {action:"refresh"}    → re-reads your subscription from Mercado Pago (after you come back from paying)
 *   POST api/billing.php {action:"cancel"}     → cancels the subscription; you keep access until the end of what you paid for
 *
 * Admins (admin panel) can also switch a profile on by hand: see admin.php action set_plan.
 */
require __DIR__ . '/bootstrap.php';

$user = require_user();
$pdo = db();
$cfg = config();
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';

if ($method === 'GET') {
    json_out(['ok' => true, 'plan' => claude_plan_status($user)]);
}
if ($method !== 'POST') {
    fail('Use GET or POST', 405);
}

$in = read_json_body();
$action = (string) ($in['action'] ?? '');
$row = $pdo->prepare('SELECT mp_preapproval, mp_status FROM users WHERE id = ?');
$row->execute([(int) $user['id']]);
$me = $row->fetch() ?: ['mp_preapproval' => null, 'mp_status' => null];

if ($action === 'subscribe') {
    if ($cfg['mercadopago']['access_token'] === '') {
        fail('Online payment is not set up yet. Ask the site owner to switch your plan on.', 503);
    }
    $email = trim((string) ($in['email'] ?? ''));
    if (!filter_var($email, FILTER_VALIDATE_EMAIL)) {
        fail('Enter the email of your Mercado Pago account.');
    }
    // Reuse a subscription that is still waiting for payment
    if ($me['mp_preapproval'] && $me['mp_status'] === 'pending') {
        [$st, $p] = mp_api('GET', '/preapproval/' . rawurlencode($me['mp_preapproval']));
        if ($st === 200 && ($p['status'] ?? '') === 'pending' && !empty($p['init_point']) && strcasecmp((string) ($p['payer_email'] ?? ''), $email) === 0) {
            json_out(['ok' => true, 'checkout' => $p['init_point']]);
        }
    }
    $site = rtrim((string) ($cfg['site_url'] ?? 'https://mtg.davidsaga.com'), '/');
    [$st, $p, $err] = mp_api('POST', '/preapproval', [
        'reason' => 'MTG Commander KB: Claude plan',
        'external_reference' => 'mtgkb-u' . (int) $user['id'],
        'payer_email' => $email,
        'back_url' => $site . '/?billing=return',
        'status' => 'pending',
        'auto_recurring' => [
            'frequency' => 1,
            'frequency_type' => 'months',
            'transaction_amount' => (float) $cfg['claude_plan']['price_mxn'],
            'currency_id' => 'MXN',
        ],
    ]);
    if ($err !== null || $st < 200 || $st >= 300 || empty($p['init_point'])) {
        error_log('mtg-api billing: preapproval ' . $st . ' ' . json_encode($p));
        fail('Mercado Pago could not start the subscription' . (is_array($p) && !empty($p['message']) ? ': ' . $p['message'] : '.'), 502);
    }
    $pdo->prepare('UPDATE users SET mp_preapproval = ?, mp_status = ?, mp_email = ? WHERE id = ?')
        ->execute([(string) $p['id'], 'pending', mb_substr($email, 0, 190), (int) $user['id']]);
    json_out(['ok' => true, 'checkout' => $p['init_point']]);
}

if ($action === 'refresh') {
    if ($me['mp_preapproval']) {
        mp_sync_preapproval((string) $me['mp_preapproval']);
    }
    json_out(['ok' => true, 'plan' => claude_plan_status($user)]);
}

if ($action === 'cancel') {
    if (!$me['mp_preapproval']) {
        fail('There is no Mercado Pago subscription to cancel.');
    }
    [$st, $p] = mp_api('PUT', '/preapproval/' . rawurlencode((string) $me['mp_preapproval']), ['status' => 'cancelled']);
    if ($st < 200 || $st >= 300) {
        fail('Mercado Pago did not accept the cancellation. Try again, or cancel it in your Mercado Pago app.', 502);
    }
    mp_sync_preapproval((string) $me['mp_preapproval']);
    json_out(['ok' => true, 'plan' => claude_plan_status($user)]);
}

fail('Unknown action; use subscribe, refresh or cancel', 422);
