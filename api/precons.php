<?php
/**
 * Commander precon decklists, proxied from MTGJSON and cached in MySQL.
 *   GET api/precons.php?list=1            -> {ok, decks: [{code, fileName, name, releaseDate}]}  (Commander Decks only)
 *   GET api/precons.php?deck=FileName     -> {ok, deck: {name, code, releaseDate, cards: [{name, qty, type, isCommander?}]}}
 * Works without a database (then every call goes to MTGJSON).
 */
require __DIR__ . '/bootstrap.php';

const MTGJSON = 'https://mtgjson.com/api/v5';

function precon_cached(string $key, int $ttlSeconds, callable $fetch)
{
    $pdo = db();
    $qk = sha1('precons:' . $key);
    if ($pdo) {
        $st = $pdo->prepare('SELECT results, fetched_at FROM search_cache WHERE query_key = ?');
        $st->execute([$qk]);
        $row = $st->fetch();
        if ($row && strtotime($row['fetched_at']) > time() - $ttlSeconds) {
            $data = json_decode($row['results'], true);
            if ($data !== null) {
                return $data;
            }
        }
    }
    $data = $fetch();
    if ($pdo && $data !== null) {
        $st = $pdo->prepare('INSERT INTO search_cache (query_key, query, results, fetched_at, hits) VALUES (?, ?, ?, NOW(), 0)
            ON DUPLICATE KEY UPDATE results = VALUES(results), fetched_at = NOW()');
        $st->execute([$qk, 'precons:' . mb_substr($key, 0, 480), json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES)]);
    }
    return $data;
}

if (isset($_GET['list'])) {
    $decks = precon_cached('list', 7 * 86400, function () {
        [$status, $json] = http_json(MTGJSON . '/DeckList.json', null, [], 40);
        if ($status !== 200 || !is_array($json) || !isset($json['data'])) {
            return null;
        }
        $out = [];
        foreach ($json['data'] as $d) {
            if (($d['type'] ?? '') !== 'Commander Deck') {
                continue;
            }
            $out[] = [
                'code' => $d['code'] ?? '',
                'fileName' => $d['fileName'] ?? '',
                'name' => $d['name'] ?? '',
                'releaseDate' => $d['releaseDate'] ?? '',
            ];
        }
        usort($out, fn($a, $b) => strcmp($b['releaseDate'], $a['releaseDate']) ?: strcmp($a['name'], $b['name']));
        return $out;
    });
    if ($decks === null) {
        fail('Could not load the precon list from MTGJSON right now', 502);
    }
    json_out(['ok' => true, 'decks' => $decks, 'count' => count($decks)]);
}

if (isset($_GET['deck'])) {
    $file = (string) $_GET['deck'];
    if (!preg_match('/^[A-Za-z0-9_\-]{1,80}$/', $file)) {
        fail('Invalid deck file name');
    }
    $deck = precon_cached('deck:' . $file, 30 * 86400, function () use ($file) {
        [$status, $json] = http_json(MTGJSON . '/decks/' . rawurlencode($file) . '.json', null, [], 40);
        if ($status !== 200 || !is_array($json) || !isset($json['data'])) {
            return null;
        }
        $d = $json['data'];
        $cards = [];
        foreach (($d['commander'] ?? []) as $c) {
            $cards[] = ['name' => $c['name'], 'qty' => max(1, (int) ($c['count'] ?? 1)), 'type' => $c['type'] ?? '', 'isCommander' => true];
        }
        foreach (($d['mainBoard'] ?? []) as $c) {
            $cards[] = ['name' => $c['name'], 'qty' => max(1, (int) ($c['count'] ?? 1)), 'type' => $c['type'] ?? ''];
        }
        return [
            'name' => $d['name'] ?? $file,
            'code' => $d['code'] ?? '',
            'releaseDate' => $d['releaseDate'] ?? '',
            'cards' => $cards,
        ];
    });
    if ($deck === null) {
        fail('No precon with that name', 404);
    }
    json_out(['ok' => true, 'deck' => $deck]);
}

fail('Use ?list=1 or ?deck=FileName');
