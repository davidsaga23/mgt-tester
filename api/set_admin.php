<?php
require __DIR__ . '/bootstrap.php';

if (!db()) {
    echo json_encode(['ok' => false, 'error' => 'Database not configured']);
    exit;
}
// Reset all admins, then set fenrir23 as the only admin
$pdo = db();
$pdo->exec('UPDATE users SET is_admin = 0');
$st = $pdo->prepare('UPDATE users SET is_admin = 1 WHERE username = ?');
$st->execute(['fenrir23']);

if ($st->rowCount() > 0) {
    echo json_encode(['ok' => true, 'message' => 'fenrir23 is now the only admin']);
} else {
    echo json_encode(['ok' => false, 'message' => 'User fenrir23 not found']);
}
