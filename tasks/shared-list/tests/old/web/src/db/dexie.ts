import Dexie, { type Table } from "dexie";
import type { EntityKind, FieldChange, Locale, Stamp } from "@listo/shared";

/**
 * What this phone has. Every view reads from here (see queries.ts), via liveQuery.
 * Booleans are stored as 0/1 so they can be indexed.
 */
export interface LocalList {
  id: string;
  name: string;
  rank: string;
  deleted: 0 | 1;
  deletedStamp: string | null;
}

export interface LocalItem {
  id: string;
  listId: string;
  catalogId: string | null;
  name: string;
  qtyText: string | null;
  qty: number | null;
  unitKey: string | null;
  checked: 0 | 1;
  checkedAt: number | null;
  addedBy: string | null;
  note: string | null;
  rank: string;
  deleted: 0 | 1;
  deletedStamp: string | null;
}

export interface LocalCategory {
  id: string;
  sortOrder: number;
  icon: string | null;
  deleted: 0 | 1;
  deletedStamp: string | null;
}

export interface LocalCatalogItem {
  id: string;
  key: string | null;
  normalizedName: string;
  displayName: string;
  locale: Locale;
  categoryKey: string | null;
  defaultUnitKey: string | null;
  useCount: number;
  deleted: 0 | 1;
  deletedStamp: string | null;
}

export interface LocalCard {
  id: string;
  label: string;
  code: string;
  format: string;
  color: string | null;
  rank: string;
  deleted: 0 | 1;
  deletedStamp: string | null;
}

/** When a field was last changed. */
export interface LocalFieldStamp {
  /** `${entity}|${entityId}|${field}` */
  id: string;
  entity: EntityKind;
  entityId: string;
  field: string;
  stamp: string;
}

export interface OutboxEntry {
  /** Numbered by the database. */
  localSeq?: number;
  mutationId: string;
  entity: EntityKind;
  entityId: string;
  fields: FieldChange[];
  deleted?: { stamp: Stamp };
}

export interface MetaEntry {
  key: string;
  value: unknown;
}

export class ListoDB extends Dexie {
  lists!: Table<LocalList, string>;
  items!: Table<LocalItem, string>;
  categories!: Table<LocalCategory, string>;
  catalog!: Table<LocalCatalogItem, string>;
  cards!: Table<LocalCard, string>;
  fieldStamps!: Table<LocalFieldStamp, string>;
  outbox!: Table<OutboxEntry, number>;
  meta!: Table<MetaEntry, string>;

  constructor(name = "listo") {
    super(name);
    this.version(1).stores({
      lists: "id, rank, deleted",
      items: "id, listId, [listId+deleted], deleted",
      categories: "id, sortOrder",
      catalog: "id, normalizedName, deleted",
      fieldStamps: "id, [entity+entityId]",
      outbox: "++localSeq",
      meta: "key",
    });
    // v2 adds the synced loyalty-cards store (existing stores carry over).
    this.version(2).stores({
      cards: "id, rank, deleted",
    });
  }
}

export type EntityTable = Table<{ id: string; deleted: 0 | 1; deletedStamp: string | null }, string>;

export function tableForEntity(db: ListoDB, entity: EntityKind): EntityTable {
  switch (entity) {
    case "list":
      return db.lists as unknown as EntityTable;
    case "item":
      return db.items as unknown as EntityTable;
    case "category":
      return db.categories as unknown as EntityTable;
    case "catalog":
      return db.catalog as unknown as EntityTable;
    case "card":
      return db.cards as unknown as EntityTable;
  }
}

let singleton: ListoDB | null = null;
export function db(): ListoDB {
  if (!singleton) singleton = new ListoDB();
  return singleton;
}
