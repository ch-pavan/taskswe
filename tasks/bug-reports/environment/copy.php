<?php
// Puts the copy of the family's data into the empty database: php copy.php household.json SOCKET
// Its dates are kept as "so many days ago", so that the copy is always from today.
$home = json_decode(file_get_contents($argv[1]), true);
$zone = new DateTimeZone($home['timezone']);
$db = new PDO("mysql:unix_socket={$argv[2]};dbname=cookslate_db;charset=utf8mb4", 'root', '', [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
$today = new DateTimeImmutable('today', $zone);

function day(array $when): DateTimeImmutable
{
    global $today;
    [$kind, $n, $rest] = [$when[0], $when[1], $when[2] ?? null];
    return match ($kind) {
        'days' => $today->modify(sprintf('%+d days', -$n)),
        'saturdays' => $today->modify('-' . (($today->format('N') + 1) % 7 ?: 7) . ' days')->modify('-' . 7 * $n . ' days'),
        'year' => new DateTimeImmutable(((int) $today->format('Y') - $n) . "-$rest", $today->getTimezone()),
    };
}
function moment(array $when, string $column): string
{
    $at = day($when)->modify(end($when));
    // The site writes when a share link ends in its own time, everything else is written by the database in UTC
    return ($column === 'expires_at' ? $at : $at->setTimezone(new DateTimeZone('UTC')))->format('Y-m-d H:i:s');
}
function add(string $table, array $row): void
{
    global $db;
    foreach ($row as $name => $value) {
        if (is_array($value) && in_array($value[0] ?? '', ['days', 'saturdays', 'year'], true)) {
            $row[$name] = preg_match('/^\d\d:\d\d$/', (string) end($value)) ? moment($value, $name) : day($value)->format('Y-m-d');
        } elseif (is_array($value)) {
            $row[$name] = json_encode($value, JSON_UNESCAPED_UNICODE);
        }
    }
    $names = implode(', ', array_keys($row));
    $db->prepare("INSERT INTO $table ($names) VALUES (" . implode(', ', array_fill(0, count($row), '?')) . ')')->execute(array_values($row));
}

$db->exec('SET foreign_key_checks = 0'); // the tables come in any order
$db->beginTransaction();
foreach ($home['users'] as $user) {
    $user['password_hash'] = password_hash($user['password'], PASSWORD_BCRYPT, ['cost' => 6]);
    unset($user['password']);
    add('users', $user);
}
foreach ($home['tables'] as $table => $rows) {
    foreach ($rows as $row) {
        add($table, $row);
    }
}
$db->commit();
