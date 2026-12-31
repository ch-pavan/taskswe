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

$allowed = ['times.json', 'config.json'];
if (!in_array($file, $allowed, true)) {
    answer(403, ["error" => "File not allowed"]);
}

if (!is_array($content)) {
    answer(400, ["error" => "Missing or malformed data"]);
}

lock_data();
$restored = false;

if ($file === 'times.json') {
    // What is on an invoice stays as it is, also if this page doesn't know about the invoice yet.
    $locked = invoiced(read_list('invoices.json'));
    $sent = [];
    foreach ($content as $i => $entry) {
        $sent[$entry['id'] ?? ''] = $i;
    }
    foreach ($locked ? read_list('times.json') : [] as $entry) {
        if (!isset($locked[$entry['id']])) {
            continue;
        }
        $i = $sent[$entry['id']] ?? null;
        if ($i === null) {
            $content[] = $entry;
            $restored = true;
        } elseif (!same_entry($content[$i], $entry)) {
            $content[$i] = $entry;
            $restored = true;
        }
    }
    if ($restored) {
        usort($content, fn($a, $b) => $b['start'] <=> $a['start']);
    }
}

save_json($file, $content);

answer(200, ["success" => true, "restored" => $restored]);
