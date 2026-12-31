import type { Cursor, Mutation, SSEEvent } from "@listo/shared";
import type { SyncApi } from "../api/http.js";
import type { ListoDB, OutboxEntry } from "../db/dexie.js";
import type { ClientClock } from "./clock.js";
import { applyChange, applyChanges, applySnapshot, getMeta, setMeta } from "./local-store.js";
import { clearOutbox, pending, pendingCount } from "./outbox.js";

export type SyncState = "idle" | "syncing" | "offline";

export interface SyncStatus {
  state: SyncState;
  pending: number;
  leader: boolean;
}

const START: Cursor = { seq: 0, epoch: 1 };

function toMutation(e: OutboxEntry): Mutation {
  return {
    mutationId: e.mutationId,
    entity: e.entity,
    entityId: e.entityId,
    fields: e.fields,
    ...(e.deleted ? { deleted: e.deleted } : {}),
  };
}

export interface SyncEngineDeps {
  db: ListoDB;
  clock: ClientClock;
  api: SyncApi;
  onStatus?: (status: SyncStatus) => void;
}

/** Keeps the lists on this phone and on the server the same. */
export class SyncEngine {
  private readonly db: ListoDB;
  private readonly clock: ClientClock;
  private readonly api: SyncApi;
  private readonly onStatus?: (status: SyncStatus) => void;

  private leader = false;
  private state: SyncState = "idle";
  private abort = new AbortController();
  private es: EventSource | null = null;

  constructor(deps: SyncEngineDeps) {
    this.db = deps.db;
    this.clock = deps.clock;
    this.api = deps.api;
    this.onStatus = deps.onStatus;
  }

  private async cursor(): Promise<Cursor> {
    return getMeta<Cursor>(this.db, "cursor", START);
  }

  private async setCursor(cursor: Cursor): Promise<void> {
    await setMeta(this.db, "cursor", cursor);
  }

  private async emitStatus(state: SyncState): Promise<void> {
    this.state = state;
    this.onStatus?.({ state, pending: await pendingCount(this.db), leader: this.leader });
  }

  /** Send the changes made on this phone. */
  async flush(): Promise<void> {
    const entries = await pending(this.db);
    if (entries.length === 0) return;
    const res = await this.api.push({ clientId: this.clock.clientId, mutations: entries.map(toMutation) });
    await clearOutbox(this.db);
    // The changes we just sent don't have to come back.
    await this.setCursor({ seq: res.cursor, epoch: res.epoch });
  }

  /** Fetch the changes this phone doesn't have yet. */
  async pull(): Promise<void> {
    for (;;) {
      const cursor = await this.cursor();
      const res = await this.api.pull(cursor.seq, cursor.epoch);
      if (res.resetRequired) {
        await this.fullResync();
        return;
      }
      await applyChanges(this.db, res.changes);
      await this.setCursor({ seq: res.cursor, epoch: res.epoch });
      if (res.changes.length === 0) return;
    }
  }

  /** Fetch everything. */
  async fullResync(): Promise<void> {
    await applySnapshot(this.db, await this.api.snapshot());
  }

  /** Send, then fetch. */
  async syncOnce(): Promise<void> {
    await this.emitStatus("syncing");
    try {
      await this.flush();
      await this.pull();
      await this.emitStatus("idle");
    } catch {
      await this.emitStatus("offline"); // tried again later
    }
  }

  /** Handle one message of the live stream. */
  async applyEvent(ev: SSEEvent): Promise<void> {
    const cursor = await this.cursor();
    if (ev.type === "hello") {
      if (ev.epoch !== cursor.epoch) await this.fullResync();
      return;
    }
    await applyChange(this.db, ev.change);
    await this.setCursor({ seq: ev.change.seq, epoch: cursor.epoch });
    void this.emitStatus(this.state);
  }

  // ── In the browser ─────────────────────────────────────────────────────────

  start(): void {
    void this.syncOnce();
    if (typeof window !== "undefined") {
      window.addEventListener("online", this.handleOnline);
      window.addEventListener("offline", this.handleOffline);
    }
    this.becomeLeader();
  }

  stop(): void {
    this.abort.abort();
    this.es?.close();
    this.es = null;
    if (typeof window !== "undefined") {
      window.removeEventListener("online", this.handleOnline);
      window.removeEventListener("offline", this.handleOffline);
    }
  }

  private handleOnline = (): void => {
    void this.syncOnce();
  };

  private handleOffline = (): void => {
    void this.emitStatus("offline");
  };

  private becomeLeader(): void {
    const locks = typeof navigator !== "undefined" ? navigator.locks : undefined;
    if (locks?.request) {
      // With several tabs open, only the one holding the lock keeps the live stream.
      locks
        .request("listo-sync-leader", { signal: this.abort.signal }, () => this.runLeader())
        .catch(() => {
          /* aborted on stop */
        });
    } else {
      void this.runLeader();
    }
  }

  private async runLeader(): Promise<void> {
    this.leader = true;
    await this.syncOnce();
    this.openStream();
    // Keep the lock until stop().
    await new Promise<void>((resolve) => {
      if (this.abort.signal.aborted) resolve();
      else this.abort.signal.addEventListener("abort", () => resolve(), { once: true });
    });
    this.leader = false;
  }

  private openStream(): void {
    if (this.abort.signal.aborted || typeof EventSource === "undefined") return;
    const es = new EventSource("/api/sync/stream", { withCredentials: true });
    this.es = es;
    let last: Promise<void> = Promise.resolve();
    es.onopen = () => void this.emitStatus("idle");
    es.onmessage = (e) => {
      // One after the other, in the order they arrive.
      last = last.then(() => this.applyEvent(JSON.parse(e.data) as SSEEvent)).catch((err) => console.error("live update", err));
    };
    es.onerror = () => void this.emitStatus("offline");
  }
}
