<?php
/**
 * Profiles.
 *   GET  api/auth.php?action=invite&t=…                                    -> {ok, invite}
 *   POST api/auth.php?action=register  {username, password, display_name, invite} -> {ok, token, user}
 *   POST api/auth.php?action=login     {username, password}                -> {ok, token, user}
 *   POST api/auth.php?action=logout                                        -> {ok}
 *   GET  api/auth.php?action=me                                            -> {ok, user}
 * The token goes in the X-Auth-Token header on every later request.
 */
require __DIR__ . '/bootstrap.php';

if (!db()) {
    fail('Profiles need the server database; it is not configured.', 503);
}
$pdo = db();
$action = (string) ($_GET['action'] ?? '');
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';

if ($action === 'invite') {
    $inv = find_invite((string) ($_GET['t'] ?? ''));
    json_out(['ok' => true, 'invite' => [
        'name_hint' => $inv['name_hint'],
        'expires_at' => $inv['expires_at'],
    ]]);
}

if ($action === 'me') {
    $u = current_user();
    if (!$u) {
        fail('Not signed in', 401);
    }
    json_out(['ok' => true, 'user' => public_user($u)]);
}

if ($method !== 'POST') {
    fail('POST required', 405);
}
$body = read_json_body();

if ($action === 'logout') {
    $token = auth_token();
    if ($token) {
        $pdo->prepare('DELETE FROM sessions WHERE token = ?')->execute([$token]);
    }
    json_out(['ok' => true]);
}

$username = mb_strtolower(trim((string) ($body['username'] ?? '')));
$password = (string) ($body['password'] ?? '');

if ($action === 'register') {
    if (!rate_limit_allow('register:' . sha1(client_ip()), 10, 3600)) {
        fail('Too many new profiles from this network; try again later.', 429);
    }
    if (!preg_match('/^[a-z0-9][a-z0-9._-]{2,31}$/', $username)) {
        fail('Username must be 3-32 characters: letters, numbers, dots, dashes or underscores.');
    }
    if (strlen($password) < 8) {
        fail('Password must be at least 8 characters.');
    }
    $display = trim((string) ($body['display_name'] ?? ''));
    if ($display === '') {
        $display = $username;
    }
    $display = mb_substr($display, 0, 64);
    $st = $pdo->prepare('SELECT id FROM users WHERE username = ?');
    $st->execute([$username]);
    if ($st->fetch()) {
        fail('That username is taken.', 409);
    }

    // An invitation is required once anyone has an account; the first profile on a
    // fresh server creates itself and becomes the admin.
    $needsInvite = invites_required();
    $inv = null;
    if ($needsInvite) {
        $given = trim((string) ($body['invite'] ?? ''));
        if ($given === '') {
            fail('You need an invitation link to create a profile here.', 403, ['code' => 'invite_required']);
        }
        $inv = find_invite($given);
    }

    $pdo->beginTransaction();
    try {
        if ($inv) {
            // Claim the invite first and conditionally: two people opening the same link
            // at the same time cannot both get a profile out of it.
            $claim = $pdo->prepare('UPDATE invites SET used_at = NOW() WHERE id = ? AND used_at IS NULL');
            $claim->execute([$inv['id']]);
            if ($claim->rowCount() !== 1) {
                throw new DomainException('invite_used');
            }
        }
        $pdo->prepare('INSERT INTO users (username, display_name, pass_hash, created_at, last_login, is_admin) VALUES (?, ?, ?, NOW(), NOW(), ?)')
            ->execute([$username, $display, password_hash($password, PASSWORD_DEFAULT), $needsInvite ? 0 : 1]);
        $id = (int) $pdo->lastInsertId();
        if ($inv) {
            $pdo->prepare('UPDATE invites SET used_by = ? WHERE id = ?')->execute([$id, $inv['id']]);
        }
        $pdo->commit();
    } catch (DomainException $e) {
        $pdo->rollBack();
        fail('This invitation has already been used. Sign in instead.', 410, ['code' => 'invite_used']);
    } catch (Throwable $e) {
        $pdo->rollBack();
        error_log('mtg-api register: ' . $e->getMessage());
        fail('Could not create the profile; try again.', 500);
    }

    $token = new_session($id);
    json_out(['ok' => true, 'token' => $token,
        'user' => ['id' => $id, 'username' => $username, 'display_name' => $display, 'is_admin' => !$needsInvite]]);
}

if ($action === 'login') {
    if (!rate_limit_allow('login:' . sha1(client_ip()), 30, 900)) {
        fail('Too many sign-in attempts; wait a few minutes.', 429);
    }
    $st = $pdo->prepare('SELECT id, username, display_name, pass_hash, is_admin FROM users WHERE username = ?');
    $st->execute([$username]);
    $row = $st->fetch();
    if (!$row || !password_verify($password, $row['pass_hash'])) {
        fail('Wrong username or password.', 401);
    }
    if (password_needs_rehash($row['pass_hash'], PASSWORD_DEFAULT)) {
        $pdo->prepare('UPDATE users SET pass_hash = ? WHERE id = ?')->execute([password_hash($password, PASSWORD_DEFAULT), $row['id']]);
    }
    $pdo->prepare('UPDATE users SET last_login = NOW() WHERE id = ?')->execute([$row['id']]);
    $token = new_session((int) $row['id']);
    json_out(['ok' => true, 'token' => $token, 'user' => ['id' => (int) $row['id'], 'username' => $row['username'],
        'display_name' => $row['display_name'], 'is_admin' => (bool) (int) $row['is_admin']]]);
}

fail('Unknown action; use register, login, logout, me or invite');
