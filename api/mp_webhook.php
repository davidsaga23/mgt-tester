<?php
/**
 * Mercado Pago notifications (webhooks) for the paid Claude plan.
 * Set this URL in Mercado Pago → Tus integraciones → your app → Webhooks, with the events
 * "Planes y suscripciones" and "Pagos":   https://mtg.davidsaga.com/api/mp_webhook.php
 *
 * Trust model: the notification only says *which* subscription changed. Its state is always read back from
 * Mercado Pago's own API with our access token, so a forged notification cannot grant anyone access.
 * When a webhook secret is configured, the x-signature header is checked too (HMAC-SHA256 of
 * "id:<data.id>;request-id:<x-request-id>;ts:<ts>;").
 * Always answers 200 for anything it has handled or deliberately ignored, so Mercado Pago stops retrying.
 */
require __DIR__ . '/bootstrap.php';

$raw = file_get_contents('php://input') ?: '';
$body = json_decode($raw, true) ?: [];
$type = (string) ($_GET['type'] ?? $_GET['topic'] ?? $body['type'] ?? $body['topic'] ?? '');
$dataId = (string) ($_GET['data_id'] ?? $_GET['id'] ?? ($body['data']['id'] ?? ''));

$secret = (string) (config()['mercadopago']['webhook_secret'] ?? '');
if ($secret !== '') {
    $sig = (string) ($_SERVER['HTTP_X_SIGNATURE'] ?? '');
    $reqId = (string) ($_SERVER['HTTP_X_REQUEST_ID'] ?? '');
    $ts = $v1 = '';
    foreach (explode(',', $sig) as $part) {
        [$k, $v] = array_map('trim', explode('=', $part, 2) + [1 => '']);
        if ($k === 'ts') {
            $ts = $v;
        } elseif ($k === 'v1') {
            $v1 = $v;
        }
    }
    $manifest = ($dataId !== '' ? 'id:' . strtolower($dataId) . ';' : '') . ($reqId !== '' ? 'request-id:' . $reqId . ';' : '') . 'ts:' . $ts . ';';
    if ($ts === '' || $v1 === '' || !hash_equals(hash_hmac('sha256', $manifest, $secret), $v1)) {
        error_log('mtg-api mp_webhook: bad signature for ' . $type . ' ' . $dataId);
        json_out(['ok' => false, 'error' => 'bad signature'], 401);
    }
}

if ($dataId === '' || !preg_match('/^[A-Za-z0-9_-]{1,80}$/', $dataId)) {
    json_out(['ok' => true, 'ignored' => 'no id']);
}

$result = null;
if ($type === 'subscription_preapproval' || $type === 'preapproval') {
    $result = mp_sync_preapproval($dataId);
} elseif ($type === 'subscription_authorized_payment') {
    // A monthly charge: find its subscription and re-read it (moves "paid until" forward when the charge went through)
    [$st, $ap] = mp_api('GET', '/authorized_payments/' . rawurlencode($dataId));
    if ($st === 200 && !empty($ap['preapproval_id'])) {
        $result = mp_sync_preapproval((string) $ap['preapproval_id']);
    }
} elseif ($type === 'payment') {
    [$st, $pay] = mp_api('GET', '/v1/payments/' . rawurlencode($dataId));
    $pre = is_array($pay) ? ($pay['metadata']['preapproval_id'] ?? ($pay['point_of_interaction']['transaction_data']['subscription_id'] ?? null)) : null;
    if ($st === 200 && $pre) {
        $result = mp_sync_preapproval((string) $pre);
    }
}

json_out(['ok' => true, 'type' => $type, 'synced' => $result !== null]);
