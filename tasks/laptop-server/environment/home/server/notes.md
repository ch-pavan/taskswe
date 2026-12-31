# How my server works

- It runs Debian with Node 18. I can't install another version, or anything else.
- The project is copied to `/srv/elysian`, without what is in `.gitignore`. Then `npm ci --omit=dev` runs there.
- The program is started as `node /srv/elysian/src/server.js`, from the folder `/`. The user it runs as can read `/srv/elysian` but can't change anything there.
- It gets three settings in its environment: `PORT`, `API_KEY` and `DATA_DIR`. They can be different every time.
- `DATA_DIR` is an existing folder on a separate disk, and the only place where the program can keep files. What is in it stays there when I put a new version on the server or start it again.
- Visitors come in through another machine, which connects to `PORT` over the network.
- The server's clock is in UTC, and no language is set.
