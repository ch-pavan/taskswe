import { describe, expect, it } from "vitest";
import { newId, normalizeName } from "../src/ids.js";

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;

describe("newId (uuidv7)", () => {
  it("produces unique, well-formed, time-ordered v7 ids", () => {
    const a = newId();
    const b = newId();
    expect(a).toMatch(UUID_RE);
    expect(a[14]).toBe("7"); // version nibble
    expect(a).not.toBe(b);
    // uuidv7 is time-sortable: a generated earlier sorts <= one generated later.
    expect(a <= b).toBe(true);
  });
});

describe("normalizeName", () => {
  it("strips accents and lowercases", () => {
    expect(normalizeName("Crème Fraîche")).toBe("creme fraiche");
    expect(normalizeName("ÉPINARDS")).toBe("epinards");
  });

  it("expands ligatures NFD leaves intact", () => {
    expect(normalizeName("Œufs")).toBe("oeufs");
    expect(normalizeName("Bœuf")).toBe("boeuf");
  });

  it("collapses whitespace and trims", () => {
    expect(normalizeName("  coca   cola ")).toBe("coca cola");
  });

  it("makes a French and a non-accented spelling collide", () => {
    expect(normalizeName("Café")).toBe(normalizeName("cafe"));
  });
});
