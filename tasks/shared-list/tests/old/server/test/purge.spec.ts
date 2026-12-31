import { type Mutation, type Stamp, newId } from "@listo/shared";
import { describe, expect, it } from "vitest";
import { openDatabase } from "../src/db/index.js";
import { migrate } from "../src/db/migrate.js";
import { applyPush, pull } from "../src/sync/apply.js";
import { purge } from "../src/sync/purge.js";
import * as store from "../src/sync/store.js";
import type { Db } from "../src/db/index.js";

const DAY = 86_400_000;
const T0 = 1_000_000_000;

function setup(): { db: Db } {
  const db = openDatabase(":memory:");
  migrate(db);
  return { db };
}
const stamp = (at: number, by = "A"): Stamp => ({ at, by });
function push(db: Db, m: Mutation[], now: number) {
  return applyPush(db, { clientId: "A", mutations: m }, now);
}
const oplogCount = (db: Db) => (db.prepare("SELECT count(*) AS n FROM oplog").get() as { n: number }).n;

describe("purge — old changes", () => {
  it("drops old changes and deleted rows, and makes a phone that is behind fetch everything", () => {
    const { db } = setup();
    const id = "item-1";
    push(db, [{ mutationId: newId(), entity: "item", entityId: id, fields: [{ field: "name", value: "Lait", stamp: stamp(10) }] }], T0);
    push(db, [{ mutationId: newId(), entity: "item", entityId: id, fields: [], deleted: { stamp: stamp(20) } }], T0);
    const delSeq = store.maxSeq(db);

    const r = purge(db, { retentionDays: 90, now: T0 + 91 * DAY });

    expect(r.oplogDeleted).toBeGreaterThan(0);
    expect(oplogCount(db)).toBe(0);
    expect(db.prepare("SELECT * FROM items WHERE id = ?").get(id)).toBeUndefined();
    expect(db.prepare("SELECT count(*) AS n FROM field_stamps").get()).toEqual({ n: 0 });
    expect(r.oplogMinSeq).toBe(delSeq);

    expect(pull(db, 0, 1).resetRequired).toBe(true);
  });

  it("keeps recent changes", () => {
    const { db } = setup();
    push(db, [{ mutationId: newId(), entity: "item", entityId: "i", fields: [{ field: "name", value: "Pain", stamp: stamp(10) }] }], T0);
    const r = purge(db, { retentionDays: 90, now: T0 + DAY }); // only 1 day old
    expect(r.oplogDeleted).toBe(0);
    expect(oplogCount(db)).toBe(1);
  });

  it("caps purchase history per product", () => {
    const { db } = setup();
    const id = "item-1";
    push(db, [{ mutationId: newId(), entity: "item", entityId: id, fields: [{ field: "catalogId", value: "milk", stamp: stamp(1) }] }], T0);
    // Three 0→1 transitions (check / uncheck / check / uncheck / check) → 3 history rows.
    let w = 10;
    for (let i = 0; i < 3; i++) {
      push(db, [{ mutationId: newId(), entity: "item", entityId: id, fields: [{ field: "checked", value: true, stamp: stamp(w++) }] }], T0);
      push(db, [{ mutationId: newId(), entity: "item", entityId: id, fields: [{ field: "checked", value: false, stamp: stamp(w++) }] }], T0);
    }
    expect(store.suggestions(db, 10)[0]?.count).toBe(3);

    const r = purge(db, { retentionDays: 90, now: T0, historyPerCatalog: 2 });
    expect(r.historyDeleted).toBe(1);
    expect(store.suggestions(db, 10)[0]?.count).toBe(2);
  });
});
