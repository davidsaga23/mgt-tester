<?php
/**
 * "Ask Claude why" in Rewind and Learning mode: Claude explains one step of an AI match to a new or mid-level player.
 *
 *   POST api/explain.php  {game, step, before: [log lines], after: [log lines], board, cards: [{name, text}]}
 *     -> {ok, answer}
 *
 * Paid plan (or the shared passcode), through claude_gate(): all questions about one game count as one use.
 * A daily cap per user stays as a safety net. Uses the server's Anthropic key (config 'anthropic' => ['api_key' => ...]);
 * config 'anthropic' => ['api_base' => ...] points tests at a stand-in.
 */
require __DIR__ . '/bootstrap.php';

const EXPLAIN_MODEL = 'claude-sonnet-5-6';
const EXPLAIN_DAILY = 80;

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    fail('Use POST', 405);
}
$user = require_user();
$cfg = config();
$apiKey = trim((string) ($cfg['anthropic']['api_key'] ?? ''));
if ($apiKey === '') {
    fail('Ask Claude needs an Anthropic API key on the server.', 503);
}
if (!rate_limit_allow('explain:' . $user['id'], EXPLAIN_DAILY, 86400)) {
    fail('Daily limit for Ask Claude in matches reached. Try again tomorrow.', 429);
}
$in = read_json_body();
$gameKey = preg_replace('/[^A-Za-z0-9_.:-]/', '', (string) ($in['game'] ?? ''));
claude_gate('explain', 'explain:' . ($gameKey !== '' ? $gameKey : gmdate('Y-m-d-H')));

$clean = function ($v, int $max): string {
    return mb_substr(trim(preg_replace('/<[^>]+>/', '', (string) $v)), 0, $max);
};
$step = $clean($in['step'] ?? '', 400);
if ($step === '') {
    fail('Which step should Claude explain?');
}
$lines = function ($a, int $n) use ($clean): array {
    $out = [];
    foreach (array_slice(is_array($a) ? $a : [], -$n) as $l) {
        $l = $clean($l, 300);
        if ($l !== '') {
            $out[] = $l;
        }
    }
    return $out;
};
$cards = [];
foreach (array_slice(is_array($in['cards'] ?? null) ? $in['cards'] : [], 0, 4) as $c) {
    if (is_array($c) && trim((string) ($c['name'] ?? '')) !== '') {
        $cards[] = $clean($c['name'], 150) . "\n" . $clean($c['text'] ?? '', 1200);
    }
}
$payload = "Earlier in the log:\n" . implode("\n", $lines($in['before'] ?? [], 25))
    . "\n\nTHE STEP TO EXPLAIN:\n" . $step
    . "\n\nRight after:\n" . implode("\n", $lines($in['after'] ?? [], 4))
    . "\n\nBoard at that moment:\n" . $clean($in['board'] ?? '', 4000)
    . ($cards ? "\n\nCards involved:\n" . implode("\n\n", $cards) : '');

$system = <<<TXT
You explain Magic: The Gathering games to new and mid-level players inside a practice app. The format is Commander,
one player against one AI opponent, 40 starting life, 21 combat damage from a single commander also loses the game.
The app's rules engine ran the game; the log shows what happened. Explain THE STEP TO EXPLAIN:
what happened, which rule made it happen (in plain words; give the Comprehensive Rules number only when you are sure),
and, when a player chose it, why it may have been a good or a weak play. If the step looks like a rules mistake by the app,
say so plainly and say what should have happened. Write 3 to 6 short sentences in plain, friendly words, explain any game
term you use, and do not use dashes as punctuation.
TXT;
$body = [
    'model' => EXPLAIN_MODEL,
    'max_tokens' => 500,
    'system' => [['type' => 'text', 'text' => $system, 'cache_control' => ['type' => 'ephemeral']]],
    'messages' => [['role' => 'user', 'content' => [['type' => 'text', 'text' => $payload]]]],
];
$base = rtrim((string) ($cfg['anthropic']['api_base'] ?? 'https://api.anthropic.com'), '/');
[$status, $resp, $err] = http_json($base . '/v1/messages', $body, ['x-api-key: ' . $apiKey, 'anthropic-version: 2023-06-01'], 30);
if ($err === null && $status === 200 && is_array($resp)) {
    claude_record('explain', (string) ($resp['model'] ?? EXPLAIN_MODEL), $resp['usage'] ?? null);
}
if ($err !== null) {
    fail('Could not reach the Anthropic API: ' . $err, 502);
}
if ($status !== 200 || !is_array($resp)) {
    $msg = is_array($resp) ? ($resp['error']['message'] ?? "HTTP $status") : "HTTP $status";
    error_log('mtg-api explain: anthropic ' . $status . ' ' . $msg);
    fail('Anthropic API error: ' . $msg, $status === 429 ? 429 : 502);
}
$text = '';
foreach ($resp['content'] ?? [] as $block) {
    if (($block['type'] ?? '') === 'text') {
        $text .= $block['text'];
    }
}
$text = trim($text);
if ($text === '') {
    fail('No answer from Claude', 502);
}
json_out(['ok' => true, 'answer' => mb_substr($text, 0, 2000)]);
