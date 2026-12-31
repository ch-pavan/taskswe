<?php
require __DIR__ . '/storage.php';

header("Content-Type: application/json");
header("Cache-Control: no-store");
// No CORS headers: same-origin only.

$file = $_GET['file'] ?? '';

if (!in_array($file, FILES, true)) {
    answer(403, ["error" => "File not allowed"]);
}

$path = DATA . '/' . require_person($_GET['person'] ?? null) . '/' . $file;

if (!file_exists($path)) {
    answer(200, []);
}

echo file_get_contents($path);
