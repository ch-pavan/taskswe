// One phone: runs the app's phone side and does what the check tells it over the message channel.
import { setTime } from "./time.mjs";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import { randomBytes } from "node:crypto";

const send = process.send.bind(process);
const versions = {};
let phone = null;
let requests = 0;
const waiting = new Map();

await import(pathToFileURL(createRequire(process.env.MODULES + "/web/package.json").resolve("fake-indexeddb/auto")));
globalThis.fetch = request;

function request(path, init = {}) {
  const n = ++requests;
  send({ request: n, path: String(path), method: init.method ?? "GET", headers: Object.fromEntries(new Headers(init.headers)), body: init.body ?? null });
  return new Promise((resolve, reject) => waiting.set(n, { resolve, reject }));
}

const commands = {
  async open({ version, name }) {
    versions[version] ??= await import(pathToFileURL(`${version}/phone.mjs`));
    const app = versions[version];
    if (phone) phone.db.close();
    const db = new app.ListoDB(name);
    const clock = await app.loadClientClock(db);
    phone = { app, db, clock, engine: new app.SyncEngine({ db, clock, api: app.createApi(request) }) };
  },
  async close({ erase }) {
    if (!phone) return;
    phone.db.close();
    if (erase) await phone.db.delete();
    phone = null;
  },
  change: ({ name, args }) => phone.app.mutations[name](phone.db, phone.clock, ...args),
  sync: () => phone.engine.syncOnce(),
  event: ({ event }) => phone.engine.applyEvent(event),
  async view({ lists }) {
    const { queries } = phone.app;
    const items = {};
    for (const id of lists) items[id] = await queries.itemsOn(phone.db, id);
    return { lists: await queries.allLists(phone.db), cards: await queries.allCards(phone.db), items };
  },
};

process.on("message", async (m) => {
  if (m.reply !== undefined) {
    const w = waiting.get(m.reply);
    waiting.delete(m.reply);
    if (m.error) w.reject(new TypeError(m.error));
    else w.resolve(new Response([204, 304].includes(m.status) ? null : m.body, { status: m.status, headers: m.headers }));
    return;
  }
  if (m.time !== undefined) setTime(m.time);
  try {
    send({ done: m.id, value: (await commands[m.command](m)) ?? null });
  } catch (e) {
    send({ done: m.id, error: `${e?.name}: ${e?.message}` });
  }
});
process.on("unhandledRejection", () => {});
send({ ready: true });
