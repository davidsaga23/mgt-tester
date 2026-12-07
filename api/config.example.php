<?php
/**
 * Server configuration for the MTG Commander KB API.
 *
 * Copy this file to  api/config.php  ON THE SERVER (cPanel File Manager or FTP)
 * and fill in the values. config.php is git-ignored and excluded from the
 * GitHub Actions deploy, so it is never overwritten by a push.
 *
 * Without config.php the API still runs, but as a plain Scryfall proxy:
 * no caching and no photo lookup.
 */
return [
    // MySQL database created in cPanel -> "MySQL Databases".
    // cPanel prefixes names with your account name, e.g. davidsag_mtg.
    'db' => [
        'host' => 'localhost',
        'name' => 'cpaneluser_mtg',
        'user' => 'cpaneluser_mtg',
        'pass' => 'CHANGE_ME',
    ],

    // Anthropic API key for "Identify from photo". Leave empty to disable.
    // Create one at https://platform.claude.com/ -> API Keys.
    'anthropic' => [
        'api_key' => '',
        'model'   => 'claude-opus-5',
    ],

    // Optional passcode for photo lookup, so strangers can't run up your API bill.
    // If set, the app asks for it once and sends it as the X-App-Key header.
    'app_passcode' => '',

    // Photo lookups allowed per IP address per hour.
    'identify_limit_per_hour' => 20,

    // How long cached card data / search results stay fresh (prices refresh after this).
    'card_ttl_hours'   => 24,
    'search_ttl_hours' => 24,
];
