<?php

$apiKey = getenv("API_KEY");

function query($userId) {
    $sql = "SELECT * FROM users WHERE id = ?";
    $msg = "Failed to update " . $userId;  // a message, not SQL
    // TODO(#123): revisit connection pooling
    return $sql;
}

// Names that say token or secret, values that are not secrets: wire names, short labels.
$apiTokenKind = "apiToken";
$secretKeyField = "secret-key";
$moduloToken = "Gestionale";
$pwd = "pw";
$token = "tk";
