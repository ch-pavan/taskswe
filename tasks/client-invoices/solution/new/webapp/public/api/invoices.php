<?php
// GET: all invoices, the oldest first. POST {action: create | cancel, ...}: makes or cancels one and returns all of them.
//
// The server gives out the numbers and decides which entries are free, because two computers can have the app open.
require __DIR__ . '/storage.php';

header("Content-Type: application/json");
header("Cache-Control: no-store");

lock_data();
$invoices = read_list('invoices.json');

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    answer(200, $invoices);
}

if (stripos($_SERVER['CONTENT_TYPE'] ?? '', 'application/json') !== 0) {
    answer(415, ["error" => "Content-Type must be application/json"]);
}

$input = json_decode(file_get_contents("php://input"), true) ?: [];

// Half a unit is rounded up.
function part(int $amount, int $times, int $of): int
{
    return intdiv(2 * $amount * $times + $of, 2 * $of);
}

if (($input['action'] ?? '') === 'cancel') {
    foreach ($invoices as $i => $invoice) {
        if ($invoice['number'] === ($input['number'] ?? null)) {
            $invoices[$i]['cancelled'] = true;
            save_json('invoices.json', $invoices);
            answer(200, $invoices);
        }
    }
    answer(400, ["error" => "invoiceChanged"]);
}

if (($input['action'] ?? '') !== 'create') {
    answer(400, ["error" => "invoiceChanged"]);
}

$rate = $input['rate'] ?? 0;
$vat = $input['vat'] ?? -1;
$date = $input['date'] ?? '';
if (!is_int($rate) || $rate <= 0 || !is_int($vat) || $vat < 0 || !preg_match('/^\d{4}-\d\d-\d\d$/', $date) || empty($input['lines'])) {
    answer(400, ["error" => "invoiceIncomplete"]);
}

$entries = array_column(read_list('times.json'), null, 'id');
$taken = invoiced($invoices);
$lines = [];
foreach ($input['lines'] as $line) {
    $entry = $entries[$line['id']] ?? null;
    if (!$entry || !$entry['end'] || isset($taken[$line['id']]) || !same_entry($entry, $line) || !is_int($line['minutes'])) {
        answer(409, ["error" => "invoiceChanged"]);
    }
    $taken[$line['id']] = true;
    $lines[] = [...$line, 'amount' => part($rate, $line['minutes'], 60)];
}

$year = substr($date, 0, 4);
$last = 0;
foreach ($invoices as $invoice) {
    if (str_starts_with($invoice['number'], "$year-")) {
        $last = max($last, (int)substr($invoice['number'], 5));
    }
}

$net = array_sum(array_column($lines, 'amount'));
$tax = part($net, $vat, 10000);
$invoices[] = [
    'number' => sprintf('%s-%03d', $year, $last + 1),
    'date' => $date,
    'client' => (string)($input['client'] ?? ''),
    'address' => (string)($input['address'] ?? ''),
    'sender' => (string)($input['sender'] ?? ''),
    'rate' => $rate,
    'vat' => $vat,
    'lines' => $lines,
    'net' => $net,
    'tax' => $tax,
    'total' => $net + $tax,
    'cancelled' => false,
];
save_json('invoices.json', $invoices);
answer(200, $invoices);
