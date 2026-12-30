<?php
/**
 * POST api/compare.php   (application/json)
 *
 * Body: { "decks": [ {"name": "...", "cards": [{"name": "...", "qty": 1, "commander": true}, ...]}, x2 ] }
 *
 * Compares two Commander decks with the Anthropic Messages API and returns a structured
 * summary: what each deck is trying to do, its advantages and disadvantages, the main
 * differences between them, and a few concrete suggestions.
 *
 * Card details (mana cost, type, rarity, price) are filled in from the Scryfall cache so
 * the model sees real card data instead of just a list of names. Oracle text is left out
 * on purpose: the model knows these cards, and it keeps the prompt (and the bill) small.
 *
 * Protected by the same optional passcode and per-IP hourly rate limit as identify.php,
 * because every call costs API credit.
 */
require __DIR__ . '/bootstrap.php';

@set_time_limit(180);

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    fail('POST a JSON body with two decks', 405);
}

$cfg = config();
$apiKey = (string) ($cfg['anthropic']['api_key'] ?? '');
if ($apiKey === '') {
    fail('Deck comparison is not configured on this server (no Anthropic API key in api/config.php).', 503);
}
if (!function_exists('curl_init')) {
    fail('PHP curl extension is missing on this server.', 503);
}

// ---- paid plan (or the shared passcode as a backup); one use per request
$access = claude_gate('compare');

// ---- rate limit
$limit = (int) ($cfg['compare_limit_per_hour'] ?? 10);
if (!rate_limit_allow('compare:' . sha1(client_ip()), $limit, 3600)) {
    fail("Rate limit reached ($limit deck comparisons per hour). Try again later.", 429);
}

// ---- input
$body = read_json_body();
$decks = $body['decks'] ?? null;
if (!is_array($decks) || count($decks) !== 2) {
    fail('Send exactly two decks in "decks"');
}

$MAX_CARDS = 250;
$prepared = [];
$allNames = [];
foreach ($decks as $i => $deck) {
    if (!is_array($deck)) {
        fail('Deck ' . ($i + 1) . ' is not an object');
    }
    $name = trim((string) ($deck['name'] ?? ''));
    if ($name === '') {
        $name = 'Deck ' . ($i + 1);
    }
    $cards = is_array($deck['cards'] ?? null) ? $deck['cards'] : [];
    if (!$cards) {
        fail('Deck "' . $name . '" has no cards');
    }
    if (count($cards) > $MAX_CARDS) {
        fail('Deck "' . $name . '" has more than ' . $MAX_CARDS . ' distinct cards');
    }
    $entries = [];
    foreach ($cards as $c) {
        $cn = trim((string) (is_array($c) ? ($c['name'] ?? '') : $c));
        if ($cn === '') {
            continue;
        }
        $entries[] = [
            'name' => mb_substr($cn, 0, 120),
            'qty' => max(1, min(99, (int) (is_array($c) ? ($c['qty'] ?? 1) : 1))),
            'commander' => is_array($c) && !empty($c['commander']),
        ];
        $allNames[] = $cn;
    }
    if (!$entries) {
        fail('Deck "' . $name . '" has no usable card names');
    }
    $prepared[] = ['name' => mb_substr($name, 0, 80), 'cards' => $entries];
}

// ---- fill in card details from the cache (falls back to Scryfall, then to name only)
$records = [];
try {
    $unique = array_values(array_unique($allNames));
    [$found] = lookup_cards($unique);
    foreach ($found as $i => $card) {
        if (!is_array($card) || !isset($card['name'])) {
            continue;
        }
        $records[name_key($card['name'])] = $card;   // resolved name
        if (isset($unique[$i])) {
            $records[name_key($unique[$i])] = $card; // and the name we asked for
        }
    }
} catch (Throwable $e) {
    error_log('mtg-api compare: card lookup failed: ' . $e->getMessage());
}

/** Render one deck as a compact text block, plus the numbers worth grounding the model with. */
function deck_block(array $deck, array $records): string
{
    $lines = [];
    $commander = null;
    $total = 0;
    $types = [];
    $colors = [];
    $curve = [0, 0, 0, 0, 0, 0, 0, 0]; // 0,1,2,3,4,5,6,7+
    $mvSum = 0.0;
    $mvCount = 0;
    $price = 0.0;

    foreach ($deck['cards'] as $entry) {
        $rec = $records[name_key($entry['name'])] ?? null;
        $qty = $entry['qty'];
        $total += $qty;

        $bits = [];
        if ($rec) {
            if (!empty($rec['mana_cost'])) {
                $bits[] = $rec['mana_cost'];
            }
            if (!empty($rec['type_line'])) {
                $bits[] = $rec['type_line'];
            }
            if (!empty($rec['rarity'])) {
                $bits[] = $rec['rarity'];
            }
            if (isset($rec['price_usd']) && $rec['price_usd'] !== null) {
                $p = (float) $rec['price_usd'];
                $price += $p * $qty;
                $bits[] = '$' . number_format($p, 2);
            }

            $typeLine = strtolower((string) ($rec['type_line'] ?? ''));
            foreach (['land', 'creature', 'planeswalker', 'instant', 'sorcery', 'enchantment', 'artifact', 'battle'] as $t) {
                if (str_contains($typeLine, $t)) {
                    $types[$t] = ($types[$t] ?? 0) + $qty;
                    break;
                }
            }
            foreach ((array) ($rec['color_identity'] ?? []) as $ci) {
                $colors[$ci] = ($colors[$ci] ?? 0) + $qty;
            }
            if (!str_contains($typeLine, 'land') && isset($rec['cmc'])) {
                $mv = (int) round((float) $rec['cmc']);
                $curve[min(7, max(0, $mv))] += $qty;
                $mvSum += (float) $rec['cmc'] * $qty;
                $mvCount += $qty;
            }
        }

        $label = ($qty > 1 ? $qty . 'x ' : '') . $entry['name'];
        if ($bits) {
            $label .= ' (' . implode(', ', $bits) . ')';
        }
        if ($entry['commander']) {
            $commander = $entry['name'];
            $label = 'COMMANDER: ' . $label;
            array_unshift($lines, $label);
        } else {
            $lines[] = $label;
        }
    }

    $stats = [];
    $stats[] = 'total cards: ' . $total;
    if ($commander) {
        $stats[] = 'commander: ' . $commander;
    }
    if ($types) {
        arsort($types);
        $stats[] = 'types: ' . implode(', ', array_map(fn($k, $v) => "$k $v", array_keys($types), $types));
    }
    if ($colors) {
        arsort($colors);
        $stats[] = 'color identity: ' . implode(', ', array_map(fn($k, $v) => "$k $v", array_keys($colors), $colors));
    }
    if ($mvCount > 0) {
        $stats[] = 'average mana value (nonland): ' . number_format($mvSum / $mvCount, 2);
        $labels = ['0', '1', '2', '3', '4', '5', '6', '7+'];
        $parts = [];
        foreach ($curve as $i => $n) {
            if ($n) {
                $parts[] = $labels[$i] . ':' . $n;
            }
        }
        $stats[] = 'mana curve: ' . implode(' ', $parts);
    }
    if ($price > 0) {
        $stats[] = 'approx. market value: $' . number_format($price, 2);
    }

    return "### " . $deck['name'] . "\n" . implode("\n", $stats) . "\n\nDecklist:\n" . implode("\n", $lines);
}

$blockA = deck_block($prepared[0], $records);
$blockB = deck_block($prepared[1], $records);

// ---- Anthropic Messages API (raw HTTP; no Composer on shared hosting)
$model = (string) ($cfg['anthropic']['model'] ?? 'claude-sonnet-5');

$stringArray = ['type' => 'array', 'items' => ['type' => 'string']];
$deckSchema = [
    'type' => 'object',
    'properties' => [
        'name' => ['type' => 'string', 'description' => 'The deck name as given'],
        'identity' => ['type' => 'string', 'description' => 'One sentence: colors, commander and what the deck is trying to do'],
        'strengths' => array_merge($stringArray, ['description' => 'Advantages of this deck, each one sentence']),
        'weaknesses' => array_merge($stringArray, ['description' => 'Disadvantages of this deck, each one sentence']),
        'standout_cards' => array_merge($stringArray, ['description' => 'Up to 5 cards that define this deck and are not in the other']),
    ],
    'required' => ['name', 'identity', 'strengths', 'weaknesses', 'standout_cards'],
    'additionalProperties' => false,
];

$schema = [
    'type' => 'object',
    'properties' => [
        'summary' => ['type' => 'string', 'description' => 'Two or three sentences on how these decks differ overall'],
        'deck_a' => $deckSchema,
        'deck_b' => $deckSchema,
        'key_differences' => [
            'type' => 'array',
            'description' => 'The main differences, one row each: speed, removal, card draw, ramp, mana base, resilience, budget, and so on',
            'items' => [
                'type' => 'object',
                'properties' => [
                    'aspect' => ['type' => 'string', 'description' => 'What is being compared, two or three words'],
                    'deck_a' => ['type' => 'string', 'description' => 'How the first deck handles it'],
                    'deck_b' => ['type' => 'string', 'description' => 'How the second deck handles it'],
                    'edge' => ['type' => 'string', 'enum' => ['a', 'b', 'even'], 'description' => 'Which deck this favours'],
                ],
                'required' => ['aspect', 'deck_a', 'deck_b', 'edge'],
                'additionalProperties' => false,
            ],
        ],
        'verdict' => ['type' => 'string', 'description' => 'Which deck is stronger in a typical pod and why, in two or three sentences. Say so plainly if it depends on the table.'],
        'suggestions' => [
            'type' => 'array',
            'description' => 'Up to 4 concrete changes, each naming real cards',
            'items' => [
                'type' => 'object',
                'properties' => [
                    'deck' => ['type' => 'string', 'enum' => ['a', 'b'], 'description' => 'Which deck the change is for'],
                    'change' => ['type' => 'string', 'description' => 'What to add, cut or swap'],
                    'why' => ['type' => 'string', 'description' => 'What it fixes'],
                ],
                'required' => ['deck', 'change', 'why'],
                'additionalProperties' => false,
            ],
        ],
    ],
    'required' => ['summary', 'deck_a', 'deck_b', 'key_differences', 'verdict', 'suggestions'],
    'additionalProperties' => false,
];

$prompt = "Compare these two Magic: The Gathering Commander (EDH) decks for their owner, who is still learning the format.\n\n"
    . "Deck A:\n" . $blockA . "\n\n"
    . "Deck B:\n" . $blockB . "\n\n"
    . "Guidance:\n"
    . "- Judge them as casual Commander decks unless the lists are clearly competitive.\n"
    . "- Be specific and name cards from the lists. Do not invent cards that are not there.\n"
    . "- Cover speed, interaction and removal, card advantage, ramp and mana base, resilience to board wipes, and how each deck wins.\n"
    . "- Advantages and disadvantages should be real tradeoffs, not generic advice.\n"
    . "- Keep every sentence short and plain. The reader is on a phone.\n"
    . "- \"deck_a\" always means the first deck above and \"deck_b\" the second.";

$body = [
    'model' => $model,
    'max_tokens' => 12000,
    'output_config' => [
        'effort' => 'medium',
        'format' => ['type' => 'json_schema', 'schema' => $schema],
    ],
    'messages' => [[
        'role' => 'user',
        'content' => [['type' => 'text', 'text' => $prompt]],
    ]],
];
$headers = [
    'x-api-key: ' . $apiKey,
    'anthropic-version: 2023-06-01',
];
// Server-side refusal fallbacks are supported on the Opus 5 / Fable / Mythos families.
if (preg_match('/^claude-(opus-5|fable|mythos)/', $model)) {
    $body['fallbacks'] = 'default';
    $headers[] = 'anthropic-beta: server-side-fallback-2026-07-01';
}

[$status, $resp, $err] = http_json('https://api.anthropic.com/v1/messages', $body, $headers, 150);
if ($err === null && $status === 200 && is_array($resp)) {
    claude_record('compare', (string) ($resp['model'] ?? $model), $resp['usage'] ?? null);
}

if ($err !== null) {
    fail('Could not reach the Anthropic API: ' . $err, 502);
}
if ($status !== 200 || !is_array($resp)) {
    $msg = is_array($resp) ? ($resp['error']['message'] ?? "HTTP $status") : "HTTP $status";
    error_log('mtg-api compare: anthropic ' . $status . ' ' . $msg);
    fail('Anthropic API error: ' . $msg, $status === 429 ? 429 : 502);
}
if (($resp['stop_reason'] ?? '') === 'refusal') {
    fail('The model declined to compare these decks.', 422);
}

$text = '';
foreach ($resp['content'] ?? [] as $block) {
    if (($block['type'] ?? '') === 'text') {
        $text .= $block['text'];
    }
}
$parsed = json_decode($text, true);
if (!is_array($parsed) || !isset($parsed['summary'])) {
    if (($resp['stop_reason'] ?? '') === 'max_tokens') {
        fail('The comparison was cut off; try again.', 502);
    }
    fail('Could not read the comparison from the model response.', 502);
}

log_lookup('compare', $prepared[0]['name'] . ' vs ' . $prepared[1]['name'], false);

json_out([
    'ok' => true,
    'comparison' => $parsed,
    'decks' => [$prepared[0]['name'], $prepared[1]['name']],
    'model' => $resp['model'] ?? $model,
    'usage' => [
        'input_tokens' => $resp['usage']['input_tokens'] ?? null,
        'output_tokens' => $resp['usage']['output_tokens'] ?? null,
    ],
]);
