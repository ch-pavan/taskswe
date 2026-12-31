import { type EntityKind, type FieldChange, newId, normalizeName } from "@listo/shared";
import { type ListoDB, type LocalItem, tableForEntity } from "../db/dexie.js";
import { itemsOn } from "../db/queries.js";
import type { ClientClock } from "./clock.js";
import { applyChange } from "./local-store.js";
import { enqueue } from "./outbox.js";

/** Make one change: show it on this phone right away, and queue it for the server. */
async function commit(
  db: ListoDB,
  clock: ClientClock,
  entity: EntityKind,
  entityId: string,
  values: Record<string, unknown>,
  opts: { deleted?: boolean } = {},
): Promise<void> {
  await db.transaction("rw", tableForEntity(db, entity), db.fieldStamps, db.outbox, async () => {
    const stamp = clock.now();
    const change = {
      entity,
      entityId,
      fields: Object.entries(values).map(([field, value]): FieldChange => ({ field, value, stamp })),
      ...(opts.deleted ? { deleted: { stamp } } : {}),
    };
    await applyChange(db, change);
    await enqueue(db, { mutationId: newId(), ...change });
  });
}

// ── Lists ────────────────────────────────────────────────────────────────────

export async function createList(db: ListoDB, clock: ClientClock, input: { name: string; rank: string }): Promise<string> {
  const id = newId();
  await commit(db, clock, "list", id, { name: input.name, rank: input.rank });
  return id;
}

export async function renameList(db: ListoDB, clock: ClientClock, id: string, name: string): Promise<void> {
  await commit(db, clock, "list", id, { name });
}

export async function deleteList(db: ListoDB, clock: ClientClock, id: string): Promise<void> {
  await commit(db, clock, "list", id, {}, { deleted: true });
}

// ── Items ────────────────────────────────────────────────────────────────────

export interface AddItemInput {
  listId: string;
  name: string;
  rank: string;
  catalogId?: string | null;
  qty?: number | null;
  unitKey?: string | null;
  addedBy?: string | null;
}

export async function addItem(db: ListoDB, clock: ClientClock, input: AddItemInput): Promise<string> {
  const id = newId();
  await commit(db, clock, "item", id, {
    listId: input.listId,
    name: input.name,
    rank: input.rank,
    catalogId: input.catalogId ?? null,
    qty: input.qty ?? null,
    unitKey: input.unitKey ?? null,
    checked: false,
    checkedAt: null,
    addedBy: input.addedBy ?? null,
  });
  return id;
}

export async function setChecked(db: ListoDB, clock: ClientClock, id: string, checked: boolean): Promise<void> {
  await commit(db, clock, "item", id, { checked, checkedAt: checked ? Date.now() : null });
}

export async function setQty(db: ListoDB, clock: ClientClock, id: string, qty: number | null): Promise<void> {
  await commit(db, clock, "item", id, { qty });
}

export async function setQtyText(db: ListoDB, clock: ClientClock, id: string, qtyText: string | null): Promise<void> {
  const value = qtyText && qtyText.trim() ? qtyText.trim() : null;
  await commit(db, clock, "item", id, { qtyText: value });
}

export async function setItemFields(
  db: ListoDB,
  clock: ClientClock,
  id: string,
  fields: Partial<Pick<LocalItem, "name" | "qty" | "unitKey" | "note" | "rank">>,
): Promise<void> {
  await commit(db, clock, "item", id, fields as Record<string, unknown>);
}

export async function deleteItem(db: ListoDB, clock: ClientClock, id: string): Promise<void> {
  await commit(db, clock, "item", id, {}, { deleted: true });
}

export async function clearChecked(db: ListoDB, clock: ClientClock, listId: string): Promise<void> {
  for (const item of await itemsOn(db, listId)) {
    if (item.checked === 1) await deleteItem(db, clock, item.id);
  }
}

// ── Catalog (user entries; the system seed lives in a JSON asset) ──

export interface UpsertCatalogInput {
  catalogId: string;
  displayName: string;
  normalizedName: string;
  locale: string;
  categoryKey?: string | null;
  defaultUnitKey?: string | null;
}

/** Remember a free-text product as a user catalog entry so it autocompletes next time. */
export async function upsertCatalogEntry(db: ListoDB, clock: ClientClock, input: UpsertCatalogInput): Promise<void> {
  const existing = await db.catalog.get(input.catalogId);
  if (existing && existing.deleted === 0) return;
  await commit(db, clock, "catalog", input.catalogId, {
    displayName: input.displayName,
    normalizedName: input.normalizedName,
    locale: input.locale,
    categoryKey: input.categoryKey ?? null,
    defaultUnitKey: input.defaultUnitKey ?? null,
    useCount: 0,
  });
}

/**
 * Set the aisle of a product (by catalogId). Stored on the catalog entry, so it
 * sticks for next time and applies to every item of that product. Creates a user
 * override row for a seed product (id = seed key) the first time.
 */
export async function setCatalogCategory(
  db: ListoDB,
  clock: ClientClock,
  input: { catalogId: string; displayName: string; locale: string; categoryKey: string | null },
): Promise<void> {
  await commit(db, clock, "catalog", input.catalogId, {
    displayName: input.displayName,
    normalizedName: normalizeName(input.displayName),
    locale: input.locale,
    categoryKey: input.categoryKey,
  });
}

/** Persist a custom aisle ordering. */
export async function setCategorySortOrders(
  db: ListoDB,
  clock: ClientClock,
  entries: { key: string; sortOrder: number }[],
): Promise<void> {
  for (const e of entries) {
    await commit(db, clock, "category", e.key, { sortOrder: e.sortOrder });
  }
}

// ── Loyalty cards ───────────────────────────────────

export interface AddCardInput {
  label: string;
  code: string;
  format?: string;
  color?: string | null;
  rank: string;
}

export async function addCard(db: ListoDB, clock: ClientClock, input: AddCardInput): Promise<string> {
  const id = newId();
  await commit(db, clock, "card", id, {
    label: input.label,
    code: input.code,
    format: input.format ?? "auto",
    color: input.color ?? null,
    rank: input.rank,
  });
  return id;
}

export async function updateCard(
  db: ListoDB,
  clock: ClientClock,
  id: string,
  fields: Partial<{ label: string; code: string; format: string; color: string | null; rank: string }>,
): Promise<void> {
  await commit(db, clock, "card", id, fields as Record<string, unknown>);
}

export async function deleteCard(db: ListoDB, clock: ClientClock, id: string): Promise<void> {
  await commit(db, clock, "card", id, {}, { deleted: true });
}
