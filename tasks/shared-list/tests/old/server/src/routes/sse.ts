import { SSE_HEARTBEAT_MS, type Change, type SSEEvent } from "@listo/shared";
import type { Hono } from "hono";
import { streamSSE } from "hono/streaming";
import { requireAuth } from "../middleware/auth.js";
import { SignalQueue } from "../sync/sse-hub.js";
import * as store from "../sync/store.js";
import type { SseHub } from "../sync/sse-hub.js";
import type { AppEnv, RouteContext } from "../types.js";

/**
 * Live updates over Server-Sent Events, so that a change shows up on the other
 * phone at once. A heartbeat comment keeps proxies from closing the stream.
 */
export function registerSseRoutes(app: Hono<AppEnv>, ctx: RouteContext, hub: SseHub): void {
  app.get("/api/sync/stream", requireAuth(ctx), (c) => {
    c.header("X-Accel-Buffering", "no"); // reverse proxies must not buffer this
    c.header("Cache-Control", "no-cache, no-transform");

    const queue = new SignalQueue<Change>();
    const unsub = hub.add({ enqueue: (ch) => queue.push(ch) });

    return streamSSE(c, async (stream) => {
      let aborted = false;
      stream.onAbort(() => {
        aborted = true;
        unsub();
      });
      const writeEvent = (event: SSEEvent) => stream.writeSSE({ data: JSON.stringify(event) });

      try {
        await writeEvent({ type: "hello", epoch: store.getMeta(ctx.db).epoch });
        while (!aborted) {
          const changes = await queue.drain(SSE_HEARTBEAT_MS);
          if (aborted) break;
          if (changes.length === 0) {
            await stream.write(": ping\n\n");
            continue;
          }
          for (const change of changes) await writeEvent({ type: "change", change });
        }
      } finally {
        unsub();
      }
    });
  });
}
