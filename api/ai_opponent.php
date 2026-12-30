<?php
/**
 * Smart opponent: Claude picks the AI's move from a list of LEGAL options that the game engine sends.
 * The engine stays the referee: anything not in the list is ignored by the app and the classic AI decides instead.
 *
 *   POST api/ai_opponent.php  {level: "smart"|"smart_plus", kind: "main"|"attack"|"block", state: {...}, options: [...]}
 *     -> {ok, choice, ids, pairs, why}
 *
 * Signed-in users with the paid plan (or the shared passcode). A game counts once against its monthly allowance
 * (Smart and Smart+ each have their own); a daily per-decision cap stays as a safety net. Smart+ asks the stronger
 * model only for blocks, attacks with several possible attackers and the first choice of a main phase, and the small
 * model for the rest.
 * Uses the same Anthropic key as the deck comparison (config 'anthropic' => ['api_key' => ...]).
 */
require __DIR__ . '/bootstrap.php';

const OPP_MODELS = ['smart' => 'claude-haiku-5-5', 'smart_plus' => 'claude-sonnet-5-6'];
const OPP_DAILY = 600;          // decisions per user per day (about 10 games)
const OPP_DAILY_ADMIN = 3000;

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    fail('Use POST', 405);
}
$user = require_user();
$cfg = config();
$apiKey = trim((string) ($cfg['anthropic']['api_key'] ?? ''));
if ($apiKey === '') {
    fail('The Smart opponent needs an Anthropic API key on the server.', 503);
}
$cap = is_admin((int) $user['id']) ? OPP_DAILY_ADMIN : OPP_DAILY;
if (!rate_limit_allow('ai_opp:' . $user['id'], $cap, 86400)) {
    fail('Daily limit for the Smart opponent reached. The classic AI will play the rest of today.', 429);
}

$in = read_json_body();
$level = (string) ($in['level'] ?? 'smart') === 'smart_plus' ? 'smart_plus' : 'smart';
$kind = (string) ($in['kind'] ?? '');
if (!in_array($kind, ['main', 'attack', 'block'], true)) {
    fail('Unknown decision kind');
}
$state = $in['state'] ?? null;
$options = $in['options'] ?? null;
if (!is_array($state) || !is_array($options)) {
    fail('Missing state or options');
}

// Paid plan (or the shared passcode): a game counts once against its own monthly allowance (60 Smart, 40 Smart+ by default).
// When the Smart+ games are used up, the game carries on as a Smart game instead of stopping.
$gameKey = preg_replace('/[^A-Za-z0-9_.:-]/', '', (string) ($in['game'] ?? ''));
$gameKey = $gameKey !== '' ? $gameKey : gmdate('Y-m-d-H');
$downgraded = false;
$gate = claude_gate_try($level, $level . ':' . $gameKey);
if (!isset($gate['how']) && $level === 'smart_plus' && ($gate['extra']['code'] ?? '') === 'monthly_cap') {
    $level = 'smart';
    $downgraded = true;
    $gate = claude_gate_try('smart', 'smart:' . $gameKey);
}
if (!isset($gate['how'])) {
    fail($gate['error'], $gate['status'], $gate['extra']);
}

// Which model decides. Smart: always the small, fast one. Smart+: the stronger model for the moves that shape the game
// (every block, attacks with two or more possible attackers, and the first choice of a main phase when there are two or
// more spells to choose from); the small one for the rest of the phase and for one-creature attacks.
$realChoices = count(array_filter($options, fn($o) => is_array($o) && ($o['id'] ?? '') !== 'pass'));
$strong = $level === 'smart_plus' && ($kind === 'block'
    || ($kind === 'attack' && $realChoices >= 2)
    || ($kind === 'main' && $realChoices >= 2 && !empty($in['first'])));
$model = $strong ? OPP_MODELS['smart_plus'] : OPP_MODELS['smart'];
$payload = json_encode(['decision' => $kind, 'state' => $state, 'options' => $options], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
if (strlen($payload) > 60000) {
    fail('Board too large to send', 413);
}

$system = <<<TXT
You are an expert Magic: The Gathering Commander player piloting the "AI" side in a 1v1 Commander game (40 life, 21 commander damage).
A rules engine runs the game. You only choose among the options it gives you; it applies the rules.

Decisions:
- "main": choose ONE option id to do next (cast a spell, activate an ability), or "pass" to stop doing things this phase. Consider mana efficiency, the board, holding up removal, and not overextending into a board wipe. Return the id in "choice".
- "attack": choose which of the listed creatures attack the opponent. Return their ids in "ids" (empty list = no attack). Weigh the opponent's untapped blockers, lethal damage, deathtouch, first strike, trample, and keeping blockers back if the opponent can swing back hard.
- "block": the opponent is attacking. Return blocking assignments in "pairs" as {blocker, attacker} ids. Each blocker blocks at most one attacker; menace attackers need two or more blockers. Block to survive, to make good trades, and avoid chump blocks unless the damage would be lethal or very dangerous.

Card texts are Oracle texts. "you" in the state means the AI side. Be concise: "why" is one short sentence in plain English that a learning player can understand, no jargon beyond normal Magic terms.
Fill every field: use "" for choice, [] for ids or pairs when not used.
TXT;

$schema = [
    'type' => 'object',
    'properties' => [
        'choice' => ['type' => 'string'],
        'ids' => ['type' => 'array', 'items' => ['type' => 'string']],
        'pairs' => ['type' => 'array', 'items' => [
            'type' => 'object',
            'properties' => ['blocker' => ['type' => 'string'], 'attacker' => ['type' => 'string']],
            'required' => ['blocker', 'attacker'],
            'additionalProperties' => false,
        ]],
        'why' => ['type' => 'string'],
    ],
    'required' => ['choice', 'ids', 'pairs', 'why'],
    'additionalProperties' => false,
];

$base = [
    'model' => $model,
    'max_tokens' => 600,
    // The instructions are the same every call: cache them so repeated decisions cost less.
    'system' => [['type' => 'text', 'text' => $system, 'cache_control' => ['type' => 'ephemeral']]],
    'messages' => [[
        'role' => 'user',
        'content' => [['type' => 'text', 'text' => $payload]],
    ]],
];
$headers = ['x-api-key: ' . $apiKey, 'anthropic-version: 2023-06-01'];
$apiUrl = rtrim((string) ($cfg['anthropic']['api_base'] ?? 'https://api.anthropic.com'), '/') . '/v1/messages';   // api_base: tests only

// First try structured JSON output; if the model rejects that option, ask for JSON in plain text instead.
$body = $base + ['output_config' => ['format' => ['type' => 'json_schema', 'schema' => $schema]]];
[$status, $resp, $err] = http_json($apiUrl, $body, $headers, 25);
if ($err === null && $status === 400) {
    $body = $base;
    $body['messages'][0]['content'][0]['text'] .= "\n\nReply with only a JSON object with keys choice, ids, pairs, why.";
    [$status, $resp, $err] = http_json($apiUrl, $body, $headers, 25);
}
if ($err === null && $status === 200 && is_array($resp)) {
    claude_record($level, (string) ($resp['model'] ?? $model), $resp['usage'] ?? null);
}
if ($err !== null) {
    fail('Could not reach the Anthropic API: ' . $err, 502);
}
if ($status !== 200 || !is_array($resp)) {
    $msg = is_array($resp) ? ($resp['error']['message'] ?? "HTTP $status") : "HTTP $status";
    error_log('mtg-api ai_opponent: anthropic ' . $status . ' ' . $msg);
    fail('Anthropic API error: ' . $msg, $status === 429 ? 429 : 502);
}

$text = '';
foreach ($resp['content'] ?? [] as $block) {
    if (($block['type'] ?? '') === 'text') {
        $text .= $block['text'];
    }
}
if (!preg_match('/\{.*\}/s', $text, $mm)) {
    fail('No decision in the model response', 502);
}
$d = json_decode($mm[0], true);
if (!is_array($d)) {
    fail('Unreadable decision', 502);
}

json_out([
    'ok' => true,
    'choice' => (string) ($d['choice'] ?? ''),
    'ids' => array_values(array_map('strval', is_array($d['ids'] ?? null) ? $d['ids'] : [])),
    'pairs' => array_values(array_filter(is_array($d['pairs'] ?? null) ? $d['pairs'] : [], 'is_array')),
    'why' => mb_substr((string) ($d['why'] ?? ''), 0, 240),
    'model' => $model,
    'downgraded' => $downgraded,
]);
