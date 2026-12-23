<?php
/**
 * "Send to Claude": players report cards the AI match didn't resolve properly.
 *
 *   POST api/engine_reports.php  {card, type_line?, oracle, did?, note?, context?}
 *        -> {ok, issue_url?, issue_number?, merged}   (signed-in users, 25 reports per user per day)
 *   GET  api/engine_reports.php?list=1                -> {ok, cards: [...]}   (admin only)
 *
 * Each card gets one GitHub issue labelled "engine-gap" (repeat reports add a comment).
 * A nightly scheduled task reads those issues, adds the missing rules, tests and deploys.
 * The GitHub token lives only in api/config.php ('github' => ['token' => ..., 'repo' => ...]).
 * Without a token, reports are still stored in MySQL and shown in the admin list.
 */
require __DIR__ . '/bootstrap.php';

const REPORTS_PER_DAY = 25;

function reports_schema(PDO $pdo): void
{
    $pdo->exec('CREATE TABLE IF NOT EXISTS engine_report_cards (
        id           INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        card_key     VARCHAR(191) NOT NULL,
        card_name    VARCHAR(191) NOT NULL,
        issue_number INT UNSIGNED DEFAULT NULL,
        reports      INT UNSIGNED NOT NULL DEFAULT 0,
        first_at     DATETIME     NOT NULL,
        last_at      DATETIME     NOT NULL,
        UNIQUE KEY uq_card (card_key)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci');
    $pdo->exec('CREATE TABLE IF NOT EXISTS engine_reports (
        id         INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        user_id    INT UNSIGNED NOT NULL,
        card_name  VARCHAR(191) NOT NULL,
        oracle     TEXT         DEFAULT NULL,
        did        TEXT         DEFAULT NULL,
        note       VARCHAR(600) DEFAULT NULL,
        context    VARCHAR(60)  DEFAULT NULL,
        created_at DATETIME     NOT NULL,
        INDEX er_card (card_name),
        INDEX er_user (user_id, created_at)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci');
}

/** GitHub REST call. Returns [status, json]. */
function gh(string $method, string $path, ?array $body = null): array
{
    $cfg = config()['github'] ?? [];
    $token = trim((string) ($cfg['token'] ?? ''));
    $repo = trim((string) ($cfg['repo'] ?? 'davidsaga23/mgt-tester'));
    if ($token === '' || !function_exists('curl_init')) {
        return [0, null];
    }
    $ch = curl_init('https://api.github.com/repos/' . $repo . $path);
    curl_setopt_array($ch, [
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_CUSTOMREQUEST => $method,
        CURLOPT_TIMEOUT => 20,
        CURLOPT_CONNECTTIMEOUT => 8,
        CURLOPT_HTTPHEADER => [
            'Accept: application/vnd.github+json',
            'Authorization: Bearer ' . $token,
            'X-GitHub-Api-Version: 2022-11-28',
            'User-Agent: ' . USER_AGENT,
            'Content-Type: application/json',
        ],
    ]);
    if ($body !== null) {
        curl_setopt($ch, CURLOPT_POSTFIELDS, json_encode($body, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES));
    }
    $res = curl_exec($ch);
    $status = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);
    return [$status, $res === false ? null : json_decode((string) $res, true)];
}

/** Keep report text inert on GitHub: no @mentions, no closing code fences. */
function gh_safe(string $s, int $max): string
{
    $s = mb_substr(trim($s), 0, $max);
    $s = str_replace(['@', '```'], ["@\u{200B}", "'''"], $s);
    return $s;
}

function report_markdown(array $r, bool $first): string
{
    $lines = [];
    if ($first) {
        $lines[] = '**Card:** ' . gh_safe($r['card'], 150) . ($r['type_line'] !== '' ? '  ·  ' . gh_safe($r['type_line'], 120) : '');
        $lines[] = '';
        $lines[] = '**Rules text**';
        $lines[] = '```';
        $lines[] = gh_safe($r['oracle'], 2000);
        $lines[] = '```';
    } else {
        $lines[] = '**Another report** for this card.';
    }
    $lines[] = '';
    $lines[] = '**What the engine did:** ' . ($r['did'] !== '' ? gh_safe($r['did'], 1000) : '_(nothing recorded)_');
    if ($r['note'] !== '') {
        $lines[] = '';
        $lines[] = '**Player note:**';
        $lines[] = '> ' . str_replace("\n", "\n> ", gh_safe($r['note'], 600));
    }
    if ($r['context'] !== '') {
        $lines[] = '';
        $lines[] = '_Reported from: ' . gh_safe($r['context'], 60) . '_';
    }
    return implode("\n", $lines);
}

$pdo = db();
if (!$pdo) {
    fail('Reports need the server database; it is not configured.', 503);
}
reports_schema($pdo);

if ($_SERVER['REQUEST_METHOD'] === 'GET') {
    require_admin();
    $rows = $pdo->query('SELECT card_name, issue_number, reports, first_at, last_at FROM engine_report_cards ORDER BY last_at DESC LIMIT 200')->fetchAll();
    json_out(['ok' => true, 'cards' => $rows, 'github' => !empty(config()['github']['token'])]);
}

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    fail('Use POST', 405);
}

$user = require_user();
if (!rate_limit_allow('engine_report:' . $user['id'], REPORTS_PER_DAY, 86400)) {
    fail('You have sent the maximum of ' . REPORTS_PER_DAY . ' reports today. Thanks, try again tomorrow.', 429);
}

$in = read_json_body();
$r = [
    'card'      => trim((string) ($in['card'] ?? '')),
    'type_line' => trim((string) ($in['type_line'] ?? '')),
    'oracle'    => trim((string) ($in['oracle'] ?? '')),
    'did'       => trim((string) ($in['did'] ?? '')),
    'note'      => trim((string) ($in['note'] ?? '')),
    'context'   => trim((string) ($in['context'] ?? '')),
];
if ($r['card'] === '' || mb_strlen($r['card']) > 150) {
    fail('Card name missing');
}
if ($r['oracle'] === '' && $r['note'] === '') {
    fail('Nothing to report: the card text has not loaded and there is no note');
}

$key = mb_strtolower($r['card']);
$pdo->prepare('INSERT INTO engine_reports (user_id, card_name, oracle, did, note, context, created_at) VALUES (?, ?, ?, ?, ?, ?, NOW())')
    ->execute([$user['id'], mb_substr($r['card'], 0, 150), mb_substr($r['oracle'], 0, 2000), mb_substr($r['did'], 0, 1000), mb_substr($r['note'], 0, 600), mb_substr($r['context'], 0, 60)]);

$st = $pdo->prepare('SELECT * FROM engine_report_cards WHERE card_key = ?');
$st->execute([$key]);
$card = $st->fetch();
if ($card) {
    $pdo->prepare('UPDATE engine_report_cards SET reports = reports + 1, last_at = NOW() WHERE id = ?')->execute([$card['id']]);
} else {
    $pdo->prepare('INSERT INTO engine_report_cards (card_key, card_name, reports, first_at, last_at) VALUES (?, ?, 1, NOW(), NOW())')->execute([$key, $r['card']]);
    $card = ['id' => (int) $pdo->lastInsertId(), 'issue_number' => null];
}

// File on GitHub: comment on the card's open issue, or open a new one (also when an earlier fix didn't hold).
$issueNumber = $card['issue_number'] ? (int) $card['issue_number'] : 0;
$issueUrl = null;
$merged = false;
if ($issueNumber) {
    [$s, $issue] = gh('GET', '/issues/' . $issueNumber);
    if ($s === 200 && ($issue['state'] ?? '') === 'open') {
        [$s2] = gh('POST', '/issues/' . $issueNumber . '/comments', ['body' => report_markdown($r, false)]);
        if ($s2 === 201) {
            $merged = true;
            $issueUrl = $issue['html_url'] ?? null;
        }
    } elseif ($s === 200) {
        $r['note'] = trim('Reported again after #' . $issueNumber . ' was closed, so the earlier fix may not cover this. ' . $r['note']);
        $issueNumber = 0;
    }
}
if (!$merged && !$issueNumber) {
    [$s, $issue] = gh('POST', '/issues', [
        'title' => 'Engine gap: ' . mb_substr($r['card'], 0, 120),
        'body' => report_markdown($r, true),
        'labels' => ['engine-gap'],
    ]);
    if ($s === 201 && isset($issue['number'])) {
        $issueNumber = (int) $issue['number'];
        $issueUrl = $issue['html_url'] ?? null;
        $pdo->prepare('UPDATE engine_report_cards SET issue_number = ? WHERE id = ?')->execute([$issueNumber, $card['id']]);
    }
}

json_out(['ok' => true, 'issue_number' => $issueNumber ?: null, 'issue_url' => $issueUrl, 'merged' => $merged]);
