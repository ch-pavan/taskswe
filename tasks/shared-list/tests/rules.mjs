// What the phones have to show, worked out from who did what and what they could have seen by then.
// It knows nothing about how the app stores or sends things.
//
// A phone can know of another phone's action for certain (it synced without trouble after the server got it),
// possibly (something got through, but not everything), or not at all. Where it is only possible, both outcomes are right.

const FIELDS = ["name", "qtyText", "note", "checked", "label", "color"];
const same = (field, a, b) => (field === "checked" ? Boolean(a) === Boolean(b) : (a ?? null) === (b ?? null));
const show = (field, v) => (field === "checked" ? (v ? "ticked" : "not ticked") : JSON.stringify(v ?? null));

export class Rules {
  constructor() {
    this.actions = [];
    this.server = new Map(); // action -> "yes" | "maybe"
    this.phones = {}; // phone -> Map(action -> "yes" | "maybe")
  }

  addPhone(name) { this.phones[name] = new Map(); }

  /** `values` are the fields the action sets. `empty` are fields that start out empty when something is added.
   *  When it was on the list before, they may also still show what was there then. */
  record(phone, kind, key, title, values = {}, empty = []) {
    const known = this.phones[phone];
    const action = { phone, kind, key, title, values: { ...values, ...Object.fromEntries(empty.map((f) => [f, null])) }, empty, sure: new Set(), maybe: new Set() };
    for (const [a, how] of known) if (a.key === key) (how === "yes" ? action.sure : action.maybe).add(a);
    this.actions.push(action);
    known.set(action, "yes");
    return action;
  }

  // ── What got where ──
  reachedServer(phone) {
    for (const a of this.phones[phone].keys()) if (a.phone === phone && !this.server.has(a)) this.server.set(a, "maybe");
  }
  reachedPhone(phone) {
    for (const a of this.server.keys()) if (!this.phones[phone].has(a)) this.phones[phone].set(a, "maybe");
  }
  syncStarts(phone) {
    return { own: this.actions.filter((a) => a.phone === phone), there: [...this.server].filter(([, how]) => how === "yes").map(([a]) => a) };
  }
  syncedWell(phone, start) {
    for (const a of start.own) this.server.set(a, "yes");
    for (const a of start.there) this.phones[phone].set(a, "yes");
  }
  everythingEverywhere() {
    for (const a of this.actions) for (const p of [this.server, ...Object.values(this.phones)]) p.set(a, "yes");
  }

  // ── What has to be on the screen ──
  /** `rows` maps each key to what the phone shows for it (an array, because it may wrongly show two). */
  problems(phone, rows) {
    const known = this.phones[phone];
    const out = [];
    const byKey = new Map();
    for (const a of this.actions) if (known.has(a)) (byKey.get(a.key) ?? byKey.set(a.key, []).get(a.key)).push(a);
    for (const [key, shown] of rows) {
      if (!byKey.has(key)) out.push({ key, kind: "unknown", text: `${phone} shows something nobody added: ${key} ${JSON.stringify(shown[0]).slice(0, 160)}` });
    }
    for (const [key, actions] of byKey) {
      const shown = rows.get(key) ?? [];
      const title = actions[0].title;
      const adds = actions.filter((a) => a.kind === "add");
      const removals = actions.filter((a) => a.kind === "remove");
      const mustShow = adds.some((a) => known.get(a) === "yes" && !removals.some((r) => r.sure.has(a) || r.maybe.has(a)));
      const mustHide = adds.every((a) => removals.some((r) => known.get(r) === "yes" && r.sure.has(a)));
      if (shown.length === 0) {
        if (mustShow) out.push({ key, kind: "vanished", text: `${title} is missing on ${phone}` });
        continue;
      }
      if (shown.length > 1) out.push({ key, kind: "twice", text: `${title} is on ${phone} ${shown.length} times` });
      if (mustHide) { out.push({ key, kind: "came back", text: `${title} was removed, but ${phone} shows it` }); continue; }
      for (const field of FIELDS) {
        const writes = actions.filter((a) => field in a.values);
        if (!writes.length) continue;
        const right = writes.filter((w) => !writes.some((later) => known.get(later) === "yes" && later.sure.has(w) && !later.empty.includes(field)));
        for (const row of shown) {
          if (!right.some((w) => same(field, w.values[field], row[field]))) {
            out.push({ key, kind: "change lost", text: `${title} on ${phone}: ${field} is ${show(field, row[field])}, it should be ${[...new Set(right.map((w) => show(field, w.values[field])))].join(" or ")}` });
            break;
          }
        }
      }
    }
    return out;
  }
}

/** Two phones that are both up to date have to show the same. */
export function differences(a, rowsA, b, rowsB, titles) {
  const out = [];
  for (const key of new Set([...rowsA.keys(), ...rowsB.keys()])) {
    const x = rowsA.get(key) ?? [], y = rowsB.get(key) ?? [];
    const title = titles.get(key) ?? key;
    if (x.length !== y.length) { out.push({ key, kind: "phones differ", text: `${title} is on ${a} ${x.length} times and on ${b} ${y.length} times` }); continue; }
    for (const field of FIELDS) {
      if (x[0] && !same(field, x[0][field], y[0][field])) out.push({ key, kind: "phones differ", text: `${title}: ${field} is ${show(field, x[0][field])} on ${a} and ${show(field, y[0][field])} on ${b}` });
    }
  }
  return out;
}
