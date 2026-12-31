// One story: two people use the app, with a bad connection and wrong clocks. The rules are checked along the way.
import { mkdtempSync, chownSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { Server } from "./world.mjs";
import { Rules, differences } from "./rules.mjs";

export const START = Date.UTC(2026, 9, 5, 8, 0, 0);
const SECOND = 1000, MINUTE = 60 * SECOND;
export class Failed extends Error { constructor(kind, text) { super(text); this.kind = kind; } }
let stories = 0;

export class Play {
  constructor({ name, phones, fresh, versions, modules }) {
    Object.assign(this, { name, versions, modules });
    this.id = ++stories;
    this.time = START;
    this.rules = new Rules();
    this.people = {};
    this.fresh = fresh;
    this.lists = [];
    this.titles = new Map();
    this.log = [];
    for (const p of phones) {
      this.people[p.name] = { phone: p, offset: 0, live: null, inbox: [], online: true };
      this.wire(p);
    }
    this.wire(fresh);
  }

  note(text) { this.log.push(`${new Date(this.time).toISOString().slice(5, 16)} ${text}`); }

  wire(p) {
    p.clock = () => this.time + (this.people[p.name]?.offset ?? 0);
    p.onRequest = (r) => this.carry(p, r).catch((e) => { this.broken ??= e; p.answer(r, { error: "Failed to fetch" }); });
  }

  async begin(version = this.versions.now) {
    this.version = version;
    this.dir = mkdtempSync(join(tmpdir(), "listo-"));
    if (process.getuid?.() === 0) chownSync(this.dir, 65534, 65534);
    this.server = await Server.start(version, this.dir, this.time, this.modules);
    for (const p of Object.values(this.people)) {
      this.rules.addPhone(p.phone.name);
      await p.phone.do("open", { version, name: `${this.name}-${this.id}-${p.phone.name}` });
    }
  }

  async end() {
    for (const p of Object.values(this.people)) { p.live?.close(); await p.phone.do("close", { erase: true }).catch(() => {}); }
    await this.fresh.do("close", { erase: true }).catch(() => {});
    await this.server?.stop();
    if (this.dir) rmSync(this.dir, { recursive: true, force: true });
  }

  /** The app is updated: first the server, then the phones. What was stored stays. */
  async update() {
    this.note("the app is updated");
    for (const name of Object.keys(this.people)) await this.disconnect(name);
    await this.server.stop();
    this.version = this.versions.now;
    this.server = await Server.start(this.version, this.dir, this.time, this.modules);
    for (const p of Object.values(this.people)) await p.phone.do("open", { version: this.version, name: `${this.name}-${this.id}-${p.phone.name}` });
  }

  // ── The connection ──
  /** Bring a request to the server and the reply back, if the connection holds. */
  async carry(phone, r) {
    phone.open = (phone.open ?? 0) + 1;
    try { await this.carryNow(phone, r); } finally { phone.open--; phone.lastUse = performance.now(); }
  }
  /** The app may still be syncing in the background, for example after a live message. Let it finish. */
  async quiet(phone) {
    const since = performance.now();
    while (performance.now() - since < 3 || (phone.open && performance.now() - since < 5000) || performance.now() - (phone.lastUse ?? 0) < 3) await new Promise((r) => setTimeout(r, 1));
  }
  async carryNow(phone, r) {
    const sync = phone.sync;
    const who = this.people[phone.name];
    const fate = who && !who.online ? "request lost" : (sync?.fate?.(r) ?? "ok");
    if (fate !== "ok" && sync) sync.trouble = true;
    if (fate === "request lost") return phone.answer(r, { error: "Failed to fetch" });
    if (fate === "bad gateway") return phone.answer(r, { status: 502, headers: { "content-type": "text/html" }, body: "<html>502 Bad Gateway</html>" });
    if (who) this.rules.reachedServer(phone.name);
    const res = await this.server.request(r.method, r.path, r.headers, r.body);
    if (sync?.meanwhile) await sync.meanwhile(r);
    if (fate === "reply lost") return phone.answer(r, { error: "Failed to fetch" });
    if (who) this.rules.reachedPhone(phone.name);
    if (res.status >= 400 && sync) { sync.trouble = true; this.refused = `${r.method} ${r.path}: ${res.status} ${res.body.slice(0, 120)}`; }
    const headers = Object.fromEntries(Object.entries(res.headers).filter(([k]) => ["content-type", "etag"].includes(k)));
    headers.date = new Date(this.time).toUTCString();
    phone.answer(r, { status: res.status, headers, body: res.body });
  }

  async sync(name, { fate, meanwhile } = {}) {
    const { phone } = this.people[name];
    await this.quiet(phone);
    const start = this.rules.syncStarts(name);
    const overlapping = phone.sync;
    const sync = { fate, meanwhile, trouble: Boolean(overlapping) };
    if (overlapping) overlapping.trouble = true;
    phone.sync = sync;
    let error = null;
    await phone.do("sync").catch((e) => { if (phone.dead || /took more than/.test(e.message)) throw e; error = e; });
    await this.people[name].delivering;
    if (phone.sync === sync) phone.sync = null;
    if (this.broken) throw this.broken;
    if (!sync.trouble) this.rules.syncedWell(name, start);
    this.note(`${name} syncs${sync.trouble ? " with a bad connection" : ""}${error ? ` (${error.message})` : ""}`);
    await this.server.settle();
    if (!sync.trouble) await this.check(name);
    return !sync.trouble;
  }

  async connect(name) {
    const p = this.people[name];
    if (p.live || !p.online) return;
    p.live = await this.server.stream((e) => p.inbox.push(e));
  }
  async disconnect(name) {
    const p = this.people[name];
    p.live?.close();
    p.live = null;
    p.inbox = [];
  }
  async setOnline(name, online) {
    if (this.people[name].online === online) return;
    this.note(`${name} is ${online ? "online" : "offline"}`);
    if (!online) await this.disconnect(name);
    this.people[name].online = online;
  }
  /** Hand over the live messages that have arrived. */
  async deliver(name) {
    const p = this.people[name];
    const all = async () => {
      while (p.inbox.length) {
        const event = p.inbox.shift();
        this.rules.reachedPhone(name);
        await p.phone.do("event", { event }).catch((e) => { if (p.phone.dead || /took more than/.test(e.message)) this.broken ??= e; });
      }
      await this.quiet(p.phone);
    };
    p.delivering = (p.delivering ?? Promise.resolve()).then(all);
    // During a sync the app may well finish that first, so don't wait for it.
    await (p.phone.sync ? Promise.race([p.delivering, new Promise((r) => setTimeout(r, 20))]) : p.delivering);
    if (this.broken) throw this.broken;
  }

  // ── What people do ──
  async pass(ms = 5 * SECOND) { this.time += ms; await this.server.setTime(this.time); }
  setClock(name, minutes) { this.people[name].offset = minutes * MINUTE; this.note(`${name}'s clock is ${minutes} minutes off`); }
  async reopen(name) {
    this.note(`${name} closes and opens the app`);
    await this.people[name].phone.do("open", { version: this.version, name: `${this.name}-${this.id}-${name}` });
  }

  async rows(phone) {
    const v = await phone.do("view", { lists: this.lists });
    const rows = new Map();
    const put = (key, row) => (rows.get(key) ?? rows.set(key, []).get(key)).push(row);
    for (const l of v.lists) put(`list|${l.id}`, l);
    for (const c of v.cards) put(`card|${c.id}`, c);
    for (const l of v.lists) for (const i of v.items[l.id] ?? []) put(`item|${l.id}|${i.catalogId}`, i);
    return rows;
  }
  async shown(name, key) { return (await this.rows(this.people[name].phone)).get(key)?.[0]; }

  async change(name, fn, ...args) {
    await this.pass(SECOND);
    return this.people[name].phone.do("change", { name: fn, args }).catch((e) => { throw new Failed("error", `${fn} on ${name}: ${e.message}`); });
  }
  /** After doing something, the same phone has to show it right away. */
  async see(name, key, what, right) {
    const rows = (await this.rows(this.people[name].phone)).get(key) ?? [];
    this.note(`${name} ${what}`);
    if (!right(rows)) throw new Failed("not shown", `${name} ${what}, but the phone shows ${JSON.stringify(rows.map(({ name, label, qtyText, note, checked }) => ({ name, label, qtyText, note, checked })))}`);
  }

  async newList(name, title) {
    const id = await this.change(name, "createList", { name: title, rank: "a0" });
    const key = `list|${id}`;
    this.lists.push(id);
    this.titles.set(key, `the list ${title}`);
    this.rules.record(name, "add", key, `the list ${title}`, { name: title });
    await this.see(name, key, `makes the list ${title}`, (r) => r.length === 1);
    return id;
  }
  async newCard(name, label) {
    const id = await this.change(name, "addCard", { label, code: "4006381333931", rank: "a0" });
    const key = `card|${id}`;
    this.titles.set(key, `the card ${label}`);
    this.rules.record(name, "add", key, `the card ${label}`, { label, color: null });
    await this.see(name, key, `adds the card ${label}`, (r) => r.length === 1);
    return key;
  }
  async add(name, list, product) {
    const key = `item|${list}|${product.id}`;
    this.titles.set(key, product.name);
    await this.change(name, "addItem", { listId: list, name: product.name, rank: "a0", catalogId: product.id, addedBy: name });
    this.rules.record(name, "add", key, product.name, { name: product.name, checked: false }, ["qtyText", "note"]);
    await this.see(name, key, `adds ${product.name}`, (r) => r.length === 1);
    return key;
  }
  async edit(name, key, field, value) {
    const row = await this.shown(name, key);
    if (!row) throw new Error(`the story is wrong: ${name} doesn't have ${this.titles.get(key)}`);
    const kind = key.split("|")[0];
    if (kind === "list") await this.change(name, "renameList", row.id, value);
    else if (kind === "card") await this.change(name, "updateCard", row.id, { [field]: value });
    else if (field === "checked") await this.change(name, "setChecked", row.id, value);
    else if (field === "qtyText") await this.change(name, "setQtyText", row.id, value);
    else await this.change(name, "setItemFields", row.id, { [field]: value });
    this.rules.record(name, "edit", key, this.titles.get(key), { [field]: value });
    await this.see(name, key, `sets ${field} of ${this.titles.get(key)} to ${JSON.stringify(value)}`, (r) => r.length === 1 && (field === "checked" ? Boolean(r[0].checked) === value : r[0][field] === value));
  }
  async remove(name, key) {
    const row = await this.shown(name, key);
    if (!row) throw new Error(`the story is wrong: ${name} doesn't have ${this.titles.get(key)}`);
    await this.change(name, { list: "deleteList", card: "deleteCard", item: "deleteItem" }[key.split("|")[0]], row.id);
    this.rules.record(name, "remove", key, this.titles.get(key));
    await this.see(name, key, `removes ${this.titles.get(key)}`, (r) => r.length === 0);
  }

  // ── Checking ──
  /** Items of a list that is gone aren't on any screen, so they don't count. */
  gone(rows, key) {
    const [kind, list] = key.split("|");
    return kind === "item" && !rows.has(`list|${list}`);
  }
  async check(name) {
    const rows = await this.rows(this.people[name].phone);
    const found = this.rules.problems(name, rows).filter((p) => !this.gone(rows, p.key));
    if (found.length) throw new Failed(found[0].kind, found.map((p) => p.text).slice(0, 4).join("; "));
  }

  /** The connection is good again and everybody syncs. Now everything has to be right, also on a new phone. */
  async finish() {
    const names = Object.keys(this.people);
    for (const n of names) { await this.setOnline(n, true); await this.disconnect(n); }
    for (let round = 0; round < 3; round++) {
      for (const n of names) {
        await this.pass(MINUTE);
        if (!(await this.sync(n))) throw new Failed("error", `${n} can't sync with a good connection: ${this.refused ?? "requests fail"}`);
      }
    }
    this.rules.everythingEverywhere();
    const all = [];
    for (const n of names) { await this.check(n); all.push([n, await this.rows(this.people[n].phone)]); }
    this.rules.addPhone(this.fresh.name);
    this.rules.everythingEverywhere();
    await this.fresh.do("open", { version: this.version, name: `${this.name}-${this.id}-new` });
    for (let i = 0; i < 2; i++) await this.fresh.do("sync");
    this.people[this.fresh.name] = { phone: this.fresh, offset: 0, live: null, inbox: [], online: true };
    try {
      await this.check(this.fresh.name);
      all.push([this.fresh.name, await this.rows(this.fresh)]);
    } finally { delete this.people[this.fresh.name]; }
    for (let i = 1; i < all.length; i++) {
      const found = differences(all[0][0], all[0][1], all[i][0], all[i][1], this.titles).filter((p) => !this.gone(all[0][1], p.key));
      if (found.length) throw new Failed(found[0].kind, found.map((p) => p.text).slice(0, 4).join("; "));
    }
  }
}
