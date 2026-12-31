// Turns one version of the app into two files that run without a browser: the server and the phone side.
// Runs without rights, because it reads files the model wrote.
import { createRequire } from "node:module";
import { join } from "node:path";

const [app, modules, out] = process.argv.slice(2);
const { build } = createRequire(join(modules, "node_modules/.pnpm/node_modules/x.js"))("esbuild");
const sqlite = createRequire(join(modules, "server/package.json")).resolve("better-sqlite3");
const common = {
  bundle: true,
  format: "esm",
  logLevel: "error",
  nodePaths: [join(modules, "node_modules"), join(modules, "server/node_modules"), join(modules, "web/node_modules"), join(modules, "shared/node_modules")],
  alias: { "@listo/shared": join(app, "shared/src/index.ts"), "@": join(app, "web/src") },
  define: { "import.meta.env": "{}" },
  loader: { ".vue": "empty", ".css": "empty", ".svg": "text", ".png": "empty" },
};
await build({
  ...common,
  entryPoints: [join(app, "server/src/index.ts")],
  outfile: join(out, "server.mjs"),
  platform: "node",
  target: "node22",
  alias: { ...common.alias, "better-sqlite3": sqlite },
  external: [sqlite],
});
await build({
  ...common,
  stdin: {
    contents: `
      export { ListoDB } from "@/db/dexie";
      export { loadClientClock } from "@/sync/clock";
      export { SyncEngine } from "@/sync/engine";
      export { createApi } from "@/api/http";
      export * as mutations from "@/sync/mutations";
      export * as queries from "@/db/queries";`,
    resolveDir: join(app, "web"),
  },
  outfile: join(out, "phone.mjs"),
  platform: "browser",
  target: "es2022",
});
