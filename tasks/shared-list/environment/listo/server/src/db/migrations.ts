/**
 * Schema migrations as embedded SQL strings (not files): the server is bundled
 * to a single file, so reading `.sql` from disk at runtime would be brittle.
 * Each migration runs once, in a transaction, in array order. Append-only —
 * never edit a migration that has shipped; add a new one.
 */
export interface Migration {
  name: string;
  sql: string;
}

export const MIGRATIONS: Migration[] = [
  {
    name: "001_init",
    sql: /* sql */ `
      -- Singleton row holding instance-wide sync bookkeeping.
      CREATE TABLE sync_meta (
        id             INTEGER PRIMARY KEY CHECK (id = 1),
        epoch          INTEGER NOT NULL DEFAULT 1,   -- raised after restoring a backup
        oplog_min_seq  INTEGER NOT NULL DEFAULT 0,   -- changes up to here have been dropped
        schema_version INTEGER NOT NULL DEFAULT 1,
        created_at     INTEGER NOT NULL
      );
      INSERT INTO sync_meta (id, epoch, oplog_min_seq, schema_version, created_at)
      VALUES (1, 1, 0, 1, unixepoch() * 1000);
    `,
  },
  {
    name: "002_sync",
    sql: /* sql */ `
      CREATE TABLE lists (
        id          TEXT PRIMARY KEY,
        name        TEXT NOT NULL DEFAULT '',
        rank        TEXT NOT NULL DEFAULT '',
        deleted     INTEGER NOT NULL DEFAULT 0,
        deleted_stamp TEXT,
        updated_seq INTEGER NOT NULL DEFAULT 0
      );

      CREATE TABLE items (
        id          TEXT PRIMARY KEY,
        list_id     TEXT NOT NULL DEFAULT '',
        catalog_id  TEXT,
        name        TEXT NOT NULL DEFAULT '',
        qty         REAL,
        unit_key    TEXT,
        checked     INTEGER NOT NULL DEFAULT 0,
        checked_at  INTEGER,
        added_by    TEXT,
        note        TEXT,
        rank        TEXT NOT NULL DEFAULT '',
        deleted     INTEGER NOT NULL DEFAULT 0,
        deleted_stamp TEXT,
        updated_seq INTEGER NOT NULL DEFAULT 0
      );
      CREATE INDEX ix_items_list ON items(list_id);

      CREATE TABLE categories (
        id          TEXT PRIMARY KEY,
        sort_order  INTEGER NOT NULL DEFAULT 0,
        icon        TEXT,
        deleted     INTEGER NOT NULL DEFAULT 0,
        deleted_stamp TEXT,
        updated_seq INTEGER NOT NULL DEFAULT 0
      );

      CREATE TABLE catalog (
        id               TEXT PRIMARY KEY,
        display_name     TEXT NOT NULL DEFAULT '',
        normalized_name  TEXT NOT NULL DEFAULT '',
        locale           TEXT NOT NULL DEFAULT 'fr',
        category_key     TEXT,
        default_unit_key TEXT,
        use_count        INTEGER NOT NULL DEFAULT 0,
        deleted          INTEGER NOT NULL DEFAULT 0,
        deleted_stamp      TEXT,
        updated_seq      INTEGER NOT NULL DEFAULT 0
      );
      CREATE INDEX ix_catalog_norm ON catalog(normalized_name, locale);

      -- When each field was last changed, and by which phone.
      CREATE TABLE field_stamps (
        entity    TEXT NOT NULL,
        entity_id TEXT NOT NULL,
        field     TEXT NOT NULL,
        stamp     TEXT NOT NULL,
        PRIMARY KEY (entity, entity_id, field)
      );

      -- Every change, numbered. The phones fetch what they don't have yet from here.
      CREATE TABLE oplog (
        seq           INTEGER PRIMARY KEY AUTOINCREMENT,
        mutation_id   TEXT NOT NULL,
        entity        TEXT NOT NULL,
        entity_id     TEXT NOT NULL,
        fields        TEXT NOT NULL,   -- JSON FieldChange[]
        deleted_stamp TEXT,
        origin        TEXT NOT NULL,   -- clientId of the phone
        created_at    INTEGER NOT NULL
      );
      CREATE INDEX ix_oplog_entity ON oplog(entity, entity_id);

      CREATE TABLE applied_mutations (
        mutation_id TEXT PRIMARY KEY,
        applied_at  INTEGER NOT NULL
      );
    `,
  },
  {
    name: "003_history",
    sql: /* sql */ `
      -- Append-only log of "bought" events (a 0→1 check), feeding suggestions.
      CREATE TABLE purchase_history (
        seq        INTEGER PRIMARY KEY AUTOINCREMENT,
        catalog_id TEXT NOT NULL,
        list_id    TEXT,
        checked_at INTEGER NOT NULL,
        origin     TEXT,
        created_at INTEGER NOT NULL
      );
      CREATE INDEX ix_history_catalog ON purchase_history(catalog_id);
    `,
  },
  {
    name: "004_qty_text",
    sql: /* sql */ `
      -- Free-text quantity (e.g. "2 kg", "x3", "1 paquet"), replacing the numeric
      -- qty + unit pair in the UI. The old columns stay for back-compat.
      ALTER TABLE items ADD COLUMN qty_text TEXT;
    `,
  },
  {
    name: "005_cards",
    sql: /* sql */ `
      -- Household loyalty cards: a store name + a card number rendered as a
      -- barcode at the till.
      CREATE TABLE cards (
        id          TEXT PRIMARY KEY,
        label       TEXT NOT NULL DEFAULT '',
        code        TEXT NOT NULL DEFAULT '',
        format      TEXT NOT NULL DEFAULT 'auto',
        color       TEXT,
        rank        TEXT NOT NULL DEFAULT '',
        deleted     INTEGER NOT NULL DEFAULT 0,
        deleted_stamp TEXT,
        updated_seq INTEGER NOT NULL DEFAULT 0
      );
    `,
  },
  {
    name: "006_accounts",
    sql: /* sql */ `
      -- Per-user accounts. They only live on the server. username is unique
      -- case-insensitively.
      CREATE TABLE users (
        id            TEXT PRIMARY KEY,                         -- uuidv7
        username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
        password_hash TEXT NOT NULL,                            -- "salt:hash" (scrypt, hex)
        is_admin      INTEGER NOT NULL DEFAULT 0,
        created_at    INTEGER NOT NULL,
        updated_at    INTEGER NOT NULL
      );

      -- Single-use enrolment / password-reset links. The raw token lives only in
      -- the URL handed out; we store its SHA-256 so a DB leak can't be replayed.
      --   kind = 'invite' → creates a new account (username chosen at accept time)
      --   kind = 'reset'  → resets target_user's password (admin-initiated)
      CREATE TABLE invitations (
        id          TEXT PRIMARY KEY,             -- uuidv7 (list/revoke handle)
        token_hash  TEXT NOT NULL UNIQUE,         -- sha256(raw token), hex
        kind        TEXT NOT NULL,                -- 'invite' | 'reset'
        target_user TEXT,                         -- user id when kind = 'reset'
        is_admin    INTEGER NOT NULL DEFAULT 0,   -- role granted by an 'invite'
        label       TEXT,                         -- free note (e.g. "for Léa")
        created_by  TEXT NOT NULL,                -- admin user id
        created_at  INTEGER NOT NULL,
        expires_at  INTEGER NOT NULL,
        used_at     INTEGER                       -- NULL = still pending
      );
    `,
  },
];
