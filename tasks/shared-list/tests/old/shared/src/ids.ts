import { v7 as uuidV7 } from "uuid";

/** Time-ordered unique id. */
export function newId(): string {
  return uuidV7();
}

const LIGATURE_MAP: Record<string, string> = {
  "œ": "oe", // œ
  "æ": "ae", // æ
  "ß": "ss", // ß
  "ø": "o", //  ø
};
const LIGATURES = /[œæßø]/g;

/**
 * Accent- and case-insensitive normalization used for catalog search.
 * `\p{Diacritic}` strips combining marks after NFD decomposition; ligatures
 * (which NFD leaves intact) are expanded explicitly; whitespace is collapsed.
 */
export function normalizeName(input: string): string {
  return input
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase()
    .replace(LIGATURES, (m) => LIGATURE_MAP[m] ?? m)
    .replace(/\s+/g, " ")
    .trim();
}
