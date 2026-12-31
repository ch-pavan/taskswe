<?php
// Files in data/. Included by the other scripts; does nothing when it's called itself.
const DATA = __DIR__ . '/../data';

function answer(int $code, array $body): never
{
    http_response_code($code);
    echo json_encode($body, JSON_UNESCAPED_UNICODE);
    exit;
}

// One change at a time, until the end of the script: two computers can have the app open.
function lock_data(): void
{
    static $lock;
    if (!is_dir(DATA)) {
        @mkdir(DATA, 0775, true);
    }
    $lock = fopen(DATA . '/lock', 'c');
    if (!$lock || !flock($lock, LOCK_EX)) {
        answer(500, ["error" => "Write failed - check permissions on the data directory"]);
    }
}

function read_list(string $file): array
{
    $path = DATA . '/' . $file;
    if (!file_exists($path)) {
        return [];
    }
    $list = json_decode(file_get_contents($path), true);
    if (!is_array($list)) {
        answer(500, ["error" => "$file is damaged"]);
    }
    return $list;
}

function save_json(string $file, array $content): void
{
    $path = DATA . '/' . $file;
    $json = json_encode($content, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    if ($json === false) {
        answer(400, ["error" => "Data is not encodable as JSON"]);
    }

    // Atomic write: temp file + rename.
    $tmp = $path . '.' . getmypid() . '.tmp';
    if (file_put_contents($tmp, $json) === false || !rename($tmp, $path)) {
        @unlink($tmp);
        answer(500, ["error" => "Write failed - check permissions on the data directory"]);
    }
}

// The entries that are on an invoice which isn't cancelled: id => true
function invoiced(array $invoices): array
{
    $ids = [];
    foreach ($invoices as $invoice) {
        if (!$invoice['cancelled']) {
            foreach ($invoice['lines'] as $line) {
                $ids[$line['id']] = true;
            }
        }
    }
    return $ids;
}

// The same entry, no matter how its fields are sorted?
function same_entry(array $a, array $b): bool
{
    foreach (['start', 'end', 'client', 'activity'] as $field) {
        if (($a[$field] ?? null) !== ($b[$field] ?? null)) {
            return false;
        }
    }
    return true;
}
