<?php
// People, logins and files. Included by the other scripts; does nothing when it's called itself.
//
// data/people.json       everyone's name, password hash and logins
// data/<id>/times.json   the entries of one person
// data/<id>/config.json  the settings of one person

const DATA = __DIR__ . '/../data';
const FILES = ['times.json', 'config.json'];
const COOKIE = 'pocketwatch';
const LOGIN_SECONDS = 30 * 24 * 3600;

function answer(int $code, array $body): never
{
    http_response_code($code);
    echo json_encode($body, JSON_UNESCAPED_UNICODE);
    exit;
}

function save_json(string $path, array $content): void
{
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

// One request at a time, until the end of the script.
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

function read_people(): array
{
    $path = DATA . '/people.json';
    if (!file_exists($path)) {
        return [];
    }
    $people = json_decode(file_get_contents($path), true);
    if (!is_array($people)) {
        answer(500, ["error" => "people.json is damaged"]);
    }
    return $people;
}

function save_people(array $people): void
{
    save_json(DATA . '/people.json', $people);
}

function set_login_cookie(string $token, int $until): void
{
    // No "secure": at home the page is opened without https.
    setcookie(COOKIE, $token, ['expires' => $until, 'path' => '/', 'httponly' => true, 'samesite' => 'Lax']);
}

// The id of whoever sent this request, or null. Keeps the login alive.
function current_person(array &$people): ?string
{
    $token = $_COOKIE[COOKIE] ?? '';
    if (!is_string($token) || $token === '') {
        return null;
    }
    $key = hash('sha256', $token);
    foreach ($people as $id => $person) {
        $used = $person['logins'][$key] ?? null;
        if ($used === null) {
            continue;
        }
        if (time() - $used > LOGIN_SECONDS) {
            return null;
        }
        if (time() - $used > 600) {
            $people[$id]['logins'][$key] = time();
            save_people($people);
            set_login_cookie($token, time() + LOGIN_SECONDS);
        }
        return $id;
    }
    return null;
}

// For the files of a person: the page says whose it shows, because someone else can have logged in in another tab.
function require_person(mixed $expected): string
{
    lock_data();
    $people = read_people();
    $id = current_person($people);
    if ($id === null) {
        answer(401, ["error" => "Not logged in"]);
    }
    if ($expected !== $id) {
        answer(409, ["error" => "Someone else is logged in"]);
    }
    return $id;
}
