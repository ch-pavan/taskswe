import {
  type Change,
  type EntityKind,
  type FieldChange,
  type SnapshotResponse,
  type Stamp,
  formatStamp,
  isNewer,
  parseStamp,
} from "@listo/shared";
import { type ListoDB, tableForEntity } from "../db/dexie.js";

/** A change from the server, or one made on this phone. */
export type ChangeLike = Omit<Change, "seq" | "origin">;

type Row = Record<string, unknown> & { id: string; deleted: 0 | 1; deletedStamp: string | null };

function defaultRow(entity: EntityKind, id: string): Row {
  const base = { id, deleted: 0 as const, deletedStamp: null };
  switch (entity) {
    case "list":
      return { ...base, name: "", rank: "" };
    case "item":
      return {
        ...base,
        listId: "",
        catalogId: null,
        name: "",
        qtyText: null,
        qty: null,
        unitKey: null,
        checked: 0,
        checkedAt: null,
        addedBy: null,
        note: null,
        rank: "",
      };
    case "category":
      return { ...base, sortOrder: 0, icon: null };
    case "catalog":
      return {
        ...base,
        key: null,
        normalizedName: "",
        displayName: "",
        locale: "fr",
        categoryKey: null,
        defaultUnitKey: null,
        useCount: 0,
      };
    case "card":
      return { ...base, label: "", code: "", format: "auto", color: null, rank: "" };
  }
}

/** Booleans live as 0/1 in IndexedDB (so they can be indexed). */
function coerceField(field: string, value: unknown): unknown {
  if (field === "checked") return value ? 1 : 0;
  return value === undefined ? null : value;
}

const stampId = (entity: string, id: string, field: string) => `${entity}|${id}|${field}`;

/** Apply one change to what this phone has, the same way the server does. */
export async function applyChange(db: ListoDB, change: ChangeLike): Promise<void> {
  const table = tableForEntity(db, change.entity);
  await db.transaction("rw", table, db.fieldStamps, async () => {
    const existing = (await table.get(change.entityId)) as Row | undefined;
    const row = existing ?? defaultRow(change.entity, change.entityId);

    const stamps = await db.fieldStamps.where("[entity+entityId]").equals([change.entity, change.entityId]).toArray();
    const current = new Map(stamps.map((s) => [s.field, parseStamp(s.stamp)]));

    const applied: FieldChange[] = [];
    for (const fc of change.fields) {
      const last = current.get(fc.field);
      if (last && !isNewer(fc.stamp, last)) continue;
      row[fc.field] = coerceField(fc.field, fc.value);
      current.set(fc.field, fc.stamp);
      applied.push(fc);
    }
    await db.fieldStamps.bulkPut(
      applied.map((fc) => ({
        id: stampId(change.entity, change.entityId, fc.field),
        entity: change.entity,
        entityId: change.entityId,
        field: fc.field,
        stamp: formatStamp(fc.stamp),
      })),
    );

    if (change.deleted) {
      const { stamp } = change.deleted;
      if ([...current.values()].every((s) => isNewer(stamp, s))) {
        row.deleted = 1;
        row.deletedStamp = formatStamp(stamp);
      }
    } else if (row.deletedStamp) {
      const deletedAt: Stamp = parseStamp(row.deletedStamp);
      if (applied.some((fc) => isNewer(fc.stamp, deletedAt))) {
        row.deleted = 0;
        row.deletedStamp = null;
      }
    }

    await table.put(row);
  });
}

/** Apply changes from the server, in order. */
export async function applyChanges(db: ListoDB, changes: Change[]): Promise<void> {
  for (const change of changes) await applyChange(db, change);
}

/** Replace what this phone has with what the server has. */
export async function applySnapshot(db: ListoDB, snap: SnapshotResponse): Promise<void> {
  await db.transaction(
    "rw",
    [db.lists, db.items, db.categories, db.catalog, db.cards, db.fieldStamps, db.meta],
    async () => {
      await Promise.all([
        db.lists.clear(),
        db.items.clear(),
        db.categories.clear(),
        db.catalog.clear(),
        db.cards.clear(),
        db.fieldStamps.clear(),
      ]);
      await ingest(db, "list", snap.lists);
      await ingest(db, "item", snap.items);
      await ingest(db, "category", snap.categories);
      await ingest(db, "catalog", snap.catalog);
      await ingest(db, "card", snap.cards);
      await db.meta.put({ key: "cursor", value: { seq: snap.cursor, epoch: snap.epoch } });
    },
  );
}

async function ingest(db: ListoDB, entity: EntityKind, entities: SnapshotResponse["lists"]): Promise<void> {
  const table = tableForEntity(db, entity);
  for (const e of entities) {
    const row = defaultRow(entity, e.id);
    for (const [field, value] of Object.entries(e.fields)) row[field] = coerceField(field, value);
    row.deleted = e.deleted ? 1 : 0;
    row.deletedStamp = e.deletedStamp ? formatStamp(e.deletedStamp) : null;
    await table.put(row);
    for (const [field, stamp] of Object.entries(e.fieldStamps)) {
      await db.fieldStamps.put({ id: stampId(entity, e.id, field), entity, entityId: e.id, field, stamp: formatStamp(stamp) });
    }
  }
}

export async function getRow<T = Row>(db: ListoDB, entity: EntityKind, id: string): Promise<T | undefined> {
  return (await tableForEntity(db, entity).get(id)) as T | undefined;
}

export async function getMeta<T>(db: ListoDB, key: string, fallback: T): Promise<T> {
  const row = await db.meta.get(key);
  return row ? (row.value as T) : fallback;
}

export async function setMeta(db: ListoDB, key: string, value: unknown): Promise<void> {
  await db.meta.put({ key, value });
}
