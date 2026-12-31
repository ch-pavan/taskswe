import type { FieldChange, Mutation, PushRequest, Stamp } from "@listo/shared";
import { isEntityKind } from "./entities.js";

const MAX_MUTATIONS = 50_000;
const MAX_FIELDS = 64;

function isStamp(v: unknown): v is Stamp {
  if (!v || typeof v !== "object") return false;
  const o = v as Record<string, unknown>;
  return typeof o.at === "number" && typeof o.by === "string";
}

function validateFieldChange(v: unknown): FieldChange | null {
  if (!v || typeof v !== "object") return null;
  const o = v as Record<string, unknown>;
  if (typeof o.field !== "string" || !isStamp(o.stamp)) return null;
  return { field: o.field, value: "value" in o ? o.value : null, stamp: o.stamp };
}

function validateMutation(v: unknown): Mutation | null {
  if (!v || typeof v !== "object") return null;
  const o = v as Record<string, unknown>;
  if (typeof o.mutationId !== "string" || o.mutationId.length === 0) return null;
  if (!isEntityKind(o.entity)) return null;
  if (typeof o.entityId !== "string" || o.entityId.length === 0) return null;
  if (!Array.isArray(o.fields) || o.fields.length > MAX_FIELDS) return null;

  const fields: FieldChange[] = [];
  for (const f of o.fields) {
    const fd = validateFieldChange(f);
    if (!fd) return null;
    fields.push(fd);
  }

  const mut: Mutation = { mutationId: o.mutationId, entity: o.entity, entityId: o.entityId, fields };
  if (o.deleted !== undefined && o.deleted !== null) {
    const del = o.deleted as Record<string, unknown>;
    if (!isStamp(del.stamp)) return null;
    mut.deleted = { stamp: del.stamp };
  }
  return mut;
}

export function validatePushRequest(v: unknown): PushRequest | null {
  if (!v || typeof v !== "object") return null;
  const o = v as Record<string, unknown>;
  if (typeof o.clientId !== "string" || o.clientId.length === 0) return null;
  if (!Array.isArray(o.mutations) || o.mutations.length > MAX_MUTATIONS) return null;

  const mutations: Mutation[] = [];
  for (const m of o.mutations) {
    const mut = validateMutation(m);
    if (!mut) return null;
    mutations.push(mut);
  }
  return { clientId: o.clientId, mutations };
}
