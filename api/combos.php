<?php
/**
 * Proxy for Commander Spellbook /find-my-combos endpoint.
 * Avoids CORS issues by making the request server-side.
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

$input = file_get_contents('php://input');
$data = json_decode($input, true);

if (!$data || !isset($data['commanders']) || !isset($data['main'])) {
    http_response_code(400);
    echo json_encode(['error' => 'Missing commanders or main']);
    exit;
}

// Build the request to Commander Spellbook
$csb_url = 'https://backend.commanderspellbook.com/find-my-combos';

// The API expects commanders as CardInDeckRequest[] and main as CardInDeckRequest[]
$body = json_encode([
    'commanders' => array_map(function($name) {
        return ['card' => $name, 'quantity' => 1];
    }, $data['commanders']),
    'main' => $data['main']  // already in {card, quantity} format from frontend
]);

$ch = curl_init($csb_url);
curl_setopt_array($ch, [
    CURLOPT_POST           => true,
    CURLOPT_POSTFIELDS     => $body,
    CURLOPT_RETURNTRANSFER => true,
    CURLOPT_TIMEOUT        => 30,
    CURLOPT_HTTPHEADER     => [
        'Content-Type: application/json',
        'Accept: application/json',
        'User-Agent: MTGCommanderKB/1.0 (+https://mtg.davidsaga.com)'
    ],
    CURLOPT_FOLLOWLOCATION => true,
    CURLOPT_MAXREDIRS      => 3
]);

$response = curl_exec($ch);
$httpCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
$error    = curl_error($ch);
curl_close($ch);

if ($response === false || $error) {
    http_response_code(502);
    echo json_encode(['error' => 'Failed to reach Commander Spellbook: ' . $error]);
    exit;
}

if ($httpCode >= 400) {
    http_response_code($httpCode);
    echo json_encode(['error' => "Commander Spellbook returned HTTP $httpCode", 'detail' => $response]);
    exit;
}

// Parse and normalize the response
$json = json_decode($response, true);
if ($json === null) {
    http_response_code(502);
    echo json_encode(['error' => 'Invalid JSON from Commander Spellbook']);
    exit;
}

// The API returns a paginated response. The results array contains combo variants.
// Each variant has an "included" boolean field:
//   included=true  -> all cards in the combo are in your deck
//   included=false -> almost included (missing 1-2 cards)
// We split them into two arrays for the frontend.
$results = $json['results'] ?? $json;

// If results is a flat list of variants, split by included field
if (isset($results[0]) && isset($results[0]['uses'])) {
    $included = [];
    $almostIncluded = [];
    foreach ($results as $v) {
        if (!empty($v['included'])) {
            $included[] = $v;
        } else {
            $almostIncluded[] = $v;
        }
    }
    echo json_encode(['included' => $included, 'almostIncluded' => $almostIncluded]);
    exit;
}

// If the API already splits them, pass through
if (isset($json['included']) || isset($json['almostIncluded'])) {
    echo json_encode([
        'included' => $json['included'] ?? [],
        'almostIncluded' => $json['almostIncluded'] ?? []
    ]);
    exit;
}

// If results has included/almostIncluded nested
if (isset($results['included']) || isset($results['almostIncluded'])) {
    echo json_encode([
        'included' => $results['included'] ?? [],
        'almostIncluded' => $results['almostIncluded'] ?? []
    ]);
    exit;
}

// Fallback: pass through raw
echo $response;
