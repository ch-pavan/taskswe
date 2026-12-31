<?php
// GET: who is logged in. POST {action, ...}: log in and out, change the password, and for the admin: the list of people.
require __DIR__ . '/storage.php';

header("Content-Type: application/json");
header("Cache-Control: no-store");

const MIN_PASSWORD = 8;

function same_name(string $a, string $b): bool
{
    return mb_strtolower(trim($a), 'UTF-8') === mb_strtolower(trim($b), 'UTF-8');
}

function find_by_name(array $people, string $name): ?string
{
    foreach ($people as $id => $person) {
        if (same_name($person['name'], $name)) {
            return (string)$id;
        }
    }
    return null;
}

function new_password(mixed $password): string
{
    if (!is_string($password) || mb_strlen($password, 'UTF-8') < MIN_PASSWORD) {
        answer(400, ["error" => "passwordShort"]);
    }
    // bcrypt only looks at the first 72 bytes.
    return password_hash(base64_encode(hash('sha384', $password, true)), PASSWORD_BCRYPT);
}

function password_fits(string $password, string $hash): bool
{
    return password_verify(base64_encode(hash('sha384', $password, true)), $hash);
}

function add_person(array &$people, mixed $name, mixed $password, bool $admin): string
{
    $name = is_string($name) ? trim($name) : '';
    if ($name === '') {
        answer(400, ["error" => "nameMissing"]);
    }
    if (find_by_name($people, $name) !== null) {
        answer(400, ["error" => "nameTaken"]);
    }
    $id = 'p' . bin2hex(random_bytes(8));
    $people[$id] = ['name' => $name, 'password' => new_password($password), 'admin' => $admin, 'logins' => []];
    return $id;
}

function log_in(array &$people, string $id): void
{
    $token = bin2hex(random_bytes(32));
    $recent = array_filter($people[$id]['logins'], fn($used) => time() - $used <= LOGIN_SECONDS);
    $people[$id]['logins'] = $recent + [hash('sha256', $token) => time()];
    save_people($people);
    set_login_cookie($token, time() + LOGIN_SECONDS);
}

function state(array $people, ?string $me): array
{
    if ($me === null) {
        return ['login' => true, 'first' => !$people, 'person' => null];
    }
    $state = ['login' => true, 'person' => ['id' => $me, 'name' => $people[$me]['name'], 'admin' => $people[$me]['admin']]];
    if ($people[$me]['admin']) {
        $state['people'] = array_map(fn($id) => ['id' => $id, 'name' => $people[$id]['name']], array_keys($people));
    }
    return $state;
}

lock_data();
$people = read_people();
$me = current_person($people);

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    answer(200, state($people, $me));
}

if (stripos($_SERVER['CONTENT_TYPE'] ?? '', 'application/json') !== 0) {
    answer(415, ["error" => "Content-Type must be application/json"]);
}

$input = json_decode(file_get_contents("php://input"), true) ?: [];
$action = $input['action'] ?? '';

if ($action === 'create') {
    if ($people) {
        answer(403, ["error" => "notAllowed"]);
    }
    $me = add_person($people, $input['name'] ?? null, $input['password'] ?? null, true);
    @mkdir(DATA . "/$me", 0775);
    log_in($people, $me);
    // What there was before the logins belongs to the first person.
    foreach (FILES as $file) {
        if (file_exists(DATA . "/$file")) {
            rename(DATA . "/$file", DATA . "/$me/$file");
        }
    }
    answer(200, state($people, $me));
}

if ($action === 'login') {
    $id = find_by_name($people, (string)($input['name'] ?? ''));
    if ($id === null || !password_fits((string)($input['password'] ?? ''), $people[$id]['password'])) {
        answer(403, ["error" => "loginWrong"]);
    }
    if ($me !== null) {
        unset($people[$me]['logins'][hash('sha256', $_COOKIE[COOKIE])]);
    }
    log_in($people, $id);
    answer(200, state($people, $id));
}

if ($me === null || ($input['person'] ?? null) !== $me) {
    answer(401, ["error" => "notLoggedIn"]);
}

if ($action === 'logout') {
    unset($people[$me]['logins'][hash('sha256', $_COOKIE[COOKIE])]);
    save_people($people);
    set_login_cookie('', 1);
    answer(200, state($people, null));
}

if ($action === 'password') {
    if (!password_fits((string)($input['old'] ?? ''), $people[$me]['password'])) {
        answer(403, ["error" => "oldPasswordWrong"]);
    }
    $people[$me]['password'] = new_password($input['new'] ?? null);
    $people[$me]['logins'] = [];
    log_in($people, $me);
    answer(200, state($people, $me));
}

if (!$people[$me]['admin']) {
    answer(403, ["error" => "notAllowed"]);
}

if ($action === 'add') {
    add_person($people, $input['name'] ?? null, $input['password'] ?? null, false);
    save_people($people);
    answer(200, state($people, $me));
}

$id = $input['id'] ?? '';
if (!is_string($id) || !isset($people[$id]) || $id === $me) {
    answer(400, ["error" => "notAllowed"]);
}

if ($action === 'reset') {
    $people[$id]['password'] = new_password($input['new'] ?? null);
    $people[$id]['logins'] = [];
    save_people($people);
    answer(200, state($people, $me));
}

if ($action === 'remove') {
    unset($people[$id]);
    save_people($people);
    foreach (glob(DATA . "/$id/*") as $file) {
        unlink($file);
    }
    @rmdir(DATA . "/$id");
    answer(200, state($people, $me));
}

answer(400, ["error" => "notAllowed"]);
