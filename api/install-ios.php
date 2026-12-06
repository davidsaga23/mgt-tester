<?php
/**
 * Generates a .mobileconfig profile that installs a Web Clip (home screen shortcut)
 * on iOS devices. When the user taps "Install", this file is downloaded and iOS
 * prompts them to install the profile in Settings.
 */

// Load the icon and base64-encode it for embedding in the profile
$iconPath = __DIR__ . '/../icons/icon-192.png';
$iconData = '';
if (file_exists($iconPath)) {
    $iconData = base64_encode(file_get_contents($iconPath));
}

$profileUUID = 'A1B2C3D4-E5F6-7890-ABCD-EF1234567890';
$webclipUUID = 'B2C3D4E5-F6A7-8901-BCDE-F12345678901';
$appURL = 'https://mtg.davidsaga.com/mtg/';
$appName = 'MTG KB';
$appDesc = 'MTG Commander Knowledge Base';

$xml = '<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>PayloadContent</key>
    <array>
        <dict>
            <key>FullScreen</key>
            <true/>
            <key>Icon</key>
            <data>' . $iconData . '</data>
            <key>IsRemovable</key>
            <true/>
            <key>Label</key>
            <string>' . $appName . '</string>
            <key>PayloadDescription</key>
            <string>' . $appDesc . '</string>
            <key>PayloadDisplayName</key>
            <string>' . $appName . ' Web Clip</string>
            <key>PayloadIdentifier</key>
            <string>com.davidsaga.mtgkb.webclip</string>
            <key>PayloadType</key>
            <string>com.apple.webClip.managed</string>
            <key>PayloadUUID</key>
            <string>' . $webclipUUID . '</string>
            <key>PayloadVersion</key>
            <integer>1</integer>
            <key>URL</key>
            <string>' . $appURL . '</string>
        </dict>
    </array>
    <key>PayloadDescription</key>
    <string>Adds ' . $appName . ' to your Home Screen as a full-screen app</string>
    <key>PayloadDisplayName</key>
    <string>' . $appName . '</string>
    <key>PayloadIdentifier</key>
    <string>com.davidsaga.mtgkb</string>
    <key>PayloadOrganization</key>
    <string>DavidSaga</string>
    <key>PayloadRemovalDisallowed</key>
    <false/>
    <key>PayloadType</key>
    <string>Configuration</string>
    <key>PayloadUUID</key>
    <string>' . $profileUUID . '</string>
    <key>PayloadVersion</key>
    <integer>1</integer>
    <key>ConsentText</key>
    <dict>
        <key>default</key>
        <string>This profile adds the MTG Commander KB app to your Home Screen. You can remove it anytime from Settings.</string>
    </dict>
</dict>
</plist>';

header('Content-Type: application/x-apple-aspen-config');
header('Content-Disposition: attachment; filename="MTG-KB.mobileconfig"');
header('Content-Length: ' . strlen($xml));
echo $xml;
