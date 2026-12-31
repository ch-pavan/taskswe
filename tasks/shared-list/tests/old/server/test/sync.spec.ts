import { type Mutation, type Stamp, newId } from "@listo/shared";
import { describe, expect, it } from "vitest";
import { applyPush, pull, snapshot } from "../src/sync/apply.js";
import * as store from "../src/sync/store.js";
import { makeTestDb } from "./helpers.js";

const NOW = 1_760_000_000_000;
const at = (ms: number, by = "A"): Stamp => ({ at: NOW + ms, by });

function mutation(entityId: string, values: Record<string, unknown>, stamp: Stamp, deleted = false): Mutation {
  return {
    mutationId: newId(),
    entity: "item",
    entityId,
    fields: Object.entries(values).map(([field, value]) => ({ field, value, stamp })),
    ...(deleted ? { deleted: { stamp } } : {}),
  };
}

const item = (db: ReturnType<typeof makeTestDb>, id: string) => snapshot(db).items.find((i) => i.id === id);

describe("push", () => {
  it("stores what a phone sends and numbers the change", () => {
    const db = makeTestDb();
    const { response, changes } = applyPush(db, { clientId: "A", mutations: [mutation("i", { name: "Lait" }, at(1))] }, NOW);
    expect(response.results[0]?.status).toBe("applied");
    expect(changes[0]).toMatchObject({ seq: 1, entityId: "i", origin: "A" });
    expect(item(db, "i")?.fields.name).toBe("Lait");
  });

  it("applies the same mutation only once", () => {
    const db = makeTestDb();
    const m = mutation("i", { name: "Lait" }, at(1));
    applyPush(db, { clientId: "A", mutations: [m] }, NOW);
    const again = applyPush(db, { clientId: "A", mutations: [m] }, NOW);
    expect(again.response.results[0]?.status).toBe("duplicate");
    expect(again.changes).toEqual([]);
  });

  it("keeps changes to different fields apart", () => {
    const db = makeTestDb();
    applyPush(db, { clientId: "A", mutations: [mutation("i", { name: "Lait", checked: false }, at(1))] }, NOW);
    applyPush(db, { clientId: "A", mutations: [mutation("i", { checked: true }, at(5))] }, NOW);
    applyPush(db, { clientId: "B", mutations: [mutation("i", { qtyText: "2 L" }, at(3, "B"))] }, NOW);
    expect(item(db, "i")?.fields).toMatchObject({ name: "Lait", checked: true, qtyText: "2 L" });
  });

  it("deletes", () => {
    const db = makeTestDb();
    applyPush(db, { clientId: "A", mutations: [mutation("i", { name: "Lait" }, at(1)), mutation("i", {}, at(2), true)] }, NOW);
    expect(item(db, "i")?.deleted).toBe(true);
  });
});

describe("pull", () => {
  it("hands over the changes after a cursor, then nothing", () => {
    const db = makeTestDb();
    applyPush(db, { clientId: "A", mutations: [mutation("i", { name: "Lait" }, at(1)), mutation("j", { name: "Pain" }, at(2))] }, NOW);
    const first = pull(db, 1, 1);
    expect(first.changes.map((c) => c.entityId)).toEqual(["j"]);
    expect(pull(db, first.cursor, 1).changes).toEqual([]);
  });

  it("asks for a full fetch after a backup was restored", () => {
    expect(pull(makeTestDb(), 0, 99).resetRequired).toBe(true);
  });
});

describe("suggestions", () => {
  it("counts how often a product was ticked off", () => {
    const db = makeTestDb();
    applyPush(db, { clientId: "A", mutations: [mutation("i", { catalogId: "milk", checked: false }, at(1))] }, NOW);
    applyPush(db, { clientId: "A", mutations: [mutation("i", { checked: true }, at(2))] }, NOW);
    expect(store.suggestions(db, 5)).toMatchObject([{ catalogId: "milk", count: 1 }]);
  });
});
