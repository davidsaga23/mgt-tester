<?php
/**
 * "Send to Claude": players report cards the AI match didn't resolve properly.
 *
 *   POST api/engine_reports.php  {card, type_line?, oracle, did?, note?, context?}
 *        -> {ok, issue_url?, issue_number?, merged}   (signed-in users, 25 reports per user per day)
 *   POST api/engine_reports.php  {cards: [{card, type_line, oracle, did}], context}
 *        -> {ok, sent, skipped, issues: [{number, url}]}   (whole-collection scan; 2 per user per day, up to 400 cards;
 *           cards already sent in the last 14 days are skipped; new ones are grouped into batch issues of 40)
 *   POST api/engine_reports.php  {game: {title, note, summary, board, log: [lines]}}
 *        -> {ok, issue_number?, issue_url?}   (a whole AI match sent for review; 6 per user per day; labels engine-gap + game-review)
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
    $base = rtrim((string) ($cfg['api_base'] ?? 'https://api.github.com'), '/'); // tests point this at a stand-in
    $ch = curl_init($base . '/repos/' . $repo . $path);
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
$in = read_json_body();

// ---- Whole-collection scan: many cards in one request, filed as batch issues ----
if (isset($in['cards']) && is_array($in['cards'])) {
    if (!rate_limit_allow('engine_bulk:' . $user['id'], 2, 86400)) {
        fail('You can send a full collection scan twice a day. Thanks, try again tomorrow.', 429);
    }
    $context = mb_substr(trim((string) ($in['context'] ?? 'collection scan')), 0, 60);
    $fresh = [];
    $skipped = 0;
    $seen = [];
    $recent = $pdo->prepare('SELECT 1 FROM engine_report_cards WHERE card_key = ? AND last_at > DATE_SUB(NOW(), INTERVAL 14 DAY)');
    foreach (array_slice($in['cards'], 0, 400) as $c) {
        if (!is_array($c)) {
            continue;
        }
        $name = trim((string) ($c['card'] ?? ''));
        $key = mb_strtolower($name);
        if ($name === '' || mb_strlen($name) > 150 || isset($seen[$key])) {
            continue;
        }
        $seen[$key] = true;
        $recent->execute([$key]);
        if ($recent->fetchColumn()) {
            $skipped++;
            continue;
        }
        $fresh[] = ['card' => $name, 'type_line' => mb_substr(trim((string) ($c['type_line'] ?? '')), 0, 120),
            'oracle' => mb_substr(trim((string) ($c['oracle'] ?? '')), 0, 1200), 'did' => mb_substr(trim((string) ($c['did'] ?? '')), 0, 400)];
    }
    $ins = $pdo->prepare('INSERT INTO engine_reports (user_id, card_name, oracle, did, note, context, created_at) VALUES (?, ?, ?, ?, NULL, ?, NOW())');
    $upsert = $pdo->prepare('INSERT INTO engine_report_cards (card_key, card_name, reports, first_at, last_at) VALUES (?, ?, 1, NOW(), NOW())
        ON DUPLICATE KEY UPDATE reports = reports + 1, last_at = NOW()');
    foreach ($fresh as $c) {
        $ins->execute([$user['id'], $c['card'], $c['oracle'], $c['did'], $context]);
        $upsert->execute([mb_strtolower($c['card']), $c['card']]);
    }
    $issues = [];
    $chunks = array_chunk($fresh, 40);
    $total = count($fresh);
    $setIssue = $pdo->prepare('UPDATE engine_report_cards SET issue_number = ? WHERE card_key = ?');
    foreach ($chunks as $i => $chunk) {
        $from = $i * 40 + 1;
        $to = $from + count($chunk) - 1;
        $body = ["Cards from a whole-collection scan that the AI match does not fully automate yet.",
            "Tick each box when its card works (the nightly run does this). Close the issue when every box is ticked.", '',
            '### Checklist'];
        foreach ($chunk as $c) {
            $body[] = '- [ ] ' . gh_safe($c['card'], 150);
        }
        $body[] = '';
        $body[] = '### Cards';
        foreach ($chunk as $c) {
            $body[] = '#### ' . gh_safe($c['card'], 150) . ($c['type_line'] !== '' ? '  ·  ' . gh_safe($c['type_line'], 120) : '');
            $body[] = '```';
            $body[] = gh_safe($c['oracle'], 1200);
            $body[] = '```';
            if ($c['did'] !== '') {
                $body[] = '**Support check:** ' . gh_safe($c['did'], 400);
            }
            $body[] = '';
        }
        [$s, $issue] = gh('POST', '/issues', [
            'title' => sprintf('Collection scan: cards %d to %d of %d', $from, $to, $total),
            'body' => implode("\n", $body),
            'labels' => ['engine-gap', 'collection-scan'],
        ]);
        if ($s === 201 && isset($issue['number'])) {
            $issues[] = ['number' => (int) $issue['number'], 'url' => $issue['html_url'] ?? null];
            foreach ($chunk as $c) {
                $setIssue->execute([(int) $issue['number'], mb_strtolower($c['card'])]);
            }
        }
        usleep(400000); // stay well under GitHub's rate limit for creating issues
    }
    json_out(['ok' => true, 'sent' => $total, 'skipped' => $skipped, 'issues' => $issues, 'github' => !empty(config()['github']['token'])]);
}

// ---- A whole game sent for review: the player's note, the board and the full log, as one issue ----
if (isset($in['game']) && is_array($in['game'])) {
    if (!rate_limit_allow('engine_game:' . $user['id'], 6, 86400)) {
        fail('You can send 6 games a day. Thanks, try again tomorrow.', 429);
    }
    $g = $in['game'];
    $title = mb_substr(trim((string) ($g['title'] ?? 'AI match')), 0, 120);
    $note = mb_substr(trim((string) ($g['note'] ?? '')), 0, 1500);
    $summary = mb_substr(trim((string) ($g['summary'] ?? '')), 0, 1500);
    $board = mb_substr(trim((string) ($g['board'] ?? '')), 0, 8000);
    $lines = [];
    foreach (array_slice(is_array($g['log'] ?? null) ? $g['log'] : [], -2000) as $l) {
        $l = mb_substr(trim((string) $l), 0, 400);
        if ($l !== '') {
            $lines[] = $l;
        }
    }
    // A GitHub issue holds 65,536 characters: keep the newest log lines that fit
    $kept = [];
    $budget = 42000;
    for ($i = count($lines) - 1; $i >= 0; $i--) {
        $len = mb_strlen($lines[$i]) + 1;
        if ($budget - $len < 0) {
            break;
        }
        $budget -= $len;
        array_unshift($kept, $lines[$i]);
    }
    $cut = count($lines) - count($kept);
    $body = ['A player sent this AI match for review. Check the log against the Comprehensive Rules (Commander, 1v1, 40 life).',
        'Fix any rules mistake in the engine with a test, or explain in a comment, in plain words, why each questioned play was legal.', ''];
    if ($note !== '') {
        $body[] = '**Player note:**';
        $body[] = '> ' . str_replace("\n", "\n> ", gh_safe($note, 1500));
        $body[] = '';
    }
    if ($summary !== '') {
        $body[] = '**Match:** ' . gh_safe($summary, 1500);
        $body[] = '';
    }
    $body[] = '### Board when sent';
    $body[] = '```';
    $body[] = gh_safe($board, 8000);
    $body[] = '```';
    $body[] = '### Game log' . ($cut > 0 ? " (last " . count($kept) . " lines; $cut earlier lines left out)" : '');
    $body[] = '```';
    $body[] = gh_safe(implode("\n", $kept), 45000);
    $body[] = '```';
    $pdo->prepare('INSERT INTO engine_reports (user_id, card_name, oracle, did, note, context, created_at) VALUES (?, ?, NULL, ?, ?, ?, NOW())')
        ->execute([$user['id'], '(game review)', mb_substr($summary, 0, 1000), mb_substr($note, 0, 600), 'game review']);
    [$s, $issue] = gh('POST', '/issues', [
        'title' => 'Game review: ' . $title,
        'body' => implode("\n", $body),
        'labels' => ['engine-gap', 'game-review'],
    ]);
    $ok = $s === 201 && isset($issue['number']);
    if (!$ok && !empty(config()['github']['token'])) {
        // Don't tell the player it was sent when GitHub refused it: the full log would be lost.
        error_log('mtg-api engine_reports: game review not filed, GitHub status ' . $s . ' ' . mb_substr((string) ($issue['message'] ?? ''), 0, 200));
        fail('Could not deliver the game to Claude right now. Please try again in a minute.', 502);
    }
    json_out(['ok' => true, 'issue_number' => $ok ? (int) $issue['number'] : null, 'issue_url' => $ok ? ($issue['html_url'] ?? null) : null,
        'github' => !empty(config()['github']['token'])]);
}

if (!rate_limit_allow('engine_report:' . $user['id'], REPORTS_PER_DAY, 86400)) {
    fail('You have sent the maximum of ' . REPORTS_PER_DAY . ' reports today. Thanks, try again tomorrow.', 429);
}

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
