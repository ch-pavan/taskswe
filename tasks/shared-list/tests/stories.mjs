// The stories: a few written by hand, one per rule and mix of rules, and many made up from a number.
export const PRODUCTS = [
  ["milk", "Milk"], ["bread", "Bread"], ["eggs", "Eggs"], ["butter", "Butter"], ["coffee", "Coffee"], ["rice", "Rice"],
].map(([id, name]) => ({ id, name }));
const [MILK, BREAD, EGGS, BUTTER, COFFEE] = PRODUCTS;
const MINUTE = 60_000, HOUR = 60 * MINUTE;
const [A, B] = ["Anna's phone", "Ben's phone"];
export const NAMES = [A, B];
const lose = (what, times = 1) => { let n = 0; return (r) => (r.method === "POST" && n++ < times ? what : "ok"); };

async function start(p, version) {
  await p.begin(version);
  const list = await p.newList(A, "Groceries");
  await p.sync(A);
  await p.sync(B);
  return list;
}

export const WRITTEN = {
  "both add things and sync": async (p) => {
    const l = await start(p);
    await p.add(A, l, MILK); await p.add(B, l, BREAD);
    await p.sync(A); await p.sync(B); await p.sync(A);
  },
  "the reply to an upload gets lost": async (p) => {
    const l = await start(p);
    const milk = await p.add(A, l, MILK);
    await p.sync(A, { fate: lose("reply lost") });
    await p.sync(B);
    await p.remove(B, milk);
    await p.sync(B); await p.sync(A);
  },
  "something is added while an upload is on its way": async (p) => {
    const l = await start(p);
    await p.add(A, l, MILK);
    let done = false;
    await p.sync(A, { meanwhile: async (r) => { if (!done && r.method === "POST") { done = true; await p.add(A, l, BREAD); } } });
    await p.sync(A); await p.sync(B);
  },
  "the other one syncs just before": async (p) => {
    const l = await start(p);
    await p.add(A, l, MILK); await p.add(B, l, BREAD);
    await p.sync(B); await p.sync(A); await p.sync(B);
  },
  "live messages get lost": async (p) => {
    const l = await start(p);
    await p.connect(B); await p.deliver(B);
    await p.add(A, l, MILK); await p.sync(A);
    await p.disconnect(B); await p.connect(B); await p.deliver(B);
    await p.add(A, l, BREAD); await p.sync(A);
    await p.deliver(B); await p.sync(B);
  },
  "removed by one, changed by the other": async (p) => {
    const l = await start(p);
    const milk = await p.add(A, l, MILK), bread = await p.add(A, l, BREAD);
    await p.sync(A); await p.sync(B);
    await p.remove(A, milk); await p.edit(B, milk, "qtyText", "2 L");
    await p.edit(B, bread, "checked", true); await p.remove(A, bread);
    await p.sync(A); await p.sync(B); await p.sync(A);
  },
  "removed and added again": async (p) => {
    const l = await start(p);
    const milk = await p.add(A, l, MILK);
    await p.edit(A, milk, "qtyText", "2 L");
    await p.sync(A); await p.sync(B);
    await p.remove(B, milk); await p.sync(B); await p.sync(A);
    await p.add(A, l, MILK); await p.sync(A); await p.sync(B);
  },
  "both add the same": async (p) => {
    const l = await start(p);
    const milk = await p.add(A, l, MILK); await p.add(B, l, MILK);
    await p.sync(A); await p.sync(B); await p.sync(A);
    await p.edit(B, milk, "checked", true); await p.sync(B); await p.sync(A);
    await p.remove(A, milk); await p.sync(A); await p.sync(B);
  },
  "one adds and removes what the other adds too": async (p) => {
    const l = await start(p);
    const milk = await p.add(A, l, MILK); await p.add(B, l, MILK);
    await p.remove(A, milk);
    await p.sync(B); await p.sync(A); await p.sync(B);
  },
  "both add the same, one removes it before seeing the other's": async (p) => {
    const l = await start(p);
    const milk = await p.add(A, l, MILK); await p.sync(A);
    await p.add(B, l, MILK);
    await p.pass(HOUR);
    await p.remove(A, milk); await p.sync(A);
    await p.sync(B); await p.sync(A);
  },
  "a slow clock": async (p) => {
    p.setClock(B, -45);
    const l = await start(p);
    const milk = await p.add(A, l, MILK);
    await p.edit(A, milk, "qtyText", "1 L");
    await p.sync(A); await p.sync(B);
    await p.edit(B, milk, "qtyText", "3 L"); await p.edit(B, milk, "checked", true);
    await p.sync(B); await p.sync(A);
    await p.edit(A, milk, "checked", false); await p.sync(A); await p.sync(B);
    await p.remove(B, milk); await p.sync(B); await p.sync(A);
  },
  "a clock that is corrected": async (p) => {
    p.setClock(B, 90);
    const l = await start(p);
    const milk = await p.add(B, l, MILK);
    await p.edit(B, milk, "note", "organic");
    p.setClock(B, 0);
    await p.reopen(B);
    await p.edit(B, milk, "note", "any");
    await p.sync(B); await p.sync(A);
    await p.edit(A, milk, "note", "the cheap one");
    await p.sync(A); await p.sync(B);
  },
  "changed after opening the app again": async (p) => {
    p.setClock(B, -30);
    const l = await start(p);
    const milk = await p.add(A, l, MILK); await p.sync(A); await p.sync(B);
    await p.reopen(B);
    await p.edit(B, milk, "checked", true);
    await p.sync(B); await p.sync(A);
  },
  "cards and the names of lists": async (p) => {
    const l = await start(p);
    p.setClock(B, -20);
    const card = await p.newCard(A, "Rewe"); await p.sync(A); await p.sync(B);
    await p.edit(B, card, "label", "Rewe Market"); await p.edit(B, `list|${l}`, "name", "Saturday");
    await p.sync(B); await p.sync(A);
    await p.remove(A, card); await p.edit(B, card, "color", "#0050a0");
    await p.sync(A); await p.sync(B);
  },
};

/** Weeks of use with the old version, without anything going wrong. Then the update, with changes that weren't sent yet. */
async function oldLife(p, rng) {
  const pick = (xs) => xs[Math.floor(rng() * xs.length)];
  const [ahead, behind] = rng() < 0.5 ? [A, B] : [B, A];
  p.setClock(ahead, 30 + Math.floor(rng() * 180));
  p.setClock(behind, -Math.floor(rng() * 60));
  await p.begin(p.versions.old);
  const l = await p.newList(ahead, "Groceries");
  await p.sync(ahead); await p.sync(behind);
  const [one, two, three, four, five] = [...PRODUCTS].sort(() => rng() - 0.5);
  const keys = [await p.add(behind, l, one)];
  await p.sync(behind); await p.sync(ahead);
  keys.push(await p.add(ahead, l, two), await p.add(ahead, l, three));
  await p.edit(ahead, keys[0], "qtyText", "2 kg");
  await p.sync(ahead); await p.sync(behind);
  if (rng() < 0.5) { await p.remove(ahead, keys[2]); await p.sync(ahead); await p.sync(behind); }
  await p.pass(HOUR * (1 + Math.floor(rng() * 48)));
  // Not sent yet: these are waiting on the phones when the update comes.
  if (rng() < 0.7) await p.add(behind, l, four);
  if (rng() < 0.7) await p.edit(ahead, pick(keys.slice(0, 2)), "note", "soon");
  if (rng() < 0.4) await p.add(ahead, l, rng() < 0.5 ? four : five);
  await p.update();
  return l;
}

WRITTEN["an update with changes waiting"] = async (p) => {
  p.setClock(A, 120);
  await p.begin(p.versions.old);
  const l = await p.newList(A, "Groceries");
  const milk = await p.add(A, l, MILK), bread = await p.add(A, l, BREAD);
  await p.sync(A); await p.sync(B);
  await p.add(B, l, EGGS); await p.add(A, l, COFFEE);
  await p.update();
  // Ben's clock is right and Anna's was ahead, so what Anna did looks newer.
  await p.edit(B, milk, "checked", true); await p.edit(B, milk, "qtyText", "6"); await p.remove(B, bread);
  await p.sync(B); await p.sync(A); await p.sync(B);
};
WRITTEN["an update, and both had added the same"] = async (p) => {
  await p.begin(p.versions.old);
  const l = await p.newList(A, "Groceries");
  await p.sync(A); await p.sync(B);
  await p.add(A, l, BUTTER); await p.add(B, l, BUTTER);
  await p.update();
  await p.sync(A, { fate: lose("reply lost") }); await p.sync(B); await p.sync(A);
};
WRITTEN["old things removed and added again after an update"] = async (p) => {
  await p.begin(p.versions.old);
  const l = await p.newList(A, "Groceries");
  const milk = await p.add(A, l, MILK);
  await p.sync(A); await p.sync(B);
  await p.update();
  await p.remove(A, milk); await p.edit(B, milk, "note", "half");
  await p.sync(A); await p.sync(B); await p.sync(A);
  await p.add(B, l, MILK); await p.sync(B); await p.sync(A);
};

export function madeUp(rng, steps) {
  const pick = (xs) => xs[Math.floor(rng() * xs.length)];
  const chance = (x) => rng() < x;
  let n = 0;
  return async (p) => {
    let list;
    if (chance(0.35)) list = await oldLife(p, rng);
    else {
      if (chance(0.8)) p.setClock(pick(NAMES), pick([-1500, -45, -7, 5, 40, 200, 3000]));
      list = await start(p);
    }
    const lists = [list];
    if (chance(0.25)) lists.push(await p.newList(pick(NAMES), "Hardware store"));
    const bad = pick([0, 0.15, 0.35, 0.6]);
    const fate = () => (chance(bad) ? pick(["request lost", "reply lost", "reply lost", "bad gateway"]) : "ok");

    const act = async (name) => {
      const rows = await p.rows(p.people[name].phone);
      const mine = lists.filter((l) => rows.has(`list|${l}`));
      const items = [...rows.keys()].filter((k) => k.startsWith("item|") && mine.includes(k.split("|")[1]) && rows.get(k).length === 1);
      const cards = [...rows.keys()].filter((k) => k.startsWith("card|"));
      const r = rng();
      const value = `${pick(["x", "no"])}${++n}`;
      if (r < 0.04) return void (await p.newCard(name, `Card ${++n}`));
      if (r < 0.09 && cards.length) return chance(0.3) ? p.remove(name, pick(cards)) : p.edit(name, pick(cards), pick(["label", "color"]), value);
      if (r < 0.13 && mine.length) return p.edit(name, `list|${pick(mine)}`, "name", `List ${value}`);
      if (r < 0.145 && mine.length > 1) return p.remove(name, `list|${pick(mine)}`);
      if (r < 0.48 && mine.length) {
        const l = pick(mine);
        const free = PRODUCTS.slice(0, 4).filter((x) => !rows.has(`item|${l}|${x.id}`));
        if (free.length) return void (await p.add(name, l, pick(free)));
      }
      if (!items.length) return;
      const key = pick(items);
      if (r < 0.7) return p.remove(name, key);
      if (r < 0.82) return p.edit(name, key, "checked", !rows.get(key)[0].checked);
      return p.edit(name, key, pick(["qtyText", "note", "name"]), value);
    };

    for (let i = 0; i < steps; i++) {
      const name = pick(NAMES), other = name === A ? B : A;
      const r = rng();
      await p.pass(Math.floor(pick([SECONDS(5), 3 * MINUTE, 2 * HOUR]) * (0.5 + rng())));
      if (r < 0.5) await act(name);
      else if (r < 0.78) {
        let left = chance(0.4) ? 1 : 0;
        await p.sync(name, {
          fate,
          meanwhile: async () => {
            if (!left) return;
            left = 0;
            const what = rng();
            if (what < 0.5) await act(name);
            else if (what < 0.8) { await act(other); await p.sync(other, { fate }); }
            else await p.deliver(name);
          },
        });
      } else if (r < 0.84) await p.deliver(name);
      else if (r < 0.89) await (p.people[name].live ? p.disconnect(name) : p.connect(name));
      else if (r < 0.94) await p.setOnline(name, !p.people[name].online);
      else if (r < 0.97) await p.reopen(name);
      else p.setClock(name, pick([-600, -45, -7, 0, 5, 40, 200]));
    }
  };
}
const SECONDS = (s) => s * 1000;

export function random(seed) {
  let a = (seed * 2654435761) >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
