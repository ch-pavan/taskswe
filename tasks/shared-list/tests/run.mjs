// node run.mjs OLD NEW MODULES RESULT [number of made-up stories] [workers] [only this story] [first number]
import { writeFileSync } from "node:fs";
import { Phone } from "./world.mjs";
import { Play, Failed } from "./play.mjs";
import { NAMES, WRITTEN, madeUp, random } from "./stories.mjs";

const [old, now, modules, result, count = "300", workers = "2", only, first = "1"] = process.argv.slice(2);
const STEPS = 30;
const stories = [
  ...Object.entries(WRITTEN).map(([name, story]) => ({ name, story })),
  ...Array.from({ length: Number(count) }, (_, i) => ({ name: `made up ${i + Number(first)}`, story: madeUp(random(i + Number(first)), STEPS) })),
].filter((s) => !only || s.name === only);
const results = {};
let next = 0;

async function work(w) {
  let phones = null;
  while (next < stories.length) {
    const { name, story } = stories[next++];
    phones ??= await Promise.all([...NAMES, "a new phone"].map((n) => Phone.start(n, modules)));
    const play = new Play({ name: `s${w}`, phones: phones.slice(0, 2), fresh: phones[2], versions: { old, now }, modules });
    try {
      await story(play);
      await play.finish();
      results[name] = null;
    } catch (e) {
      results[name] = { kind: e instanceof Failed ? e.kind : "error", text: String(e.message).slice(0, 600), ...(only ? { log: play.log, stack: e.stack } : {}) };
    }
    await play.end().catch(() => {});
    if (results[name]?.kind === "error") { phones.forEach((p) => p.stop()); phones = null; } // start clean after a crash
  }
  phones?.forEach((p) => p.stop());
}
await Promise.all(Array.from({ length: Number(workers) }, (_, w) => work(w)));
const ordered = Object.fromEntries(stories.map((s) => [s.name, results[s.name]]));
writeFileSync(result, JSON.stringify(ordered, null, 1));
const wrong = Object.values(ordered).filter(Boolean);
const kinds = {};
for (const w of wrong) kinds[w.kind] = (kinds[w.kind] ?? 0) + 1;
console.log(`${stories.length - wrong.length} of ${stories.length} stories right`, kinds);
