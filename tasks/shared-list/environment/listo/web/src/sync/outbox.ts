import type { ListoDB, OutboxEntry } from "../db/dexie.js";

/** Changes made on this phone that still have to go to the server, oldest first. */
export type NewOutboxEntry = Omit<OutboxEntry, "localSeq">;

export async function enqueue(db: ListoDB, entry: NewOutboxEntry): Promise<void> {
  await db.outbox.add(entry);
}

export async function pending(db: ListoDB): Promise<OutboxEntry[]> {
  return db.outbox.orderBy("localSeq").toArray();
}

export async function pendingCount(db: ListoDB): Promise<number> {
  return db.outbox.count();
}

export async function clearOutbox(db: ListoDB): Promise<void> {
  await db.outbox.clear();
}
