<?php
/**
 * POST api/identify.php  (multipart/form-data, field "image")
 *
 * Identifies the Magic card(s) in a photo with the Anthropic Messages API (vision +
 * structured JSON output), then resolves each guessed name against Scryfall through
 * the cache. Response: { ok, candidates: [{name, confidence, set_hint, resolved}], cards: [...] }
 *
 * Part of the Claude plan (claude_gate('photo'): counted per lookup, or the shared passcode), plus a
 * per-IP hourly rate limit, because every call costs API credit.
 */
require __DIR__ . '/bootstrap.php';

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    fail('POST an image as multipart field "image"', 405);
}

$cfg = config();
$apiKey = (string) ($cfg['anthropic']['api_key'] ?? '');
if ($apiKey === '') {
    fail('Photo lookup is not configured on this server (no Anthropic API key in api/config.php).', 503);
}
if (!function_exists('curl_init')) {
    fail('PHP curl extension is missing on this server.', 503);
}

// ---- who may use it: the Claude plan (or the shared passcode); the free plan has no Claude features
// (checked and counted just before calling Claude, so a bad upload doesn't use up a lookup)

// ---- rate limit
$limit = (int) ($cfg['identify_limit_per_hour'] ?? 60);
if (!rate_limit_allow('identify:' . sha1(client_ip()), $limit, 3600)) {
    fail("Rate limit reached ($limit photo lookups per hour). Try again later.", 429);
}

// ---- image
$file = $_FILES['image'] ?? null;
if (!$file || ($file['error'] ?? UPLOAD_ERR_NO_FILE) !== UPLOAD_ERR_OK) {
    $code = $file['error'] ?? UPLOAD_ERR_NO_FILE;
    fail($code === UPLOAD_ERR_INI_SIZE || $code === UPLOAD_ERR_FORM_SIZE ? 'Image is too large for this server' : 'No image uploaded');
}
if (($file['size'] ?? 0) > 8 * 1024 * 1024) {
    fail('Image must be under 8 MB');
}
$bytes = file_get_contents($file['tmp_name']);
if ($bytes === false || $bytes === '') {
    fail('Could not read the uploaded image');
}
$mime = function_exists('finfo_open')
    ? (string) finfo_buffer(finfo_open(FILEINFO_MIME_TYPE), $bytes)
    : (string) ($file['type'] ?? '');
$allowed = ['image/jpeg', 'image/png', 'image/webp', 'image/gif'];
if (!in_array($mime, $allowed, true)) {
    fail('Unsupported image type: ' . $mime . '. Use JPEG, PNG, WebP or GIF.');
}

// The app already downsizes client-side; if a big original still arrives and GD exists, shrink it.
if (strlen($bytes) > 3 * 1024 * 1024 && function_exists('imagecreatefromstring')) {
    $img = @imagecreatefromstring($bytes);
    if ($img) {
        $w = imagesx($img);
        $h = imagesy($img);
        $scale = min(1, 1568 / max($w, $h));
        if ($scale < 1) {
            $resized = imagescale($img, (int) round($w * $scale), (int) round($h * $scale));
            if ($resized) {
                $img = $resized;
            }
        }
        ob_start();
        imagejpeg($img, null, 85);
        $bytes = (string) ob_get_clean();
        $mime = 'image/jpeg';
        imagedestroy($img);
    }
}
if (strlen($bytes) > 5 * 1024 * 1024) {
    fail('Image is too large after processing; try a smaller photo');
}

// ---- Anthropic Messages API (raw HTTP; no Composer on shared hosting)
$model = (string) ($cfg['anthropic']['model'] ?? 'claude-sonnet-5');

$schema = [
    'type' => 'object',
    'properties' => [
        'cards' => [
            'type' => 'array',
            'items' => [
                'type' => 'object',
                'properties' => [
                    'name' => ['type' => 'string', 'description' => 'Exact official English card name'],
                    'confidence' => ['type' => 'string', 'enum' => ['high', 'medium', 'low']],
                    'set_hint' => ['anyOf' => [['type' => 'string'], ['type' => 'null']], 'description' => 'Set name or code if visible, else null'],
                ],
                'required' => ['name', 'confidence', 'set_hint'],
                'additionalProperties' => false,
            ],
        ],
    ],
    'required' => ['cards'],
    'additionalProperties' => false,
];

$prompt = "This photo shows one or more Magic: The Gathering cards. Identify each distinct card you can see.\n"
    . "Rules:\n"
    . "- Use the exact official English card name as printed. For double-faced or split cards give the front face name only.\n"
    . "- If a card is printed in another language, give its English name.\n"
    . "- List each distinct card once, most prominent first; a photo may show a grid of up to 9 or more cards. Skip tokens, sleeves and playmats.\n"
    . "- If you can't read a card clearly, still give your best guess with confidence \"low\".\n"
    . "- If there is no Magic card in the photo, return an empty list.";

$body = [
    'model' => $model,
    'max_tokens' => 1024,
    'output_config' => [
        'effort' => 'low',
        'format' => ['type' => 'json_schema', 'schema' => $schema],
    ],
    'messages' => [[
        'role' => 'user',
        'content' => [
            ['type' => 'image', 'source' => ['type' => 'base64', 'media_type' => $mime, 'data' => base64_encode($bytes)]],
            ['type' => 'text', 'text' => $prompt],
        ],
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

claude_gate('photo');
$apiUrl = rtrim((string) ($cfg['anthropic']['api_base'] ?? 'https://api.anthropic.com'), '/') . '/v1/messages';   // api_base: tests only
[$status, $resp, $err] = http_json($apiUrl, $body, $headers, 60);
if ($err === null && $status === 200 && is_array($resp)) {
    claude_record('photo', (string) ($resp['model'] ?? $model), $resp['usage'] ?? null);
}

if ($err !== null) {
    fail('Could not reach the Anthropic API: ' . $err, 502);
}
if ($status !== 200 || !is_array($resp)) {
    $msg = is_array($resp) ? ($resp['error']['message'] ?? "HTTP $status") : "HTTP $status";
    error_log('mtg-api identify: anthropic ' . $status . ' ' . $msg);
    fail('Anthropic API error: ' . $msg, $status === 429 ? 429 : 502);
}
if (($resp['stop_reason'] ?? '') === 'refusal') {
    fail('The model declined to analyze this image.', 422);
}

$text = '';
foreach ($resp['content'] ?? [] as $block) {
    if (($block['type'] ?? '') === 'text') {
        $text .= $block['text'];
    }
}
$parsed = json_decode($text, true);
$candidates = is_array($parsed) && isset($parsed['cards']) && is_array($parsed['cards']) ? $parsed['cards'] : [];
if (($resp['stop_reason'] ?? '') === 'max_tokens' && !$candidates) {
    fail('The model response was cut off; try again.', 502);
}

// ---- resolve guesses against Scryfall (through the cache)
$cards = [];
$seen = [];
$out = [];
foreach (array_slice($candidates, 0, 12) as $cand) {
    $name = trim((string) ($cand['name'] ?? ''));
    if ($name === '') {
        continue;
    }
    [$card] = lookup_card($name, false);
    if (!$card) {
        [$card] = lookup_card($name, true);
    }
    $entry = [
        'name' => $name,
        'confidence' => $cand['confidence'] ?? 'low',
        'set_hint' => $cand['set_hint'] ?? null,
        'resolved' => $card['name'] ?? null,
    ];
    $out[] = $entry;
    if ($card && !isset($seen[name_key($card['name'])])) {
        $seen[name_key($card['name'])] = true;
        $cards[] = $card;
    }
}

log_lookup('photo', implode(', ', array_map(fn($c) => $c['name'], $out)) ?: '(none)', false);

json_out([
    'ok' => true,
    'candidates' => $out,
    'cards' => $cards,
    'model' => $resp['model'] ?? $model,
    'usage' => [
        'input_tokens' => $resp['usage']['input_tokens'] ?? null,
        'output_tokens' => $resp['usage']['output_tokens'] ?? null,
    ],
]);
