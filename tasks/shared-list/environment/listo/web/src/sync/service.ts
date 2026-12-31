import { liveQuery } from "dexie";
import { api } from "@/api/http";
import { type ListoDB, db } from "@/db/dexie";
import { type ClientClock, loadClientClock } from "./clock";
import { SyncEngine } from "./engine";
import type { SyncStatus } from "./engine";
import { pendingCount } from "./outbox";

/** One database, clock and engine for the whole app, set up after signing in. */
let _clock: ClientClock | null = null;
let _engine: SyncEngine | null = null;
let _outbox: { unsubscribe(): void } | null = null;

export async function initSync(onStatus: (s: SyncStatus) => void): Promise<void> {
  if (_engine) return;
  _clock = await loadClientClock(db());
  const engine = new SyncEngine({ db: db(), clock: _clock, api, onStatus });
  _engine = engine;
  engine.start();

  // Send changes as soon as they are made.
  _outbox = liveQuery(() => pendingCount(db())).subscribe((n) => {
    if (n > 0) void engine.syncOnce();
  });
}

export function teardownSync(): void {
  _outbox?.unsubscribe();
  _outbox = null;
  _engine?.stop();
  _engine = null;
  _clock = null;
}

export function database(): ListoDB {
  return db();
}

export function clock(): ClientClock {
  if (!_clock) throw new Error("sync not initialized");
  return _clock;
}

export function isReady(): boolean {
  return _clock !== null;
}
