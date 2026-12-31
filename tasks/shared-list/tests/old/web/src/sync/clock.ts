import { type Stamp, newId } from "@listo/shared";
import type { ListoDB } from "../db/dexie.js";
import { getMeta, setMeta } from "./local-store.js";

/** Stamps the changes made on this phone. */
export interface ClientClock {
  /** This phone's id. */
  readonly clientId: string;
  now(): Stamp;
}

/** `phoneTime` is the phone's own clock. */
export async function loadClientClock(db: ListoDB, phoneTime: () => number = Date.now): Promise<ClientClock> {
  let clientId = await getMeta<string | null>(db, "clientId", null);
  if (!clientId) {
    clientId = newId();
    await setMeta(db, "clientId", clientId);
  }
  const by = clientId;
  return { clientId: by, now: () => ({ at: phoneTime(), by }) };
}
