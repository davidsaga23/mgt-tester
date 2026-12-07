<?php
/**
 * GET api/health.php
 * Reports what the server can do so the frontend can pick server cache vs. direct Scryfall,
 * and so you can check your setup in a browser.
 */
require __DIR__ . '/bootstrap.php';

$cfg = config();
$pdo = db();
$stats = null;
if ($pdo) {
    try {
        $stats = [
            'cards_cached' => (int) $pdo->query('SELECT COUNT(*) FROM cards')->fetchColumn(),
            'searches_cached' => (int) $pdo->query('SELECT COUNT(*) FROM search_cache')->fetchColumn(),
            'lookups_24h' => (int) $pdo->query('SELECT COUNT(*) FROM lookups WHERE created_at > NOW() - INTERVAL 1 DAY')->fetchColumn(),
            'photo_lookups_24h' => (int) $pdo->query("SELECT COUNT(*) FROM lookups WHERE kind = 'photo' AND created_at > NOW() - INTERVAL 1 DAY")->fetchColumn(),
            'comparisons_24h' => (int) $pdo->query("SELECT COUNT(*) FROM lookups WHERE kind = 'compare' AND created_at > NOW() - INTERVAL 1 DAY")->fetchColumn(),
            'users' => (int) $pdo->query('SELECT COUNT(*) FROM users')->fetchColumn(),
            'last_user_created_at' => $pdo->query('SELECT MAX(created_at) FROM users')->fetchColumn(),
            'user_states' => (int) $pdo->query('SELECT COUNT(*) FROM user_state')->fetchColumn(),
            'last_state_saved_at' => $pdo->query('SELECT MAX(updated_at) FROM user_state')->fetchColumn(),
            'shared_decks' => (int) $pdo->query('SELECT COUNT(*) FROM shared_decks')->fetchColumn(),
        ];
    } catch (PDOException $e) {
        $stats = ['error' => $e->getMessage()];
    }
}

json_out([
    'ok' => true,
    'config' => config_present(),
    'db' => $pdo !== null,
    'db_error' => $pdo ? null : db_error(),
    'identify' => !empty($cfg['anthropic']['api_key']) && function_exists('curl_init'),
    'compare' => !empty($cfg['anthropic']['api_key']) && function_exists('curl_init'),
    'accounts' => $pdo !== null,
    'passcode' => $cfg['app_passcode'] !== '',
    'invites_required' => $pdo ? invites_required() : false,
    'model' => $cfg['anthropic']['model'],
    'php' => PHP_VERSION,
    'curl' => function_exists('curl_init'),
    'gd' => function_exists('imagecreatefromstring'),
    'stats' => $stats,
]);
