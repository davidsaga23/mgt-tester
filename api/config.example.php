<?php
/**
 * Server configuration for the MTG Commander KB API.
 *
 * Normally you do NOT create config.php by hand: the deploy workflow generates it on
 * the server from GitHub repository secrets (see README.md, "One-time server setup").
 * This file documents the shape. If you prefer to manage it manually, copy it to
 * api/config.php on the server and leave the DB_NAME secret unset.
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

    // Anthropic API key for "Identify from photo" and "Compare decks".
    // Leave empty to disable both. Create one at https://platform.claude.com/ -> API Keys.
    'anthropic' => [
        'api_key' => '',
        'model'   => 'claude-sonnet-5',
    ],

    // Optional passcode for the features that cost API credit, so strangers can't run up
    // your bill. If set, the app asks for it once and sends it as the X-App-Key header.
    'app_passcode' => '',

    // Where invite links point. Leave empty to use the host the request came in on.
    'site_url' => 'https://mtg.davidsaga.com',

    // How long a new invite link stays usable.
    'invite_valid_days' => 30,

    // Photo lookups allowed per IP address per hour.
    'identify_limit_per_hour' => 60,

    // Deck comparisons allowed per IP address per hour (each one reads two full decklists).
    'compare_limit_per_hour' => 10,

    // How long cached card data / search results stay fresh (prices refresh after this).
    'card_ttl_hours'   => 24,
    'search_ttl_hours' => 24,

    // "Send to Claude" card reports become GitHub issues labelled engine-gap.
    // Fine-grained token with Issues: Read and write on this one repository. Leave empty to only store reports.
    'github' => [
        'token' => '',
        'repo'  => 'davidsaga23/mgt-tester',
    ],
];
