import { type FieldChange, type SnapshotEntity, type Stamp, formatStamp, parseStamp } from "@listo/shared";
import type { Db } from "../db/index.js";
import { type EntitySpec, type FieldSpec, coerce } from "./entities.js";

export function ensureRow(db: Db, spec: EntitySpec, id: string): void {
  db.prepare(`INSERT OR IGNORE INTO ${spec.table} (id) VALUES (?)`).run(id);
}

/** When the row was deleted, or null if it wasn't. */
export function getDeletion(db: Db, spec: EntitySpec, id: string): Stamp | null {
  const row = db.prepare(`SELECT deleted, deleted_stamp FROM ${spec.table} WHERE id = ?`).get(id) as
    | { deleted: number; deleted_stamp: string | null }
    | undefined;
  return row?.deleted && row.deleted_stamp ? parseStamp(row.deleted_stamp) : null;
}

/** Deleted rows stay in the table, marked as deleted, until the purge. */
export function setDeletion(db: Db, spec: EntitySpec, id: string, stamp: Stamp | null): void {
  db.prepare(`UPDATE ${spec.table} SET deleted = ?, deleted_stamp = ? WHERE id = ?`).run(
    stamp ? 1 : 0,
    stamp ? formatStamp(stamp) : null,
    id,
  );
}

export function setColumn(db: Db, spec: EntitySpec, id: string, field: FieldSpec, value: unknown): void {
  db.prepare(`UPDATE ${spec.table} SET ${field.col} = ? WHERE id = ?`).run(coerce(value, field.kind), id);
}

export function setUpdatedSeq(db: Db, spec: EntitySpec, id: string, seq: number): void {
  db.prepare(`UPDATE ${spec.table} SET updated_seq = ? WHERE id = ?`).run(seq, id);
}

export function getFieldStamp(db: Db, entity: string, id: string, field: string): Stamp | null {
  const row = db
    .prepare(`SELECT stamp FROM field_stamps WHERE entity = ? AND entity_id = ? AND field = ?`)
    .get(entity, id, field) as { stamp: string } | undefined;
  return row ? parseStamp(row.stamp) : null;
}

export function newestFieldStamp(db: Db, entity: string, id: string): Stamp | null {
  const row = db.prepare(`SELECT MAX(stamp) AS stamp FROM field_stamps WHERE entity = ? AND entity_id = ?`).get(entity, id) as {
    stamp: string | null;
  };
  return row.stamp ? parseStamp(row.stamp) : null;
}

export function setFieldStamp(db: Db, entity: string, id: string, field: string, stamp: Stamp): void {
  db.prepare(
    `INSERT INTO field_stamps (entity, entity_id, field, stamp) VALUES (?, ?, ?, ?)
     ON CONFLICT(entity, entity_id, field) DO UPDATE SET stamp = excluded.stamp`,
  ).run(entity, id, field, formatStamp(stamp));
}

export interface OplogInsert {
  mutationId: string;
  entity: string;
  entityId: string;
  fields: FieldChange[];
  deletedStamp: Stamp | null;
  origin: string;
  now: number;
}

/** Add a change to the log and return its number. */
export function appendOplog(db: Db, op: OplogInsert): number {
  const info = db
    .prepare(
      `INSERT INTO oplog (mutation_id, entity, entity_id, fields, deleted_stamp, origin, created_at)
       VALUES (?, ?, ?, ?, ?, ?, ?)`,
    )
    .run(
      op.mutationId,
      op.entity,
      op.entityId,
      JSON.stringify(op.fields),
      op.deletedStamp ? formatStamp(op.deletedStamp) : null,
      op.origin,
      op.now,
    );
  return Number(info.lastInsertRowid);
}

export function wasApplied(db: Db, mutationId: string): boolean {
  return db.prepare(`SELECT 1 FROM applied_mutations WHERE mutation_id = ?`).get(mutationId) !== undefined;
}

export function recordApplied(db: Db, mutationId: string, now: number): void {
  db.prepare(`INSERT INTO applied_mutations (mutation_id, applied_at) VALUES (?, ?)`).run(mutationId, now);
}

export interface SyncMeta {
  epoch: number;
  oplogMinSeq: number;
}

export function getMeta(db: Db): SyncMeta {
  const row = db.prepare(`SELECT epoch, oplog_min_seq FROM sync_meta WHERE id = 1`).get() as {
    epoch: number;
    oplog_min_seq: number;
  };
  return { epoch: row.epoch, oplogMinSeq: row.oplog_min_seq };
}

export function maxSeq(db: Db): number {
  const row = db.prepare(`SELECT COALESCE(MAX(seq), 0) AS m FROM oplog`).get() as { m: number };
  return row.m;
}

export interface OplogRow {
  seq: number;
  entity: string;
  entity_id: string;
  fields: string;
  deleted_stamp: string | null;
  origin: string;
}

export function readOplogSince(db: Db, since: number, limit: number): OplogRow[] {
  return db.prepare(`SELECT * FROM oplog WHERE seq > ? ORDER BY seq ASC LIMIT ?`).all(since, limit) as OplogRow[];
}

export function getItemChecked(db: Db, id: string): number {
  const row = db.prepare(`SELECT checked FROM items WHERE id = ?`).get(id) as { checked: number } | undefined;
  return row?.checked ?? 0;
}

export function recordPurchase(db: Db, itemId: string, origin: string, now: number): void {
  const row = db.prepare(`SELECT catalog_id, list_id, checked_at FROM items WHERE id = ?`).get(itemId) as
    | { catalog_id: string | null; list_id: string; checked_at: number | null }
    | undefined;
  if (!row?.catalog_id) return;
  db.prepare(
    `INSERT INTO purchase_history (catalog_id, list_id, checked_at, origin, created_at) VALUES (?, ?, ?, ?, ?)`,
  ).run(row.catalog_id, row.list_id, row.checked_at ?? now, origin, now);
}

export interface Suggestion {
  catalogId: string;
  count: number;
  lastAt: number;
}

/** Top products by frequency then recency. */
export function suggestions(db: Db, limit: number): Suggestion[] {
  return db
    .prepare(
      `SELECT catalog_id AS catalogId, COUNT(*) AS count, MAX(checked_at) AS lastAt
       FROM purchase_history GROUP BY catalog_id ORDER BY count DESC, lastAt DESC LIMIT ?`,
    )
    .all(limit) as Suggestion[];
}

export function readSnapshotEntities(db: Db, entity: string, spec: EntitySpec): SnapshotEntity[] {
  const rows = db.prepare(`SELECT * FROM ${spec.table}`).all() as Record<string, unknown>[];
  const stamps = db.prepare(`SELECT field, stamp FROM field_stamps WHERE entity = ? AND entity_id = ?`);
  return rows.map((row) => {
    const id = row.id as string;
    const fields: Record<string, unknown> = {};
    for (const [name, field] of Object.entries(spec.fields)) {
      const raw = row[field.col];
      fields[name] = field.kind === "bool" ? raw === 1 : (raw ?? null);
    }
    const fieldStamps: Record<string, Stamp> = {};
    for (const s of stamps.all(entity, id) as { field: string; stamp: string }[]) fieldStamps[s.field] = parseStamp(s.stamp);
    return {
      id,
      fields,
      fieldStamps,
      deleted: row.deleted === 1,
      deletedStamp: row.deleted_stamp ? parseStamp(row.deleted_stamp as string) : undefined,
    };
  });
}
