<?php
/**
 * Shared plumbing for the MTG Commander KB API: config, MySQL cache, Scryfall client.
 * Written for PHP 7.4+ (typical cPanel hosting). No Composer dependencies.
 */
declare(strict_types=1);

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');
error_reporting(E_ALL);
ini_set('display_errors', '0');

const SCRYFALL_API = 'https://api.scryfall.com';
const USER_AGENT   = 'MTGCommanderKB/1.0 (+https://mtg.davidsaga.com)';

// ---------------------------------------------------------------- responses

function json_out($data, int $status = 200): void
{
    http_response_code($status);
    echo json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

function fail(string $message, int $status = 400, array $extra = []): void
{
    json_out(array_merge(['ok' => false, 'error' => $message], $extra), $status);
}

set_exception_handler(function (Throwable $e): void {
    error_log('mtg-api: ' . $e->getMessage() . ' @ ' . $e->getFile() . ':' . $e->getLine());
    fail('Server error: ' . $e->getMessage(), 500);
});

function read_json_body(): array
{
    $raw = file_get_contents('php://input');
    if ($raw === false || $raw === '') {
        return [];
    }
    $data = json_decode($raw, true);
    return is_array($data) ? $data : [];
}

// ---------------------------------------------------------------- config

function config(): array
{
    static $cfg = null;
    if ($cfg === null) {
        $file = __DIR__ . '/config.php';
        $loaded = is_file($file) ? require $file : [];
        $cfg = is_array($loaded) ? $loaded : [];
        $cfg += [
            'db' => [],
            'anthropic' => [],
            'app_passcode' => '',
            'identify_limit_per_hour' => 60,
            'card_ttl_hours' => 24,
            'search_ttl_hours' => 24,
        ];
        $cfg['anthropic'] += ['api_key' => '', 'model' => 'claude-sonnet-5'];
        $cfg['mercadopago'] = (array) ($cfg['mercadopago'] ?? []) + ['access_token' => '', 'webhook_secret' => ''];
        // monthly_uses and smart_plus_weight are from the older single-counter plan and are no longer used.
        $cfg['claude_plan'] = (array) ($cfg['claude_plan'] ?? []) + ['price_mxn' => 49, 'monthly_uses' => 100, 'smart_plus_weight' => 20,
            'fx_mxn' => 19.9, 'min_margin' => 0.10, 'iva' => 0.16, 'mp_pct' => 0.0349, 'mp_fixed_mxn' => 4];
        // What one month of the plan includes (games count once each). The admin page can change these.
        $cfg['claude_plan']['allow'] = (array) ($cfg['claude_plan']['allow'] ?? []) + CLAUDE_ALLOW_DEFAULT;
    }
    return $cfg;
}

const CLAUDE_FEATURES = ['smart', 'smart_plus', 'advice', 'compare', 'explain', 'photo'];
const CLAUDE_ALLOW_DEFAULT = ['smart' => 60, 'smart_plus' => 40, 'advice' => 20, 'compare' => 5, 'explain' => 10, 'photo' => 60];

function config_present(): bool
{
    return is_file(__DIR__ . '/config.php');
}

// ---------------------------------------------------------------- database

/**
 * Returns a PDO connection, or null when no database is configured / reachable.
 * Every endpoint must keep working without a database (plain Scryfall proxy mode).
 */
function db(): ?PDO
{
    static $pdo = false; // false = not tried yet
    if ($pdo !== false) {
        return $pdo;
    }
    $c = config()['db'];
    if (empty($c['name']) || empty($c['user']) || !class_exists('PDO')) {
        return $pdo = null;
    }
    try {
        $host = $c['host'] ?? 'localhost';
        $dsn = "mysql:host={$host};dbname={$c['name']};charset=utf8mb4";
        $pdo = new PDO($dsn, $c['user'], (string) ($c['pass'] ?? ''), [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            PDO::ATTR_TIMEOUT => 5,
        ]);
        ensure_schema($pdo);
    } catch (PDOException $e) {
        error_log('mtg-api db: ' . $e->getMessage());
        $pdo = null;
    }
    return $pdo;
}

function db_error(): ?string
{
    $c = config()['db'];
    if (empty($c['name']) || empty($c['user'])) {
        return 'no database configured';
    }
    try {
        $host = $c['host'] ?? 'localhost';
        new PDO("mysql:host={$host};dbname={$c['name']};charset=utf8mb4", $c['user'], (string) ($c['pass'] ?? ''), [PDO::ATTR_TIMEOUT => 5]);
        return null;
    } catch (PDOException $e) {
        return $e->getMessage();
    }
}

function ensure_schema(PDO $pdo): void
{
    $suffix = ' ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci';
    $pdo->exec('CREATE TABLE IF NOT EXISTS cards (
        name_key    VARCHAR(191) NOT NULL PRIMARY KEY,
        name        VARCHAR(191) NOT NULL,
        scryfall_id CHAR(36)     DEFAULT NULL,
        data        LONGTEXT     NOT NULL,
        fetched_at  DATETIME     NOT NULL,
        hits        INT UNSIGNED NOT NULL DEFAULT 0
    )' . $suffix);
    $pdo->exec('CREATE TABLE IF NOT EXISTS search_cache (
        query_key  CHAR(40)     NOT NULL PRIMARY KEY,
        query      VARCHAR(500) NOT NULL,
        results    LONGTEXT     NOT NULL,
        fetched_at DATETIME     NOT NULL,
        hits       INT UNSIGNED NOT NULL DEFAULT 0
    )' . $suffix);
    $pdo->exec('CREATE TABLE IF NOT EXISTS rate_limits (
        bucket       VARCHAR(64)  NOT NULL PRIMARY KEY,
        window_start DATETIME     NOT NULL,
        count        INT UNSIGNED NOT NULL DEFAULT 0
    )' . $suffix);
    $pdo->exec('CREATE TABLE IF NOT EXISTS lookups (
        id         INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        kind       VARCHAR(16)  NOT NULL,
        query      VARCHAR(255) NOT NULL,
        cached     TINYINT(1)   NOT NULL DEFAULT 0,
        created_at DATETIME     NOT NULL,
        INDEX kind_created (kind, created_at)
    )' . $suffix);
    // ---- user profiles, synced state and shared decks
    $pdo->exec('CREATE TABLE IF NOT EXISTS users (
        id           INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        username     VARCHAR(32)  NOT NULL UNIQUE,
        display_name VARCHAR(64)  NOT NULL,
        pass_hash    VARCHAR(255) NOT NULL,
        created_at   DATETIME     NOT NULL,
        last_login   DATETIME     DEFAULT NULL
    )' . $suffix);
    $pdo->exec('CREATE TABLE IF NOT EXISTS sessions (
        token      CHAR(64)     NOT NULL PRIMARY KEY,
        user_id    INT UNSIGNED NOT NULL,
        created_at DATETIME     NOT NULL,
        expires_at DATETIME     NOT NULL,
        INDEX user_id (user_id)
    )' . $suffix);
    $pdo->exec('CREATE TABLE IF NOT EXISTS user_state (
        user_id    INT UNSIGNED NOT NULL PRIMARY KEY,
        state      LONGTEXT     NOT NULL,
        version    INT UNSIGNED NOT NULL DEFAULT 1,
        updated_at DATETIME     NOT NULL
    )' . $suffix);
    $pdo->exec('CREATE TABLE IF NOT EXISTS shared_decks (
        share_id   CHAR(8)      NOT NULL PRIMARY KEY,
        user_id    INT UNSIGNED NOT NULL,
        deck_id    VARCHAR(40)  NOT NULL,
        name       VARCHAR(120) NOT NULL,
        deck       LONGTEXT     NOT NULL,
        created_at DATETIME     NOT NULL,
        updated_at DATETIME     NOT NULL,
        views      INT UNSIGNED NOT NULL DEFAULT 0,
        UNIQUE KEY user_deck (user_id, deck_id)
    )' . $suffix);

    // One link, one profile. The token is stored as-is so the admin panel can show it
    // again later; an unused invite grants nothing but the right to make an account.
    $pdo->exec('CREATE TABLE IF NOT EXISTS invites (
        id         INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        token      CHAR(32)     NOT NULL,
        label      VARCHAR(120) DEFAULT NULL,
        name_hint  VARCHAR(64)  DEFAULT NULL,
        created_by INT UNSIGNED DEFAULT NULL,
        created_at DATETIME     NOT NULL,
        expires_at DATETIME     NOT NULL,
        used_at    DATETIME     DEFAULT NULL,
        used_by    INT UNSIGNED DEFAULT NULL,
        revoked_at DATETIME     DEFAULT NULL,
        UNIQUE KEY uq_invite_token (token)
    )' . $suffix);

    // Who may open the admin panel. Added after the fact, so it is a guarded ALTER, and
    // the profile that was here first becomes the admin the one time it is added.
    if (ensure_column($pdo, 'users', 'is_admin', 'TINYINT(1) NOT NULL DEFAULT 0')) {
        $pdo->exec('UPDATE users SET is_admin = 1 WHERE id = (SELECT id FROM (SELECT MIN(id) AS id FROM users) AS t)');
    }

    // ---- paid Claude plan: who has it, until when, and how much of this month's allowance is used
    ensure_column($pdo, 'users', 'plan_until', 'DATETIME DEFAULT NULL');
    ensure_column($pdo, 'users', 'plan_source', 'VARCHAR(16) DEFAULT NULL');
    ensure_column($pdo, 'users', 'plan_uses', 'INT DEFAULT NULL');
    ensure_column($pdo, 'users', 'mp_preapproval', 'VARCHAR(64) DEFAULT NULL');
    ensure_column($pdo, 'users', 'mp_status', 'VARCHAR(20) DEFAULT NULL');
    ensure_column($pdo, 'users', 'mp_email', 'VARCHAR(190) DEFAULT NULL');
    ensure_column($pdo, 'users', 'plan_free', 'TINYINT(1) NOT NULL DEFAULT 0');
    $pdo->exec('CREATE TABLE IF NOT EXISTS app_settings (
        k VARCHAR(64)  NOT NULL PRIMARY KEY,
        v VARCHAR(255) NOT NULL
    )' . $suffix);
    $pdo->exec('CREATE TABLE IF NOT EXISTS claude_usage (
        user_id INT UNSIGNED NOT NULL,
        month   CHAR(7)      NOT NULL,
        uses    INT UNSIGNED NOT NULL DEFAULT 0,
        PRIMARY KEY (user_id, month)
    )' . $suffix);
    ensure_column($pdo, 'claude_usage', 'cost_usd', 'DECIMAL(12,6) NOT NULL DEFAULT 0');
    // Uses per feature per month (a game counts once), and every Claude call with its real tokens and cost
    $pdo->exec('CREATE TABLE IF NOT EXISTS claude_feature_usage (
        user_id INT UNSIGNED NOT NULL,
        month   CHAR(7)      NOT NULL,
        feature VARCHAR(16)  NOT NULL,
        uses    INT UNSIGNED NOT NULL DEFAULT 0,
        PRIMARY KEY (user_id, month, feature)
    )' . $suffix);
    $pdo->exec('CREATE TABLE IF NOT EXISTS claude_calls (
        id          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        user_id     INT UNSIGNED DEFAULT NULL,
        feature     VARCHAR(16)  NOT NULL,
        model       VARCHAR(64)  NOT NULL,
        in_tok      INT UNSIGNED NOT NULL DEFAULT 0,
        out_tok     INT UNSIGNED NOT NULL DEFAULT 0,
        cache_read  INT UNSIGNED NOT NULL DEFAULT 0,
        cache_write INT UNSIGNED NOT NULL DEFAULT 0,
        cost_usd    DECIMAL(12,6) NOT NULL DEFAULT 0,
        created_at  DATETIME     NOT NULL,
        KEY by_time (created_at),
        KEY by_user (user_id, created_at)
    )' . $suffix);
    $pdo->exec('CREATE TABLE IF NOT EXISTS claude_game_charges (
        user_id  INT UNSIGNED NOT NULL,
        game_key VARCHAR(80)  NOT NULL,
        created_at DATETIME   NOT NULL,
        PRIMARY KEY (user_id, game_key)
    )' . $suffix);

    // ---- playgroup / pod management (Phase 3.1)
    $pdo->exec('CREATE TABLE IF NOT EXISTS playgroups (
        id         INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        name       VARCHAR(120) NOT NULL,
        code       CHAR(8)      NOT NULL,
        created_by INT UNSIGNED NOT NULL,
        created_at DATETIME     NOT NULL,
        UNIQUE KEY uq_pg_code (code),
        INDEX pg_creator (created_by)
    )' . $suffix);
    $pdo->exec('CREATE TABLE IF NOT EXISTS playgroup_members (
        id           INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        playgroup_id INT UNSIGNED NOT NULL,
        user_id      INT UNSIGNED NOT NULL,
        role         VARCHAR(16)  NOT NULL DEFAULT "member",
        joined_at    DATETIME     NOT NULL,
        UNIQUE KEY uq_pg_member (playgroup_id, user_id),
        INDEX pgm_user (user_id)
    )' . $suffix);
    $pdo->exec('CREATE TABLE IF NOT EXISTS games (
        id              INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        playgroup_id    INT UNSIGNED NOT NULL,
        played_at       DATETIME     NOT NULL,
        duration_minutes SMALLINT UNSIGNED DEFAULT NULL,
        notes           TEXT         DEFAULT NULL,
        logged_by       INT UNSIGNED NOT NULL,
        created_at      DATETIME     NOT NULL,
        INDEX game_pg (playgroup_id),
        INDEX game_date (played_at)
    )' . $suffix);
    $pdo->exec('CREATE TABLE IF NOT EXISTS game_players (
        id          INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        game_id     INT UNSIGNED NOT NULL,
        user_id     INT UNSIGNED DEFAULT NULL,
        player_name VARCHAR(64)  NOT NULL,
        deck_name   VARCHAR(120) DEFAULT NULL,
        commander   VARCHAR(191) DEFAULT NULL,
        placement   TINYINT UNSIGNED NOT NULL DEFAULT 0,
        INDEX gp_game (game_id),
        INDEX gp_user (user_id)
    )' . $suffix);
    $pdo->exec('CREATE TABLE IF NOT EXISTS playgroup_polls (
        id           INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        playgroup_id INT UNSIGNED NOT NULL,
        message      VARCHAR(255) NOT NULL DEFAULT "Who is playing tonight?",
        created_by   INT UNSIGNED NOT NULL,
        created_at   DATETIME     NOT NULL,
        expires_at   DATETIME     NOT NULL,
        INDEX poll_pg (playgroup_id)
    )' . $suffix);
    $pdo->exec('CREATE TABLE IF NOT EXISTS poll_responses (
        id         INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        poll_id    INT UNSIGNED NOT NULL,
        user_id    INT UNSIGNED NOT NULL,
        status     VARCHAR(16)  NOT NULL DEFAULT "in",
        note       VARCHAR(255) DEFAULT NULL,
        responded_at DATETIME   NOT NULL,
        UNIQUE KEY uq_poll_user (poll_id, user_id),
        INDEX pr_poll (poll_id)
    )' . $suffix);

    // ---- trade matching within playgroups (Phase 5.3)
    $pdo->exec('CREATE TABLE IF NOT EXISTS trades (
        id           INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        playgroup_id INT UNSIGNED NOT NULL,
        proposer_id  INT UNSIGNED NOT NULL,
        receiver_id  INT UNSIGNED NOT NULL,
        status       VARCHAR(16)  NOT NULL DEFAULT "proposed",
        notes        VARCHAR(500) DEFAULT NULL,
        created_at   DATETIME     NOT NULL,
        updated_at   DATETIME     NOT NULL,
        INDEX tr_pg (playgroup_id),
        INDEX tr_proposer (proposer_id),
        INDEX tr_receiver (receiver_id),
        INDEX tr_status (status)
    )' . $suffix);
    $pdo->exec('CREATE TABLE IF NOT EXISTS trade_items (
        id       INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        trade_id INT UNSIGNED NOT NULL,
        giver_id INT UNSIGNED NOT NULL,
        card_name VARCHAR(191) NOT NULL,
        qty      TINYINT UNSIGNED NOT NULL DEFAULT 1,
        price_usd DECIMAL(10,2) DEFAULT NULL,
        INDEX ti_trade (trade_id)
    )' . $suffix);

    // ---- power level & bracket ratings (Phase 3.3)
    $pdo->exec('CREATE TABLE IF NOT EXISTS power_ratings (
        id          INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        user_id     INT UNSIGNED NOT NULL,
        deck_id     VARCHAR(64)  NOT NULL,
        bracket     TINYINT UNSIGNED NOT NULL DEFAULT 2,
        power_level TINYINT UNSIGNED NOT NULL DEFAULT 5,
        game_changers_count TINYINT UNSIGNED NOT NULL DEFAULT 0,
        game_changers_list  TEXT DEFAULT NULL,
        context     VARCHAR(16)  NOT NULL DEFAULT "general",
        game_id     INT UNSIGNED DEFAULT NULL,
        notes       VARCHAR(500) DEFAULT NULL,
        created_at  DATETIME     NOT NULL,
        INDEX pr_deck (user_id, deck_id),
        INDEX pr_game (game_id),
        INDEX pr_created (created_at)
    )' . $suffix);

    // ---- deck evolution timeline (Phase 3.2)
    $pdo->exec('CREATE TABLE IF NOT EXISTS deck_versions (
        id          INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        user_id     INT UNSIGNED NOT NULL,
        deck_id     VARCHAR(64)  NOT NULL,
        version_num INT UNSIGNED NOT NULL DEFAULT 1,
        deck_name   VARCHAR(120) NOT NULL DEFAULT "Deck",
        card_count  SMALLINT UNSIGNED NOT NULL DEFAULT 0,
        cards_added TEXT         DEFAULT NULL,
        cards_removed TEXT       DEFAULT NULL,
        snapshot    LONGTEXT     NOT NULL,
        notes       VARCHAR(500) DEFAULT NULL,
        created_at  DATETIME     NOT NULL,
        UNIQUE KEY uq_deck_ver (user_id, deck_id, version_num),
        INDEX dv_deck (user_id, deck_id),
        INDEX dv_created (created_at)
    )' . $suffix);
}

/** Add a column to an existing table when it isn't there yet. True when it was added now. */
function ensure_column(PDO $pdo, string $table, string $column, string $definition): bool
{
    $st = $pdo->prepare('SELECT COUNT(*) FROM information_schema.columns
        WHERE table_schema = DATABASE() AND table_name = ? AND column_name = ?');
    $st->execute([$table, $column]);
    if ((int) $st->fetchColumn()) {
        return false;
    }
    $pdo->exec("ALTER TABLE `$table` ADD COLUMN `$column` $definition");
    return true;
}

// ---------------------------------------------------------------- accounts

const SESSION_DAYS = 180;

function auth_token(): ?string
{
    $t = $_SERVER['HTTP_X_AUTH_TOKEN'] ?? '';
    if ($t === '' && preg_match('/^Bearer\s+(\S+)$/i', $_SERVER['HTTP_AUTHORIZATION'] ?? '', $m)) {
        $t = $m[1];
    }
    return preg_match('/^[a-f0-9]{64}$/', $t) ? $t : null;
}

/** The signed-in user for this request, or null. */
function current_user(): ?array
{
    static $user = false;
    if ($user !== false) {
        return $user;
    }
    $user = null;
    $token = auth_token();
    $pdo = db();
    if (!$token || !$pdo) {
        return null;
    }
    $st = $pdo->prepare('SELECT u.id, u.username, u.display_name, u.created_at, u.is_admin, s.expires_at
        FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token = ? AND s.expires_at > NOW()');
    $st->execute([$token]);
    $row = $st->fetch();
    if (!$row) {
        return null;
    }
    // Sliding expiry: extend when less than half the lifetime is left.
    if (strtotime($row['expires_at']) < time() + SESSION_DAYS * 43200) {
        $pdo->prepare('UPDATE sessions SET expires_at = DATE_ADD(NOW(), INTERVAL ? DAY) WHERE token = ?')->execute([SESSION_DAYS, $token]);
    }
    $user = ['id' => (int) $row['id'], 'username' => $row['username'], 'display_name' => $row['display_name'],
        'created_at' => $row['created_at'], 'is_admin' => (bool) (int) $row['is_admin']];
    return $user;
}

function require_user(): array
{
    if (!db()) {
        fail('Profiles need the server database; it is not configured.', 503);
    }
    $u = current_user();
    if (!$u) {
        fail('Please sign in', 401);
    }
    return $u;
}

function public_user(array $u): array
{
    return ['id' => $u['id'], 'username' => $u['username'], 'display_name' => $u['display_name'],
        'is_admin' => !empty($u['is_admin'])];
}

/** The signed-in user, but only if they run this server. */
function require_admin(): array
{
    $u = require_user();
    // Re-read the flag rather than trust the session.
    if (!is_admin((int) $u['id'])) {
        fail('Admins only.', 403);
    }
    return $u;
}

function is_admin(int $userId): bool
{
    $pdo = db();
    if (!$pdo) {
        return false;
    }
    $st = $pdo->prepare('SELECT is_admin FROM users WHERE id = ?');
    $st->execute([$userId]);
    return (bool) (int) $st->fetchColumn();
}

/** How many days a new invite link stays usable. */
function invite_valid_days(): int
{
    return max(1, min(365, (int) (config()['invite_valid_days'] ?? 30)));
}

/**
 * Look up an invite by token for redemption. Fails the request when it cannot be used:
 * a revoked link is deliberately indistinguishable from one that never existed.
 */
function find_invite(string $token): array
{
    $pdo = db();
    if (!$pdo || !preg_match('/^[a-f0-9]{32}$/', $token)) {
        fail('This invitation link is not valid.', 404, ['code' => 'bad_invite']);
    }
    $st = $pdo->prepare('SELECT * FROM invites WHERE token = ?');
    $st->execute([$token]);
    $inv = $st->fetch();
    if (!$inv || $inv['revoked_at'] !== null) {
        fail('This invitation link is not valid.', 404, ['code' => 'bad_invite']);
    }
    if ($inv['used_at'] !== null) {
        fail('This invitation has already been used. Sign in instead.', 410, ['code' => 'invite_used']);
    }
    if (strtotime($inv['expires_at']) < time()) {
        fail('This invitation has expired. Ask for a new one.', 410, ['code' => 'invite_expired']);
    }
    return $inv;
}

/** True once anybody has an account: from then on a new profile needs an invite. */
function invites_required(): bool
{
    $pdo = db();
    if (!$pdo) {
        return false;
    }
    try {
        return (int) $pdo->query('SELECT COUNT(*) FROM users')->fetchColumn() > 0;
    } catch (PDOException $e) {
        return false;
    }
}

/** The site the invite links point at, taken from config, never from the request. */
function site_url(): string
{
    $url = trim((string) (config()['site_url'] ?? ''));
    if ($url !== '') {
        return rtrim($url, '/');
    }
    $https = (($_SERVER['HTTPS'] ?? '') !== '' && ($_SERVER['HTTPS'] ?? '') !== 'off')
        || ($_SERVER['HTTP_X_FORWARDED_PROTO'] ?? '') === 'https';
    $host = (string) ($_SERVER['HTTP_HOST'] ?? 'mtg.davidsaga.com');
    return ($https ? 'https://' : 'http://') . $host;
}

function new_session(int $userId): string
{
    $token = bin2hex(random_bytes(32));
    $pdo = db();
    $pdo->prepare('INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, NOW(), DATE_ADD(NOW(), INTERVAL ? DAY))')
        ->execute([$token, $userId, SESSION_DAYS]);
    if (random_int(1, 50) === 1) {
        $pdo->exec('DELETE FROM sessions WHERE expires_at < NOW()');
    }
    return $token;
}

function share_code(): string
{
    $alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
    $code = '';
    for ($i = 0; $i < 8; $i++) {
        $code .= $alphabet[random_int(0, strlen($alphabet) - 1)];
    }
    return $code;
}

/** Snapshot of one deck as stored for sharing (no ids that leak other data). */
function deck_snapshot(array $deck): array
{
    $cards = [];
    foreach ($deck['cards'] ?? [] as $c) {
        if (empty($c['name'])) {
            continue;
        }
        $entry = [
            'name' => mb_substr((string) $c['name'], 0, 191),
            'type' => mb_substr((string) ($c['type'] ?? 'unknown'), 0, 32),
            'subtype' => mb_substr((string) ($c['subtype'] ?? ''), 0, 191),
            'qty' => max(1, min(999, (int) ($c['qty'] ?? 1))),
        ];
        if (!empty($c['isCommander'])) {
            $entry['isCommander'] = true;
        }
        if (!empty($c['isBasic'])) {
            $entry['isBasic'] = true;
        }
        $cards[] = $entry;
    }
    return [
        'name' => mb_substr(trim((string) ($deck['name'] ?? 'Deck')), 0, 120) ?: 'Deck',
        'description' => mb_substr((string) ($deck['description'] ?? ''), 0, 2000),
        'cards' => $cards,
    ];
}

/** Keep every shared deck of this user in sync with their latest saved state. */
function refresh_shared_decks(int $userId, array $state): void
{
    $pdo = db();
    if (!$pdo) {
        return;
    }
    $st = $pdo->prepare('SELECT share_id, deck_id FROM shared_decks WHERE user_id = ?');
    $st->execute([$userId]);
    $rows = $st->fetchAll();
    if (!$rows) {
        return;
    }
    $byId = [];
    foreach ($state['decks'] ?? [] as $d) {
        if (!empty($d['id'])) {
            $byId[(string) $d['id']] = $d;
        }
    }
    $upd = $pdo->prepare('UPDATE shared_decks SET name = ?, deck = ?, updated_at = NOW() WHERE share_id = ?');
    foreach ($rows as $row) {
        if (isset($byId[$row['deck_id']])) {
            $snap = deck_snapshot($byId[$row['deck_id']]);
            $upd->execute([$snap['name'], json_encode($snap, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES), $row['share_id']]);
        }
    }
}

function log_lookup(string $kind, string $query, bool $cached): void
{
    $pdo = db();
    if (!$pdo) {
        return;
    }
    try {
        $st = $pdo->prepare('INSERT INTO lookups (kind, query, cached, created_at) VALUES (?, ?, ?, NOW())');
        $st->execute([$kind, mb_substr($query, 0, 255), $cached ? 1 : 0]);
    } catch (PDOException $e) {
        error_log('mtg-api log: ' . $e->getMessage());
    }
}

// ---------------------------------------------------------------- rate limiting

/**
 * Sliding-window counter. Returns true when the request is allowed.
 * Uses MySQL when available, otherwise a small file in the temp dir.
 */
function rate_limit_allow(string $bucket, int $limit, int $windowSeconds): bool
{
    if ($limit <= 0) {
        return true;
    }
    $pdo = db();
    if ($pdo) {
        try {
            $st = $pdo->prepare('INSERT INTO rate_limits (bucket, window_start, count) VALUES (?, NOW(), 1)
                ON DUPLICATE KEY UPDATE
                    count = IF(window_start < NOW() - INTERVAL ? SECOND, 1, count + 1),
                    window_start = IF(window_start < NOW() - INTERVAL ? SECOND, NOW(), window_start)');
            $st->execute([$bucket, $windowSeconds, $windowSeconds]);
            $st = $pdo->prepare('SELECT count FROM rate_limits WHERE bucket = ?');
            $st->execute([$bucket]);
            return (int) $st->fetchColumn() <= $limit;
        } catch (PDOException $e) {
            error_log('mtg-api ratelimit: ' . $e->getMessage());
        }
    }
    // File fallback
    $file = sys_get_temp_dir() . '/mtgkb-rl-' . sha1($bucket) . '.json';
    $now = time();
    $data = ['start' => $now, 'count' => 0];
    if (is_file($file)) {
        $prev = json_decode((string) file_get_contents($file), true);
        if (is_array($prev) && isset($prev['start'], $prev['count']) && $prev['start'] > $now - $windowSeconds) {
            $data = $prev;
        }
    }
    $data['count']++;
    @file_put_contents($file, json_encode($data), LOCK_EX);
    return $data['count'] <= $limit;
}

function client_ip(): string
{
    foreach (['HTTP_CF_CONNECTING_IP', 'HTTP_X_FORWARDED_FOR', 'REMOTE_ADDR'] as $key) {
        if (!empty($_SERVER[$key])) {
            return trim(explode(',', $_SERVER[$key])[0]);
        }
    }
    return '0.0.0.0';
}

// ---------------------------------------------------------------- HTTP client

/**
 * @return array{0:int,1:mixed,2:?string} [status, decoded json (or null), error]
 */
function http_json(string $url, ?array $postJson = null, array $headers = [], int $timeout = 25): array
{
    if (!function_exists('curl_init')) {
        return [0, null, 'PHP curl extension is not available'];
    }
    $ch = curl_init($url);
    $hdrs = array_merge(['Accept: application/json', 'User-Agent: ' . USER_AGENT], $headers);
    if ($postJson !== null) {
        curl_setopt($ch, CURLOPT_POST, true);
        curl_setopt($ch, CURLOPT_POSTFIELDS, json_encode($postJson, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES));
        $hdrs[] = 'Content-Type: application/json';
    }
    curl_setopt_array($ch, [
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_HTTPHEADER => $hdrs,
        CURLOPT_TIMEOUT => $timeout,
        CURLOPT_CONNECTTIMEOUT => 10,
        CURLOPT_FOLLOWLOCATION => true,
        CURLOPT_MAXREDIRS => 3,
    ]);
    $body = curl_exec($ch);
    if ($body === false) {
        $err = curl_error($ch);
        curl_close($ch);
        return [0, null, $err ?: 'connection failed'];
    }
    $status = (int) curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
    curl_close($ch);
    return [$status, json_decode((string) $body, true), null];
}

// ---------------------------------------------------------------- card records

function name_key(string $name): string
{
    return mb_strtolower(trim($name));
}

/** Compact record the frontend uses; mirrors normalizeScryfall() in index.html. */
function normalize_scryfall(array $c): array
{
    $faces = $c['card_faces'] ?? [];
    $face = $faces[0] ?? [];
    $imgs = $c['image_uris'] ?? ($face['image_uris'] ?? []);
    $oracle = $c['oracle_text'] ?? null;
    if ($oracle === null && $faces) {
        $oracle = implode("\n//\n", array_filter(array_map(fn($f) => $f['oracle_text'] ?? '', $faces)));
    }
    $prices = $c['prices'] ?? [];
    return [
        'name' => $c['name'] ?? '',
        'type_line' => $c['type_line'] ?? ($face['type_line'] ?? ''),
        'oracle_text' => $oracle ?? '',
        'mana_cost' => $c['mana_cost'] ?? ($face['mana_cost'] ?? ''),
        'cmc' => $c['cmc'] ?? null,
        'colors' => $c['colors'] ?? ($face['colors'] ?? []),
        'color_identity' => $c['color_identity'] ?? [],
        'power' => $c['power'] ?? ($face['power'] ?? null),
        'toughness' => $c['toughness'] ?? ($face['toughness'] ?? null),
        'price_usd' => $prices['usd'] ?? ($prices['usd_foil'] ?? null),
        'image_small' => $imgs['small'] ?? '',
        'image_normal' => $imgs['normal'] ?? '',
        'set' => $c['set'] ?? null,
        'set_name' => $c['set_name'] ?? null,
        'rarity' => $c['rarity'] ?? null,
        'scryfall_uri' => $c['scryfall_uri'] ?? null,
        'scryfall_id' => $c['id'] ?? null,
        'legal_commander' => $c['legalities']['commander'] ?? null,
    ];
}

function card_ttl_seconds(): int
{
    return max(1, (int) config()['card_ttl_hours']) * 3600;
}

/** @return array{card:array,fresh:bool}|null */
function cache_get_card(string $name): ?array
{
    $pdo = db();
    if (!$pdo) {
        return null;
    }
    $st = $pdo->prepare('SELECT data, fetched_at FROM cards WHERE name_key = ?');
    $st->execute([name_key($name)]);
    $row = $st->fetch();
    if (!$row) {
        return null;
    }
    $card = json_decode($row['data'], true);
    if (!is_array($card)) {
        return null;
    }
    $pdo->prepare('UPDATE cards SET hits = hits + 1 WHERE name_key = ?')->execute([name_key($name)]);
    $fresh = strtotime($row['fetched_at']) > time() - card_ttl_seconds();
    return ['card' => $card, 'fresh' => $fresh];
}

/** @return array<string, array{card:array,fresh:bool}> keyed by name_key */
function cache_get_cards(array $names): array
{
    $pdo = db();
    $out = [];
    if (!$pdo || !$names) {
        return $out;
    }
    $keys = array_values(array_unique(array_map('name_key', $names)));
    foreach (array_chunk($keys, 100) as $chunk) {
        $marks = implode(',', array_fill(0, count($chunk), '?'));
        $st = $pdo->prepare("SELECT name_key, data, fetched_at FROM cards WHERE name_key IN ($marks)");
        $st->execute($chunk);
        foreach ($st as $row) {
            $card = json_decode($row['data'], true);
            if (is_array($card)) {
                $out[$row['name_key']] = [
                    'card' => $card,
                    'fresh' => strtotime($row['fetched_at']) > time() - card_ttl_seconds(),
                ];
            }
        }
        $pdo->prepare("UPDATE cards SET hits = hits + 1 WHERE name_key IN ($marks)")->execute($chunk);
    }
    return $out;
}

function cache_put_card(array $card): void
{
    $pdo = db();
    if (!$pdo || empty($card['name'])) {
        return;
    }
    $st = $pdo->prepare('INSERT INTO cards (name_key, name, scryfall_id, data, fetched_at, hits)
        VALUES (?, ?, ?, ?, NOW(), 0)
        ON DUPLICATE KEY UPDATE name = VALUES(name), scryfall_id = VALUES(scryfall_id), data = VALUES(data), fetched_at = NOW()');
    $json = json_encode($card, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    $keys = [name_key($card['name'])];
    // Double-faced cards: also store under the front-face name so "Name" finds "Name // Back".
    $front = explode(' // ', $card['name'])[0];
    if ($front !== $card['name']) {
        $keys[] = name_key($front);
    }
    foreach ($keys as $key) {
        $st->execute([$key, $card['name'], $card['scryfall_id'] ?? null, $json]);
    }
}

function scryfall_named(string $name, bool $fuzzy): ?array
{
    $param = $fuzzy ? 'fuzzy' : 'exact';
    [$status, $json] = http_json(SCRYFALL_API . '/cards/named?' . $param . '=' . rawurlencode($name));
    if ($status === 200 && is_array($json) && ($json['object'] ?? '') === 'card') {
        return normalize_scryfall($json);
    }
    return null;
}

/**
 * Exact (or fuzzy) single-card lookup: cache first, then Scryfall, caching the result.
 * Returns [card|null, servedFromCache].
 */
function lookup_card(string $name, bool $fuzzy = false): array
{
    $hit = cache_get_card($name);
    if ($hit && $hit['fresh']) {
        return [$hit['card'], true];
    }
    $card = scryfall_named($name, $fuzzy);
    if ($card) {
        cache_put_card($card);
        return [$card, false];
    }
    if ($hit) { // stale but better than nothing while Scryfall is unreachable
        return [$hit['card'], true];
    }
    return [null, false];
}

/**
 * Batch lookup by exact names. Returns [cards in request order (null when unknown), not_found[], cacheHits].
 */
function lookup_cards(array $names): array
{
    $names = array_values(array_filter(array_map(fn($n) => trim((string) $n), $names), fn($n) => $n !== ''));
    $cached = cache_get_cards($names);
    $results = [];
    $toFetch = [];
    foreach ($names as $n) {
        $k = name_key($n);
        if (isset($cached[$k]) && $cached[$k]['fresh']) {
            $results[$k] = $cached[$k]['card'];
        } else {
            $toFetch[$k] = $n;
        }
    }
    $hits = count($results);

    foreach (array_chunk(array_values($toFetch), 75) as $chunk) {
        [$status, $json] = http_json(SCRYFALL_API . '/cards/collection', [
            'identifiers' => array_map(fn($n) => ['name' => $n], $chunk),
        ]);
        if ($status === 200 && is_array($json)) {
            foreach ($json['data'] ?? [] as $raw) {
                $card = normalize_scryfall($raw);
                cache_put_card($card);
                $results[name_key($card['name'])] = $card;
                $front = explode(' // ', $card['name'])[0];
                $results[name_key($front)] = $card;
            }
        }
    }

    $ordered = [];
    $notFound = [];
    foreach ($names as $n) {
        $k = name_key($n);
        if (isset($results[$k])) {
            $ordered[] = $results[$k];
        } elseif (isset($cached[$k])) { // stale fallback
            $ordered[] = $cached[$k]['card'];
        } else {
            $ordered[] = null;
            $notFound[] = $n;
        }
    }
    return [$ordered, $notFound, $hits];
}

/** Search: cached result list, else Scryfall. Returns [cards, servedFromCache]. */
function search_cards(string $query, int $limit = 30): array
{
    $query = trim(preg_replace('/\s+/', ' ', $query));
    $key = sha1(mb_strtolower($query) . '|' . $limit);
    $pdo = db();
    $ttl = max(1, (int) config()['search_ttl_hours']) * 3600;

    if ($pdo) {
        $st = $pdo->prepare('SELECT results, fetched_at FROM search_cache WHERE query_key = ?');
        $st->execute([$key]);
        $row = $st->fetch();
        if ($row && strtotime($row['fetched_at']) > time() - $ttl) {
            $cards = json_decode($row['results'], true);
            if (is_array($cards)) {
                $pdo->prepare('UPDATE search_cache SET hits = hits + 1 WHERE query_key = ?')->execute([$key]);
                return [$cards, true];
            }
        }
    }

    [$status, $json] = http_json(SCRYFALL_API . '/cards/search?q=' . rawurlencode($query) . '&unique=cards&order=name');
    if ($status === 404) {
        $cards = [];
    } elseif ($status === 200 && is_array($json)) {
        $cards = array_map('normalize_scryfall', array_slice($json['data'] ?? [], 0, $limit));
    } else {
        $detail = is_array($json) && isset($json['details']) ? $json['details'] : "Scryfall returned HTTP $status";
        throw new RuntimeException($detail);
    }

    if ($pdo) {
        foreach ($cards as $card) {
            cache_put_card($card);
        }
        $st = $pdo->prepare('INSERT INTO search_cache (query_key, query, results, fetched_at, hits) VALUES (?, ?, ?, NOW(), 0)
            ON DUPLICATE KEY UPDATE results = VALUES(results), fetched_at = NOW()');
        $st->execute([$key, mb_substr($query, 0, 500), json_encode($cards, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES)]);
    }
    return [$cards, false];
}

// ---------------------------------------------------------------- paid Claude plan

/**
 * Where this user stands with Claude features: paid (or admin), what the plan includes this month (allow), what they
 * used (used_by), and the fair-use meter (what their Claude calls cost against the most they may cost: 90% of what
 * they pay after IVA and Mercado Pago, so every subscriber leaves at least a 10% margin).
 * users.plan_uses, when set from the admin page, scales the allowances in percent (100 = normal, 200 = double).
 */
function claude_plan_status(?array $user): array
{
    $cfg = config();
    $allow = claude_allowances();
    $out = ['signed_in' => (bool) $user, 'paid' => false, 'admin' => false, 'free' => null, 'free_all' => claude_free_for_all(), 'until' => null, 'source' => null,
        'used' => 0, 'allow' => $allow, 'used_by' => array_fill_keys(CLAUDE_FEATURES, 0), 'scale' => 100, 'fair' => null,
        'price_mxn' => (int) $cfg['claude_plan']['price_mxn'], 'app_paused' => claude_app_paused(),
        'mp_enabled' => $cfg['mercadopago']['access_token'] !== '', 'mp_status' => null];
    $pdo = db();
    if (!$user || !$pdo) {
        return $out;
    }
    $st = $pdo->prepare('SELECT is_admin, plan_until, plan_source, plan_uses, mp_status, plan_free, (plan_until IS NOT NULL AND plan_until > NOW()) AS active FROM users WHERE id = ?');
    $st->execute([(int) $user['id']]);
    $r = $st->fetch();
    if (!$r) {
        return $out;
    }
    $out['admin'] = (bool) (int) $r['is_admin'];
    $out['paid'] = $out['admin'] || (bool) (int) $r['active'];
    $out['until'] = $r['plan_until'];
    $out['source'] = $r['plan_source'];
    $out['mp_status'] = $r['mp_status'];
    if ($r['plan_uses'] !== null) {
        $out['scale'] = max(0, (int) $r['plan_uses']);
        foreach ($out['allow'] as $k => $n) {
            $out['allow'][$k] = (int) round($n * $out['scale'] / 100);
        }
    }
    $month = gmdate('Y-m');
    $u = $pdo->prepare('SELECT uses, cost_usd FROM claude_usage WHERE user_id = ? AND month = ?');
    $u->execute([(int) $user['id'], $month]);
    $row = $u->fetch() ?: ['uses' => 0, 'cost_usd' => 0];
    $out['used'] = (int) $row['uses'];
    $f = $pdo->prepare('SELECT feature, uses FROM claude_feature_usage WHERE user_id = ? AND month = ?');
    $f->execute([(int) $user['id'], $month]);
    foreach ($f->fetchAll() as $fr) {
        $out['used_by'][$fr['feature']] = (int) $fr['uses'];
    }
    // Free access from the admin panel: one person (plan_free) or everyone (app setting). No monthly limit.
    if ((int) $r['plan_free']) {
        $out['paid'] = true; $out['free'] = 'gift'; $out['allow'] = null;
    } elseif ($out['free_all']) {
        $out['paid'] = true; $out['free'] = 'everyone'; $out['allow'] = null;
    }
    if ($out['admin']) {
        $out['allow'] = null;
    }
    if ($out['paid'] && !$out['free'] && !$out['admin']) {
        $cap = claude_fair_cap_mxn() * $out['scale'] / 100;
        $used = (float) $row['cost_usd'] * (float) $cfg['claude_plan']['fx_mxn'];
        $out['fair'] = ['used_mxn' => round($used, 2), 'cap_mxn' => round($cap, 2), 'pct' => $cap > 0 ? min(100, (int) floor($used / $cap * 100)) : 100];
    }
    return $out;
}

/** What one month of the plan includes, per feature (config defaults, changed from the admin page). */
function claude_allowances(): array
{
    $allow = config()['claude_plan']['allow'];
    $custom = json_decode((string) app_setting('claude_allow', ''), true);
    $out = [];
    foreach (CLAUDE_FEATURES as $k) {
        $out[$k] = max(0, (int) (is_array($custom) && isset($custom[$k]) ? $custom[$k] : ($allow[$k] ?? 0)));
    }
    return $out;
}

/** What one month's payment leaves after IVA and the Mercado Pago fee (MXN). */
function claude_plan_net_mxn(): float
{
    $p = config()['claude_plan'];
    $price = (float) $p['price_mxn'];
    $iva = (float) $p['iva'];
    return $price / (1 + $iva) - ((float) $p['mp_pct'] * $price + (float) $p['mp_fixed_mxn']) * (1 + $iva);
}

/** The most one subscriber's Claude calls may cost in a month, so even the heaviest user leaves the minimum margin. */
function claude_fair_cap_mxn(): float
{
    return max(0.0, claude_plan_net_mxn() * (1 - (float) config()['claude_plan']['min_margin']));
}

/** USD per million tokens: [input, output, cache write (5 min), cache read]. Unknown models are priced as Opus, to be safe. */
function claude_prices(string $model): array
{
    $m = strtolower($model);
    if (str_starts_with($m, 'claude-haiku-5-5')) return [0.10, 0.50, 0.125, 0.01];
    if (str_starts_with($m, 'claude-sonnet-5-6') || str_starts_with($m, 'claude-sonnet-5-5')) return [2, 10, 2.5, 0.10];
    if (str_starts_with($m, 'claude-sonnet-5')) return [2, 10, 2.5, 0.20];
    return [4, 20, 5, 0.20];
}

/** What one Messages API response cost, from the usage block it returned. */
function claude_cost_usd(string $model, array $usage): float
{
    [$pi, $po, $pw, $pr] = claude_prices($model);
    $in = (int) ($usage['input_tokens'] ?? 0);
    $out = (int) ($usage['output_tokens'] ?? 0);
    $cw = (int) ($usage['cache_creation_input_tokens'] ?? 0);
    $cr = (int) ($usage['cache_read_input_tokens'] ?? 0);
    $mult = str_starts_with(strtolower($model), 'claude-haiku-5-5') && $in + $cw + $cr > 100000 ? 5 : 1; // Haiku 5.5: prompts over 100k cost 5x
    return $mult * ($in * $pi + $out * $po + $cw * $pw + $cr * $pr) / 1e6;
}

/** Log one Claude call with its real tokens and cost, and add the cost to the user's month. */
function claude_record(string $feature, string $model, $usage): void
{
    $pdo = db();
    if (!$pdo || !is_array($usage)) {
        return;
    }
    $user = current_user();
    $uid = $user ? (int) $user['id'] : null;
    $cost = claude_cost_usd($model, $usage);
    try {
        $pdo->prepare('INSERT INTO claude_calls (user_id, feature, model, in_tok, out_tok, cache_read, cache_write, cost_usd, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, NOW())')
            ->execute([$uid, mb_substr($feature, 0, 16), mb_substr($model, 0, 64), (int) ($usage['input_tokens'] ?? 0), (int) ($usage['output_tokens'] ?? 0),
                (int) ($usage['cache_read_input_tokens'] ?? 0), (int) ($usage['cache_creation_input_tokens'] ?? 0), $cost]);
        if ($uid) {
            $pdo->prepare('INSERT INTO claude_usage (user_id, month, uses, cost_usd) VALUES (?, ?, 0, ?) ON DUPLICATE KEY UPDATE cost_usd = cost_usd + VALUES(cost_usd)')
                ->execute([$uid, gmdate('Y-m'), $cost]);
        }
    } catch (PDOException $e) {
        error_log('mtg-api claude_record: ' . $e->getMessage());
    }
}

/** What all Claude calls cost this calendar month (USD). */
function claude_month_spend_usd(): float
{
    $pdo = db();
    if (!$pdo) {
        return 0.0;
    }
    $st = $pdo->prepare('SELECT COALESCE(SUM(cost_usd), 0) FROM claude_calls WHERE created_at >= ?');
    $st->execute([gmdate('Y-m-01 00:00:00')]);
    return (float) $st->fetchColumn();
}

/** The admin's monthly limit for the whole app (MXN, 0 = none). When reached, Claude features pause until the 1st. */
function claude_app_limit_mxn(): float
{
    return max(0.0, (float) app_setting('claude_month_limit_mxn', '0'));
}

function claude_app_paused(): bool
{
    $limit = claude_app_limit_mxn();
    return $limit > 0 && claude_month_spend_usd() * (float) config()['claude_plan']['fx_mxn'] >= $limit;
}

function app_setting(string $k, ?string $default = null): ?string
{
    $pdo = db();
    if (!$pdo) {
        return $default;
    }
    $st = $pdo->prepare('SELECT v FROM app_settings WHERE k = ?');
    $st->execute([$k]);
    $v = $st->fetchColumn();
    return $v === false ? $default : (string) $v;
}

function set_app_setting(string $k, string $v): void
{
    $pdo = db();
    if ($pdo) {
        $pdo->prepare('INSERT INTO app_settings (k, v) VALUES (?, ?) ON DUPLICATE KEY UPDATE v = VALUES(v)')->execute([$k, $v]);
    }
}

/** The admin's "Claude free for everyone" switch. */
function claude_free_for_all(): bool
{
    return app_setting('claude_free_all', '0') === '1';
}

/** Count one use of a feature for a user this month. */
function claude_charge(int $userId, string $feature, int $n = 1): void
{
    $pdo = db();
    if (!$pdo || $n <= 0) {
        return;
    }
    $month = gmdate('Y-m');
    $pdo->prepare('INSERT INTO claude_usage (user_id, month, uses) VALUES (?, ?, ?) ON DUPLICATE KEY UPDATE uses = uses + VALUES(uses)')
        ->execute([$userId, $month, $n]);
    $pdo->prepare('INSERT INTO claude_feature_usage (user_id, month, feature, uses) VALUES (?, ?, ?, ?) ON DUPLICATE KEY UPDATE uses = uses + VALUES(uses)')
        ->execute([$userId, $month, $feature, $n]);
}

const CLAUDE_FEATURE_NAMES = ['smart' => 'Smart games', 'smart_plus' => 'Smart+ games', 'advice' => 'Ask Claude questions',
    'compare' => 'deck comparisons', 'explain' => 'Rewind explanations', 'photo' => 'card photo lookups'];

/**
 * The gate check without stopping the request: ['how' => 'plan'|'admin'|'passcode'] when allowed,
 * else ['status' => ..., 'error' => ..., 'extra' => [...]]. See claude_gate().
 */
function claude_gate_try(string $feature, ?string $gameKey = null): array
{
    $cfg = config();
    $user = current_user();
    $st = claude_plan_status($user);
    if ($st['app_paused'] && !$st['admin']) {
        return ['status' => 503, 'error' => 'Claude features are resting until the 1st of next month. The classic AI plays meanwhile.', 'extra' => ['code' => 'app_budget']];
    }
    if ($user && $st['paid']) {
        if ($st['admin']) {
            return ['how' => 'admin'];
        }
        $pdo = db();
        $gameKey = $gameKey !== null ? mb_substr($gameKey, 0, 80) : null;
        $charge = 1;
        if ($gameKey !== null && $pdo) {
            $chk = $pdo->prepare('SELECT 1 FROM claude_game_charges WHERE user_id = ? AND game_key = ?');
            $chk->execute([(int) $user['id'], $gameKey]);
            $charge = $chk->fetchColumn() ? 0 : 1;   // later decisions of the same game are free
        }
        if (!$st['free']) {
            if ($st['fair'] && $st['fair']['used_mxn'] >= $st['fair']['cap_mxn']) {
                return ['status' => 429, 'error' => "You've reached this month's fair-use limit for Claude. It resets on the 1st; the classic AI plays meanwhile.",
                    'extra' => ['code' => 'fair_use', 'plan' => $st]];
            }
            $allow = (int) ($st['allow'][$feature] ?? 0);
            if ($charge > 0 && $st['used_by'][$feature] + $charge > $allow) {
                return ['status' => 429, 'error' => "You've used all $allow of this month's " . (CLAUDE_FEATURE_NAMES[$feature] ?? 'Claude uses') . '. They reset on the 1st.',
                    'extra' => ['code' => 'monthly_cap', 'feature' => $feature, 'plan' => $st]];
            }
        }
        if ($charge > 0 && $gameKey !== null && $pdo) {
            $pdo->prepare('INSERT IGNORE INTO claude_game_charges (user_id, game_key, created_at) VALUES (?, ?, NOW())')->execute([(int) $user['id'], $gameKey]);
        }
        claude_charge((int) $user['id'], $feature, $charge);
        return ['how' => 'plan'];
    }
    $passcode = (string) ($cfg['app_passcode'] ?? '');
    $given = (string) ($_SERVER['HTTP_X_APP_KEY'] ?? '');
    if ($passcode !== '' && $given !== '' && hash_equals($passcode, $given)) {
        return ['how' => 'passcode'];
    }
    $msg = $user ? 'Claude features need the paid plan.' : 'Sign in and get the paid plan to use Claude features.';
    return ['status' => 402, 'error' => $msg, 'extra' => ['code' => 'plan_required', 'plan' => $st]];
}

/**
 * Gate for every feature that spends Claude credit ($feature: one of CLAUDE_FEATURES). Allowed when:
 *   a) the signed-in user has the paid plan (or is an admin), the feature's monthly allowance isn't used up and their
 *      Claude cost this month is under the fair-use ceiling (admins and free gifts skip both), or
 *   b) the request carries the shared app passcode (the backup way in).
 * Nobody but admins gets in once the app's monthly spending limit is reached.
 * $gameKey: a Smart game or a game's Rewind questions count once, not per call.
 * Returns how the request got in: 'plan', 'admin' or 'passcode'. Fails with a clear message otherwise.
 */
function claude_gate(string $feature, ?string $gameKey = null): string
{
    $r = claude_gate_try($feature, $gameKey);
    if (isset($r['how'])) {
        return $r['how'];
    }
    fail($r['error'], $r['status'], $r['extra']);
}

/** Call the Mercado Pago REST API with the server's access token. Returns [status, decoded body or null, error or null]. */
function mp_api(string $method, string $path, ?array $body = null): array
{
    $token = (string) (config()['mercadopago']['access_token'] ?? '');
    if ($token === '') {
        return [0, null, 'Mercado Pago is not configured'];
    }
    $base = (string) (config()['mercadopago']['api_base'] ?? '') ?: 'https://api.mercadopago.com';   // overridable for tests only
    $ch = curl_init(rtrim($base, '/') . $path);
    $headers = ['Authorization: Bearer ' . $token, 'Content-Type: application/json'];
    curl_setopt_array($ch, [CURLOPT_RETURNTRANSFER => true, CURLOPT_CUSTOMREQUEST => $method, CURLOPT_TIMEOUT => 30, CURLOPT_HTTPHEADER => $headers]);
    if ($body !== null) {
        curl_setopt($ch, CURLOPT_POSTFIELDS, json_encode($body));
    }
    $raw = curl_exec($ch);
    $err = $raw === false ? curl_error($ch) : null;
    $status = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);
    return [$status, $raw !== false ? json_decode((string) $raw, true) : null, $err];
}

/**
 * Bring a user's plan in line with their Mercado Pago subscription (read from Mercado Pago itself, never from
 * what a notification claims). Authorized: paid until the next charge date plus 3 days' grace.
 * Paused or cancelled: they keep what they already paid for; nothing is extended.
 */
function mp_sync_preapproval(string $preId): ?array
{
    [$status, $p] = mp_api('GET', '/preapproval/' . rawurlencode($preId));
    if ($status !== 200 || !is_array($p)) {
        return null;
    }
    $ref = (string) ($p['external_reference'] ?? '');
    if (!preg_match('/^mtgkb-u(\d+)$/', $ref, $m)) {
        return null;
    }
    $uid = (int) $m[1];
    $pdo = db();
    if (!$pdo) {
        return null;
    }
    $state = (string) ($p['status'] ?? '');
    $pdo->prepare('UPDATE users SET mp_preapproval = ?, mp_status = ? WHERE id = ?')->execute([$preId, mb_substr($state, 0, 20), $uid]);
    if ($state === 'authorized') {
        $next = !empty($p['next_payment_date']) ? strtotime((string) $p['next_payment_date']) : false;
        $until = gmdate('Y-m-d H:i:s', ($next && $next > time() ? $next : time() + 31 * 86400) + 3 * 86400);
        $pdo->prepare("UPDATE users SET plan_until = GREATEST(COALESCE(plan_until, '1970-01-01'), ?), plan_source = 'mercadopago' WHERE id = ?")->execute([$until, $uid]);
    }
    return ['user_id' => $uid, 'status' => $state];
}

