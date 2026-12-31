import type { PullResponse, PushRequest, PushResponse, SnapshotResponse, Stamp } from "@listo/shared";
import { afterEach, describe, expect, it } from "vitest";
import type { SyncApi } from "@/api/http";
import type { ListoDB } from "@/db/dexie";
import { itemsOn } from "@/db/queries";
import { loadClientClock } from "@/sync/clock";
import { SyncEngine } from "@/sync/engine";
import { applyChange } from "@/sync/local-store";
import { addCard, addItem, deleteItem, setCatalogCategory, setCategorySortOrders, setChecked, setQtyText, updateCard } from "@/sync/mutations";
import { pendingCount } from "@/sync/outbox";
import { cleanupDbs, freshDb } from "./db-helper";

afterEach(cleanupDbs);

const NOW = 1_760_000_000_000;
const at = (ms: number, by = "B"): Stamp => ({ at: NOW + ms, by });

class StubApi implements SyncApi {
  pushed: PushRequest[] = [];
  pulls: PullResponse[] = [];
  everything: SnapshotResponse = { cursor: 0, epoch: 1, lists: [], items: [], categories: [], catalog: [], cards: [] };

  async push(req: PushRequest): Promise<PushResponse> {
    this.pushed.push(req);
    return { results: req.mutations.map((m) => ({ mutationId: m.mutationId, status: "applied" })), cursor: 0, epoch: 1 };
  }
  async pull(since: number, epoch: number): Promise<PullResponse> {
    return this.pulls.shift() ?? { changes: [], cursor: since, epoch, resetRequired: false };
  }
  async snapshot(): Promise<SnapshotResponse> {
    return this.everything;
  }
}

async function phone(db: ListoDB = freshDb()) {
  let time = NOW;
  const clock = await loadClientClock(db, () => (time += 1000));
  const api = new StubApi();
  return { db, clock, api, engine: new SyncEngine({ db, clock, api }) };
}

describe("changes on this phone", () => {
  it("show up right away and are queued", async () => {
    const { db, clock } = await phone();
    const id = await addItem(db, clock, { listId: "l", name: "Lait", rank: "a", catalogId: "milk" });
    await setQtyText(db, clock, id, " 2 L ");
    await setChecked(db, clock, id, true);
    expect(await itemsOn(db, "l")).toMatchObject([{ id, name: "Lait", qtyText: "2 L", checked: 1 }]);
    await deleteItem(db, clock, id);
    expect(await itemsOn(db, "l")).toEqual([]);
    expect(await pendingCount(db)).toBe(4);
  });

  it("work for aisles, the order of aisles and cards", async () => {
    const { db, clock } = await phone();
    await setCatalogCategory(db, clock, { catalogId: "milk", displayName: "Lait", locale: "fr", categoryKey: "cremerie" });
    await setCategorySortOrders(db, clock, [{ key: "boissons", sortOrder: 3 }]);
    const card = await addCard(db, clock, { label: "Carrefour", code: "123", rank: "a" });
    await updateCard(db, clock, card, { label: "Carrefour Market" });
    expect((await db.catalog.get("milk"))?.categoryKey).toBe("cremerie");
    expect((await db.categories.get("boissons"))?.sortOrder).toBe(3);
    expect(await db.cards.get(card)).toMatchObject({ label: "Carrefour Market", format: "auto" });
  });
});

describe("SyncEngine", () => {
  it("sends what is queued", async () => {
    const { db, clock, api, engine } = await phone();
    await addItem(db, clock, { listId: "l", name: "Lait", rank: "a" });
    await engine.syncOnce();
    expect(api.pushed[0]?.mutations.length).toBe(1);
    expect(await pendingCount(db)).toBe(0);
  });

  it("keeps the queue when sending fails", async () => {
    const { db, clock, api, engine } = await phone();
    await addItem(db, clock, { listId: "l", name: "Lait", rank: "a" });
    api.push = () => Promise.reject(new Error("offline"));
    await engine.syncOnce();
    expect(await pendingCount(db)).toBe(1);
  });

  it("applies fetched and live changes", async () => {
    const { db, api, engine } = await phone();
    const fields = (name: string) => [
      { field: "listId", value: "l", stamp: at(1) },
      { field: "name", value: name, stamp: at(1) },
    ];
    api.pulls.push({
      changes: [{ seq: 1, entity: "item", entityId: "x", fields: fields("Pain"), origin: "B" }],
      cursor: 1,
      epoch: 1,
      resetRequired: false,
    });
    await engine.syncOnce();
    await engine.applyEvent({ type: "change", change: { seq: 2, entity: "item", entityId: "y", fields: fields("Riz"), origin: "B" } });
    expect((await itemsOn(db, "l")).map((i) => i.name).sort()).toEqual(["Pain", "Riz"]);
  });

  it("fetches everything when the server asks for it", async () => {
    const { db, api, engine } = await phone();
    api.pulls.push({ changes: [], cursor: 0, epoch: 2, resetRequired: true });
    api.everything = {
      ...api.everything,
      cursor: 7,
      epoch: 2,
      items: [{ id: "z", fields: { listId: "l", name: "Oeufs" }, fieldStamps: { name: at(3) }, deleted: false }],
    };
    await engine.syncOnce();
    expect(await itemsOn(db, "l")).toMatchObject([{ id: "z", name: "Oeufs" }]);
  });
});

describe("applyChange", () => {
  it("ignores an older change", async () => {
    const db = freshDb();
    const change = (value: string, ms: number) => ({ entity: "item" as const, entityId: "i", fields: [{ field: "name", value, stamp: at(ms) }] });
    await applyChange(db, change("new", 5));
    await applyChange(db, change("old", 1));
    expect((await db.items.get("i"))?.name).toBe("new");
  });
});
