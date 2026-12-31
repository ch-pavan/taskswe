# Ochi Download Manager (ODM)

A segmented, resumable download manager written in Go. ODM opens several
connections per file, resumes at the exact byte where a transfer stopped, and
organizes downloads into categories and scheduled queues.

This copy is the headless version, without the desktop window. You use it in
the terminal or over its JSON API.

## Features

**Downloading**
- Up to 32 connections per file using `Range` requests (8 by default), with
  per-server overrides. Several connections use HTTP/1.1, one socket each.
  A single stream can still use HTTP/2.
- An idle connection takes half of the chunk that will take the longest to
  finish, when that chunk will take at least twice as long as the fastest
  one. Until a pace is known, it takes half of the largest remaining chunk.
- Resume after a pause, crash or restart from the exact byte offset. If a
  link expires, give the download a new address and it continues where it
  stopped, as long as the new address serves the same file.
- Range requests ask for the raw bytes (`Accept-Encoding: identity`, also
  over an `Accept-Encoding` set on the download), so a server that
  compresses unasked does not get its compressed bytes written into the file.
- A response that ends before its chunk is finished continues from the
  last byte written. One that brings no bytes at all is retried with a
  pause and gives up after the retry limit.
- Every range request carries the file's `ETag` (a strong one) or
  `Last-Modified` as `If-Range`, and a resume checks them first. If the file
  on the server has changed, the partial download is discarded and started
  again from the first byte. A `200` for a range that already covers the
  whole file is kept when that validator still matches.
- Servers that do not support ranges are fetched on a single stream.
- Global and per-download speed limits, plus an optional data cap per time
  window.
- HTTP and SOCKS5 proxies, or the system proxy (the default).

**Organizing**
- Files are sorted into category folders (`Video/`, `Audio/`, `Documents/`, …),
  and each category can have its own destination folder.
- Named queues with a run order. Each queue can download a set number of files
  at once.
- A scheduler per queue: start with ODM, start at a set time (once or on chosen
  weekdays), stop at a set time, retry failed files, and open a file, exit or
  shut down when the queue finishes.
- Site logins (HTTP Basic), import and export of the download list, and a site
  grabber that crawls a page and queues the files it links to.
- A new download never replaces an existing file: if the name is taken, it is
  saved as `name (2).ext`. Adding a link that is already in the list asks
  first, or follows a setting for the browser, clipboard and grabber.

## Build

```bash
go build -o odm ./cmd/odm
go test ./...
```

Settings and download state are stored in `~/.config/odm/` (or in `odm/` under
`$XDG_CONFIG_HOME`). An unfinished file has `.odmpart` at the end of its name.

## Usage

```bash
./odm -no-ui                                  # run in the background, wait for downloads
./odm -add https://host/big.iso -no-ui        # fetch one URL in the terminal, then exit
```

| Flag | Meaning |
| ---- | ------- |
| `-dir`, `-conns`, `-files` | Override the download folder, connections per file, and simultaneous downloads |
| `-add URL` | Download one URL and exit |
| `-no-ui` | Run without opening the web page |
| `-serve`, `-addr` | Also serve the web UI and API on `-addr` (default `127.0.0.1:8721`) |
| `-version` | Print the version |

A running ODM can be used from a script, for example with curl:

```bash
S="--unix-socket $HOME/.config/odm/odm.sock"
curl $S http://odm/api/downloads -d '{"url": "https://host/big.iso", "connections": 4}'
curl $S http://odm/api/downloads
curl $S -X POST http://odm/api/downloads/ID/pause
curl $S -X POST http://odm/api/downloads/ID/resume
```

## Security model

ODM opens **no TCP port by default**. A running instance listens on a Unix
domain socket in the user's config directory (`odm.sock`). It also stops a
second copy of ODM from starting. Web pages can send requests to `127.0.0.1`
but cannot reach a socket file, so websites you visit cannot reach the API.

`-serve` exposes the web UI and API over TCP. That listener requires a random
token generated at each start and printed at start-up. Opening `/?token=…`
sets a `SameSite=Strict` cookie; scripts send the `X-ODM-Token` header.
Requests from any other `Origin` are refused.

## HTTP API

`-serve` serves a basic web UI and this JSON API. The web UI covers adding,
pausing and removing downloads.

| Method | Path | Purpose |
| ------ | ---- | ------- |
| GET / PUT | `/api/settings` | Read or update settings (applied immediately) |
| GET / POST | `/api/downloads` | List downloads, or add `{"url","dir","connections","headers","speed_limit"}` |
| GET / DELETE | `/api/downloads/{id}` | One download; `DELETE ?file=true` also deletes the file |
| POST | `/api/downloads/{id}/pause` \| `/resume` \| `/retry` \| `/open` \| `/reveal` | Control a download |
| POST | `/api/downloads/{id}/limit` \| `/options` | Per-download speed limit / open-when-done |
| GET | `/api/probe?url=` | Size, type and file name of a URL without adding it |
| POST | `/api/actions/pause-all` \| `/resume-all` \| `/clear-completed` | Batch actions |
| GET | `/api/events` | Server-Sent Events stream of the list |

## Project layout

```
cmd/odm             entry point
internal/engine     probe, chunk planner, transfers, queues, scheduler, settings, state
internal/media      playlists of HLS and DASH streams
internal/server     JSON + SSE API, token guard, embedded web UI
internal/ipc        Unix-socket control channel and single-instance lock
internal/native     native messaging for the browser extension
internal/browserreg registration of that extension's native host
internal/sysproxy   proxy lookup (environment, Windows Internet Options)
internal/autostart  launch at login
internal/update     GitHub Releases version check
internal/clipmon    clipboard watcher and URL detection
internal/osutil     open, reveal and shutdown helpers
```

## License

[MIT](LICENSE) © 2026 Ochi Download Manager contributors.
