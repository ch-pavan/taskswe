import { describe, expect, it } from "vitest";
import { formatStamp, isNewer, parseStamp } from "../src/stamp.js";

describe("stamps", () => {
  it("puts the later one first, and never calls a stamp newer than itself", () => {
    expect(isNewer({ at: 2, by: "a" }, { at: 1, by: "b" })).toBe(true);
    expect(isNewer({ at: 1, by: "b" }, { at: 2, by: "a" })).toBe(false);
    expect(isNewer({ at: 1, by: "a" }, { at: 1, by: "a" })).toBe(false);
  });

  it("survives being stored as text", () => {
    const s = { at: 1_760_000_000_000, by: "phone:1" };
    expect(parseStamp(formatStamp(s))).toEqual(s);
  });
});
