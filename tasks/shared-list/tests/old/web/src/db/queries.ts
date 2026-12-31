import type { ListoDB, LocalCard, LocalItem, LocalList } from "./dexie.js";

/** What the screens show. */

export async function allLists(db: ListoDB): Promise<LocalList[]> {
  return db.lists.where("deleted").equals(0).toArray();
}

export async function itemsOn(db: ListoDB, listId: string): Promise<LocalItem[]> {
  return db.items.where("[listId+deleted]").equals([listId, 0]).toArray();
}

export async function allCards(db: ListoDB): Promise<LocalCard[]> {
  return db.cards.where("deleted").equals(0).toArray();
}
