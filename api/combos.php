<?php
/**
 * Proxy for Commander Spellbook /find-my-combos (avoids CORS: their API only allows commanderspellbook.com).
 *
 * Their answer is paginated (count/next/results) and, unasked, holds up to 1000 combos with full card data,
 * prices and legalities: several MB that shared hosting can run out of memory or time decoding. So we ask for
 * small pages, keep only the fields the app shows, and stop at a time budget (returning what we have, marked
 * "partial"). Response: { included: [...], almostIncluded: [...], partial: bool }.
 * Each combo: { id, uses: [{name, zoneLocations, mustBeCommander}], produces: [names], prerequisites, description, identity }.
 */
declare(strict_types=1);

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    http_response_code(405);
    echo json_encode(['error' => 'POST only']);
    exit;
}

@set_time_limit(90);

$input = file_get_contents('php://input');
$data = json_decode($input, true);

if (!$data || !isset($data['commanders']) || !isset($data['main']) || !is_array($data['commanders']) || !is_array($data['main'])) {
    http_response_code(400);
    echo json_encode(['error' => 'Missing commanders or main']);
    exit;
}

// CSB_URL only exists so the test suite can point this at a local stand-in
$csb_url = getenv('CSB_URL') ?: 'https://backend.commanderspellbook.com/find-my-combos';

// The API expects commanders and main as [{card, quantity}]
$body = json_encode([
    'commanders' => array_map(fn($name) => ['card' => (string)$name, 'quantity' => 1], $data['commanders']),
    'main' => $data['main'],
]);

const PAGE_SIZE = 100;   // combos per request
const MAX_PAGES = 10;    // at most 1000 combos, same as their own default
const BUDGET    = 30;    // seconds for all pages together

function csb_page(string $url, string $body, int $timeout): array {
    $ch = curl_init($url);
    curl_setopt_array($ch, [
        CURLOPT_POST           => true,
        CURLOPT_POSTFIELDS     => $body,
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_CONNECTTIMEOUT => 10,
        CURLOPT_TIMEOUT        => max(5, $timeout),
        CURLOPT_HTTPHEADER     => [
            'Content-Type: application/json',
            'Accept: application/json',
            'User-Agent: MTGCommanderKB/1.0 (+https://mtg.davidsaga.com)',
        ],
        CURLOPT_FOLLOWLOCATION => true,
        CURLOPT_MAXREDIRS      => 3,
    ]);
    $response = curl_exec($ch);
    $code = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
    $error = curl_error($ch);
    curl_close($ch);
    return [$response, $code, $error];
}

// Only what the app shows, in a shape that doesn't change when their API adds fields
function slim_combo(array $v): array {
    $uses = [];
    foreach (($v['uses'] ?? []) as $u) {
        $name = is_array($u['card'] ?? null) ? ($u['card']['name'] ?? '') : ($u['card'] ?? ($u['name'] ?? ''));
        if ($name === '') continue;
        $uses[] = ['name' => $name, 'zoneLocations' => $u['zoneLocations'] ?? [], 'mustBeCommander' => !empty($u['mustBeCommander'])];
    }
    $produces = [];
    foreach (($v['produces'] ?? []) as $p) {
        $n = is_array($p) ? ($p['feature']['name'] ?? ($p['name'] ?? '')) : (string)$p;
        if ($n !== '') $produces[] = $n;
    }
    $prereq = trim(implode("\n", array_filter([
        $v['easyPrerequisites'] ?? '',
        $v['notablePrerequisites'] ?? '',
        $v['otherPrerequisites'] ?? '',
    ], fn($s) => is_string($s) && trim($s) !== '')));
    return [
        'id' => (string)($v['id'] ?? ''),
        'uses' => $uses,
        'produces' => $produces,
        'prerequisites' => $prereq,
        'description' => is_string($v['description'] ?? null) ? $v['description'] : '',
        'identity' => is_string($v['identity'] ?? null) ? $v['identity'] : '',
    ];
}

$start = microtime(true);
$included = [];
$almost = [];
$partial = false;
$sep = strpos($csb_url, '?') === false ? '?' : '&';

for ($page = 0; $page < MAX_PAGES; $page++) {
    $left = BUDGET - (int)(microtime(true) - $start);
    if ($left < 5) { $partial = true; break; }
    [$response, $code, $error] = csb_page($csb_url . $sep . 'limit=' . PAGE_SIZE . '&offset=' . ($page * PAGE_SIZE), $body, $left);

    if ($response === false || $error || $code >= 400) {
        if ($page > 0) { $partial = true; break; }   // keep the pages we already have
        $why = $code === 429 ? 'Commander Spellbook is busy right now (too many requests), try again in a minute'
            : ($code >= 400 ? "Commander Spellbook returned HTTP $code" : 'Failed to reach Commander Spellbook: ' . $error);
        http_response_code($code === 429 ? 429 : 502);
        echo json_encode(['error' => $why]);
        exit;
    }

    $json = json_decode($response, true);
    unset($response);
    if (!is_array($json)) {
        if ($page > 0) { $partial = true; break; }
        http_response_code(502);
        echo json_encode(['error' => 'Invalid answer from Commander Spellbook']);
        exit;
    }

    // Paginated: { results: { included, almostIncluded, ... }, next }. Older shapes are still read.
    $results = $json['results'] ?? $json;
    if (isset($results[0]) && is_array($results[0])) {
        foreach ($results as $v) { if (!empty($v['included'])) $included[] = slim_combo($v); else $almost[] = slim_combo($v); }
    } else {
        foreach (($results['included'] ?? []) as $v) $included[] = slim_combo($v);
        foreach (($results['almostIncluded'] ?? []) as $v) $almost[] = slim_combo($v);
    }
    $hasNext = !empty($json['next']);
    unset($json, $results);
    if (!$hasNext) break;
    if ($page === MAX_PAGES - 1) $partial = true;
}

echo json_encode(['included' => $included, 'almostIncluded' => $almost, 'partial' => $partial]);
