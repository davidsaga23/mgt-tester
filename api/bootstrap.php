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
            'identify_limit_per_hour' => 20,
            'card_ttl_hours' => 24,
            'search_ttl_hours' => 24,
        ];
        $cfg['anthropic'] += ['api_key' => '', 'model' => 'claude-opus-5'];
    }
    return $cfg;
}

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
