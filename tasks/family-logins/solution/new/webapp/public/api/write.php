<?php
require __DIR__ . '/storage.php';

header("Content-Type: application/json");

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    answer(405, ["error" => "POST required"]);
}

// JSON content type forces a CORS preflight (blocks form-based CSRF).
if (stripos($_SERVER['CONTENT_TYPE'] ?? '', 'application/json') !== 0) {
    answer(415, ["error" => "Content-Type must be application/json"]);
}

$data = json_decode(file_get_contents("php://input"), true);

$file = $data['file'] ?? '';
$content = $data['data'] ?? null;

if (!in_array($file, FILES, true)) {
    answer(403, ["error" => "File not allowed"]);
}

if (!is_array($content)) {
    answer(400, ["error" => "Missing or malformed data"]);
}

$dir = DATA . '/' . require_person($data['person'] ?? null);

if (!is_dir($dir)) {
    @mkdir($dir, 0775, true);
}
save_json($dir . '/' . $file, $content);

answer(200, ["success" => true]);
