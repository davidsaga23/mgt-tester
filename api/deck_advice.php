<?php
/**
 * POST api/deck_advice.php   (application/json)
 *
 * Body: { "deck": {"name": "...", "cards": [{"name": "...", "qty": 1, "commander": true}, ...]},
 *         "question": "I lose to flyers, what should I add?",
 *         "budget": 5.0 }          // optional: max USD per added card, null or 0 for no limit
 *
 * Asks Claude for cut-and-add suggestions for one Commander deck, answering the player's own question.
 * Every suggested card is checked against the card database before it is returned: unknown names are
 * dropped, cards outside the commander's colour identity are dropped, cuts must be in the deck, and the
 * real price is attached (so the budget is enforced on real prices, not the model's guess).
 * Which suggestions the player already owns is marked in the browser, which has the inventory.
 *
 * Same passcode and per-IP hourly rate limit as compare.php, because every call costs API credit.
 */
require __DIR__ . '/bootstrap.php';

@set_time_limit(180);

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    fail('POST a JSON body with a deck and a question', 405);
}

$cfg = config();
$apiKey = (string) ($cfg['anthropic']['api_key'] ?? '');
if ($apiKey === '') {
    fail('Deck advice is not configured on this server (no Anthropic API key in api/config.php).', 503);
}
if (!function_exists('curl_init')) {
    fail('PHP curl extension is missing on this server.', 503);
}

// ---- paid plan (or the shared passcode as a backup); one use per request
$access = claude_gate('advice');

$limit = (int) ($cfg['advice_limit_per_hour'] ?? 20);
if (!rate_limit_allow('advice:' . sha1(client_ip()), $limit, 3600)) {
    fail("Rate limit reached ($limit deck questions per hour). Try again later.", 429);
}

// ---- input
$body = read_json_body();
$deck = $body['deck'] ?? null;
if (!is_array($deck) || !is_array($deck['cards'] ?? null) || !$deck['cards']) {
    fail('Send the deck with its cards');
}
$question = trim((string) ($body['question'] ?? ''));
if ($question === '') {
    $question = 'Suggest the best upgrades for this deck.';
}
$question = mb_substr($question, 0, 600);
$budget = isset($body['budget']) && is_numeric($body['budget']) && (float) $body['budget'] > 0 ? round((float) $body['budget'], 2) : null;

$deckName = mb_substr(trim((string) ($deck['name'] ?? '')) ?: 'My deck', 0, 80);
$entries = [];
foreach (array_slice($deck['cards'], 0, 250) as $c) {
    $cn = trim((string) (is_array($c) ? ($c['name'] ?? '') : $c));
    if ($cn === '') {
        continue;
    }
    $entries[] = [
        'name' => mb_substr($cn, 0, 120),
        'qty' => max(1, min(99, (int) (is_array($c) ? ($c['qty'] ?? 1) : 1))),
        'commander' => is_array($c) && !empty($c['commander']),
    ];
}
if (!$entries) {
    fail('The deck has no usable card names');
}

// ---- card details for the deck
$records = [];
try {
    $names = array_values(array_unique(array_map(fn($e) => $e['name'], $entries)));
    [$found] = lookup_cards($names);
    foreach ($found as $i => $card) {
        if (is_array($card) && isset($card['name'])) {
            $records[name_key($card['name'])] = $card;
            if (isset($names[$i])) {
                $records[name_key($names[$i])] = $card;
            }
        }
    }
} catch (Throwable $e) {
    error_log('mtg-api advice: card lookup failed: ' . $e->getMessage());
}

$lines = [];
$commanders = [];
$identity = [];
$types = [];
$total = 0;
$mvSum = 0.0;
$mvCount = 0;
foreach ($entries as $e) {
    $rec = $records[name_key($e['name'])] ?? null;
    $total += $e['qty'];
    $bits = [];
    if ($rec) {
        foreach (['mana_cost', 'type_line'] as $k) {
            if (!empty($rec[$k])) {
                $bits[] = $rec[$k];
            }
        }
        if (isset($rec['price_usd']) && $rec['price_usd'] !== null) {
            $bits[] = '$' . number_format((float) $rec['price_usd'], 2);
        }
        $tl = strtolower((string) ($rec['type_line'] ?? ''));
        foreach (['land', 'creature', 'planeswalker', 'instant', 'sorcery', 'enchantment', 'artifact', 'battle'] as $t) {
            if (str_contains($tl, $t)) {
                $types[$t] = ($types[$t] ?? 0) + $e['qty'];
                break;
            }
        }
        if (!str_contains($tl, 'land') && isset($rec['cmc'])) {
            $mvSum += (float) $rec['cmc'] * $e['qty'];
            $mvCount += $e['qty'];
        }
    }
    $label = ($e['qty'] > 1 ? $e['qty'] . 'x ' : '') . $e['name'] . ($bits ? ' (' . implode(', ', $bits) . ')' : '');
    if ($e['commander']) {
        $commanders[] = $e['name'];
        foreach ((array) ($rec['color_identity'] ?? []) as $ci) {
            $identity[$ci] = true;
        }
        array_unshift($lines, 'COMMANDER: ' . $label);
    } else {
        $lines[] = $label;
    }
}
$identity = array_keys($identity);
$stats = ['total cards: ' . $total];
if ($commanders) {
    $stats[] = 'commander: ' . implode(' + ', $commanders);
    $stats[] = 'color identity: ' . ($identity ? implode('', $identity) : 'colorless');
}
if ($types) {
    arsort($types);
    $stats[] = 'types: ' . implode(', ', array_map(fn($k, $v) => "$k $v", array_keys($types), $types));
}
if ($mvCount) {
    $stats[] = 'average mana value (nonland): ' . number_format($mvSum / $mvCount, 2);
}

// ---- ask Claude
$model = (string) ($cfg['anthropic']['model'] ?? 'claude-sonnet-5');
$schema = [
    'type' => 'object',
    'properties' => [
        'answer' => ['type' => 'string', 'description' => 'A direct answer to the question in two to four short sentences'],
        'suggestions' => [
            'type' => 'array',
            'description' => 'Up to 8 concrete changes, best first',
            'items' => [
                'type' => 'object',
                'properties' => [
                    'add' => ['type' => 'string', 'description' => 'Exact English name of a real Magic card to add'],
                    'cut' => ['type' => 'string', 'description' => 'Exact name of a card currently in the deck to take out for it, or an empty string if nothing needs to go'],
                    'why' => ['type' => 'string', 'description' => 'One short sentence: what the added card does for this deck and question'],
                    'role' => ['type' => 'string', 'enum' => ['ramp', 'draw', 'removal', 'wipe', 'protection', 'threat', 'synergy', 'land', 'interaction', 'other']],
                ],
                'required' => ['add', 'cut', 'why', 'role'],
                'additionalProperties' => false,
            ],
        ],
    ],
    'required' => ['answer', 'suggestions'],
    'additionalProperties' => false,
];

$prompt = "You are helping a player improve their Magic: The Gathering Commander (EDH) deck. They are still learning the format.\n\n"
    . "### $deckName\n" . implode("\n", $stats) . "\n\nDecklist:\n" . implode("\n", $lines) . "\n\n"
    . "Their question: \"" . str_replace('"', "'", $question) . "\"\n\n"
    . "Guidance:\n"
    . "- Answer their question first, then give the changes that best address it.\n"
    . "- Suggest the strongest cards that fit. Do not hold back for power level.\n"
    . ($identity ? '- Every added card must be legal in Commander and inside the color identity ' . implode('', $identity) . ".\n" : "- Every added card must be legal in Commander.\n")
    . "- Never suggest a card already in the deck. Use exact card names.\n"
    . "- The deck should stay at 100 cards: pair each add with a cut from the deck (its weakest or least relevant card for this plan), unless the deck has fewer than 100 cards.\n"
    . ($budget ? "- Budget: each added card should cost about \$" . number_format($budget, 2) . " or less.\n" : '')
    . "- Keep every sentence short and plain. The reader is on a phone.";

$req = [
    'model' => $model,
    'max_tokens' => 6000,
    'output_config' => [
        'effort' => 'medium',
        'format' => ['type' => 'json_schema', 'schema' => $schema],
    ],
    'messages' => [['role' => 'user', 'content' => [['type' => 'text', 'text' => $prompt]]]],
];
$headers = ['x-api-key: ' . $apiKey, 'anthropic-version: 2023-06-01'];
if (preg_match('/^claude-(opus-5|fable|mythos)/', $model)) {
    $req['fallbacks'] = 'default';
    $headers[] = 'anthropic-beta: server-side-fallback-2026-07-01';
}

[$status, $resp, $err] = http_json('https://api.anthropic.com/v1/messages', $req, $headers, 150);
if ($err === null && $status === 200 && is_array($resp)) {
    claude_record('advice', (string) ($resp['model'] ?? $model), $resp['usage'] ?? null);
}
if ($err !== null) {
    fail('Could not reach the Anthropic API: ' . $err, 502);
}
if ($status !== 200 || !is_array($resp)) {
    $msg = is_array($resp) ? ($resp['error']['message'] ?? "HTTP $status") : "HTTP $status";
    error_log('mtg-api advice: anthropic ' . $status . ' ' . $msg);
    fail('Anthropic API error: ' . $msg, $status === 429 ? 429 : 502);
}
if (($resp['stop_reason'] ?? '') === 'refusal') {
    fail('The model declined to answer this question.', 422);
}
$text = '';
foreach ($resp['content'] ?? [] as $block) {
    if (($block['type'] ?? '') === 'text') {
        $text .= $block['text'];
    }
}
$parsed = json_decode($text, true);
if (!is_array($parsed) || !isset($parsed['answer'])) {
    fail('Could not read the advice from the model response. Try again.', 502);
}

// ---- check every suggestion against real card data
$inDeck = [];
foreach ($entries as $e) {
    $inDeck[name_key($e['name'])] = $e['name'];
}
$sugs = array_slice(is_array($parsed['suggestions'] ?? null) ? $parsed['suggestions'] : [], 0, 8);
$addNames = array_values(array_filter(array_map(fn($s) => trim((string) ($s['add'] ?? '')), $sugs)));
$addRecs = [];
try {
    if ($addNames) {
        [$found] = lookup_cards($addNames);
        foreach ($found as $i => $card) {
            if (is_array($card) && isset($card['name']) && isset($addNames[$i])) {
                $addRecs[name_key($addNames[$i])] = $card;
            }
        }
    }
} catch (Throwable $e) {
    error_log('mtg-api advice: suggestion lookup failed: ' . $e->getMessage());
}

$out = [];
$dropped = [];
$seen = [];
foreach ($sugs as $s) {
    $add = trim((string) ($s['add'] ?? ''));
    $rec = $addRecs[name_key($add)] ?? null;
    if (!$rec) {
        $dropped[] = $add . ' (not found)';
        continue;
    }
    $name = $rec['name'];
    if (isset($inDeck[name_key($name)]) || isset($seen[name_key($name)])) {
        continue;
    }
    if ($identity || $commanders) {
        $ci = (array) ($rec['color_identity'] ?? []);
        if (array_diff($ci, $identity)) {
            $dropped[] = $name . ' (outside your colors)';
            continue;
        }
    }
    $legal = $rec['legal_commander'] ?? ($rec['legalities']['commander'] ?? null);
    if ($legal !== null && $legal !== 'legal') {
        $dropped[] = $name . ' (not legal in Commander)';
        continue;
    }
    $seen[name_key($name)] = true;
    $cut = trim((string) ($s['cut'] ?? ''));
    $cutName = $cut !== '' ? ($inDeck[name_key($cut)] ?? null) : null;
    if ($cutName !== null && in_array($cutName, $commanders, true)) {
        $cutName = null;
    }
    $price = isset($rec['price_usd']) && $rec['price_usd'] !== null ? (float) $rec['price_usd'] : null;
    $out[] = [
        'add' => $name,
        'cut' => $cutName,
        'why' => mb_substr((string) ($s['why'] ?? ''), 0, 300),
        'role' => (string) ($s['role'] ?? 'other'),
        'type_line' => (string) ($rec['type_line'] ?? ''),
        'mana_cost' => (string) ($rec['mana_cost'] ?? ''),
        'price' => $price,
        'over_budget' => $budget !== null && $price !== null && $price > $budget,
    ];
}

log_lookup('advice', $deckName . ': ' . mb_substr($question, 0, 80), false);

json_out([
    'ok' => true,
    'answer' => (string) $parsed['answer'],
    'suggestions' => $out,
    'dropped' => $dropped,
    'budget' => $budget,
    'model' => $resp['model'] ?? $model,
]);
