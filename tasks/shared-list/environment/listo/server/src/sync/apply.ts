import {
  type Change,
  type EntityKind,
  type FieldChange,
  type Mutation,
  type MutationStatus,
  type PullResponse,
  type PushRequest,
  type PushResponse,
  type SnapshotResponse,
  type Stamp,
  isNewer,
  parseStamp,
} from "@listo/shared";
import type { Db } from "../db/index.js";
import { ENTITY_SPECS } from "./entities.js";
import * as store from "./store.js";

const PULL_PAGE = 500;

export interface ApplyResult {
  status: MutationStatus;
  change: Change | null;
}

/** Apply one change from a phone. Runs inside the transaction of {@link applyPush}. */
export function applyMutation(db: Db, clientId: string, mut: Mutation, now: number): ApplyResult {
  if (store.wasApplied(db, mut.mutationId)) return { status: "duplicate", change: null };

  const spec = ENTITY_SPECS[mut.entity];
  store.ensureRow(db, spec, mut.entityId);
  const before = store.getDeletion(db, spec, mut.entityId);
  const wasChecked = mut.entity === "item" ? store.getItemChecked(db, mut.entityId) : 0;

  // Per field, the newest change counts.
  const applied: FieldChange[] = [];
  for (const change of mut.fields) {
    const field = spec.fields[change.field];
    if (!field) continue;
    const current = store.getFieldStamp(db, mut.entity, mut.entityId, change.field);
    if (!current || isNewer(change.stamp, current)) {
      store.setColumn(db, spec, mut.entityId, field, change.value);
      store.setFieldStamp(db, mut.entity, mut.entityId, change.field, change.stamp);
      applied.push(change);
    }
  }

  // The same goes for deleting: whatever happened last counts.
  let deleted: { stamp: Stamp } | undefined;
  if (mut.deleted) {
    const last = store.newestFieldStamp(db, mut.entity, mut.entityId);
    if (!last || isNewer(mut.deleted.stamp, last)) {
      store.setDeletion(db, spec, mut.entityId, mut.deleted.stamp);
      deleted = mut.deleted;
    }
  } else if (before && applied.some((change) => isNewer(change.stamp, before))) {
    store.setDeletion(db, spec, mut.entityId, null);
  }

  // Ticking off a known product counts as buying it, for the suggestions.
  if (mut.entity === "item" && !deleted && wasChecked === 0) {
    if (applied.find((change) => change.field === "checked")?.value) store.recordPurchase(db, mut.entityId, clientId, now);
  }

  store.recordApplied(db, mut.mutationId, now);
  if (applied.length === 0 && !deleted) return { status: "applied", change: null };

  const seq = store.appendOplog(db, {
    mutationId: mut.mutationId,
    entity: mut.entity,
    entityId: mut.entityId,
    fields: applied,
    deletedStamp: deleted?.stamp ?? null,
    origin: clientId,
    now,
  });
  store.setUpdatedSeq(db, spec, mut.entityId, seq);

  return {
    status: "applied",
    change: {
      seq,
      entity: mut.entity,
      entityId: mut.entityId,
      fields: applied,
      ...(deleted ? { deleted } : {}),
      origin: clientId,
    },
  };
}

/** Apply everything a phone sent, or nothing if something goes wrong halfway. */
export function applyPush(db: Db, req: PushRequest, now: number): { response: PushResponse; changes: Change[] } {
  const results: PushResponse["results"] = [];
  const changes: Change[] = [];
  db.transaction(() => {
    for (const mut of req.mutations) {
      const r = applyMutation(db, req.clientId, mut, now);
      results.push({ mutationId: mut.mutationId, status: r.status });
      if (r.change) changes.push(r.change);
    }
  })();
  return { response: { results, cursor: store.maxSeq(db), epoch: store.getMeta(db).epoch }, changes };
}

export function pull(db: Db, since: number, epoch: number): PullResponse {
  const meta = store.getMeta(db);
  const latest = store.maxSeq(db);
  if (epoch !== meta.epoch || since < meta.oplogMinSeq) {
    return { changes: [], cursor: latest, epoch: meta.epoch, resetRequired: true };
  }
  const changes = store.readOplogSince(db, since, PULL_PAGE).map(oplogRowToChange);
  return { changes, cursor: changes.at(-1)?.seq ?? latest, epoch: meta.epoch, resetRequired: false };
}

export function snapshot(db: Db): SnapshotResponse {
  return {
    cursor: store.maxSeq(db),
    epoch: store.getMeta(db).epoch,
    lists: store.readSnapshotEntities(db, "list", ENTITY_SPECS.list),
    items: store.readSnapshotEntities(db, "item", ENTITY_SPECS.item),
    categories: store.readSnapshotEntities(db, "category", ENTITY_SPECS.category),
    catalog: store.readSnapshotEntities(db, "catalog", ENTITY_SPECS.catalog),
    cards: store.readSnapshotEntities(db, "card", ENTITY_SPECS.card),
  };
}

function oplogRowToChange(row: store.OplogRow): Change {
  return {
    seq: row.seq,
    entity: row.entity as EntityKind,
    entityId: row.entity_id,
    fields: JSON.parse(row.fields) as FieldChange[],
    ...(row.deleted_stamp ? { deleted: { stamp: parseStamp(row.deleted_stamp) } } : {}),
    origin: row.origin,
  };
}
