# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The one local database, in three layers (see docs/DATA_PIPELINE.md).

Raw: `extractions`, what the model read and how it went. Working: `drafts`, waiting for a person.
Confirmed: `receipts`, `purchases`, `stock_events`, which are the truth. Purchases and stock events are
append-only, enforced here by triggers, so statistics can always be rebuilt from the full history.
Money is whole cents in the one home currency, dates are ISO, timestamps are UTC. Every structure change is a numbered migration.
"""

import contextlib
import errno
import logging
import os
import pathlib
import shutil
import sqlite3
import uuid
from datetime import datetime, timezone

# A migration that starts with this rebuilds a table other tables point at (SQLite can't change a column's CHECK in
# place). It runs with foreign keys off, as SQLite's own guide for this says, and `create` checks every link before it
# commits, so a rebuild that loses a row somebody points at is rolled back instead of saved.
REBUILD = "-- rebuilds a table\n"

# The migration that replaced the plain calendar links with their hashes. `create` vacuums the file once it has run,
# so the dropped column's pages do not linger in the raw bytes.
HASHED_FEEDS = 68

MIGRATIONS = [
    # 1: the first schema.
    """
    CREATE TABLE people (
      id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, language TEXT NOT NULL DEFAULT 'en',
      created_at TEXT NOT NULL);
    CREATE TABLE products (
      id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, category TEXT NOT NULL DEFAULT 'other',
      unit TEXT, note TEXT, created_at TEXT NOT NULL);
    CREATE TABLE aliases (
      raw_name TEXT PRIMARY KEY COLLATE NOCASE, product_id INTEGER NOT NULL REFERENCES products(id));
    CREATE TABLE drafts (
      id INTEGER PRIMARY KEY, person_id INTEGER REFERENCES people(id), data TEXT NOT NULL, created_at TEXT NOT NULL);
    CREATE TABLE receipts (
      id INTEGER PRIMARY KEY, store TEXT, purchased_on TEXT, total_cents INTEGER, lines_cents INTEGER NOT NULL,
      person_id INTEGER REFERENCES people(id), created_at TEXT NOT NULL);
    CREATE TABLE extractions (
      id INTEGER PRIMARY KEY, draft_id INTEGER, receipt_id INTEGER REFERENCES receipts(id),
      status TEXT NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting', 'confirmed', 'discarded')),
      model TEXT NOT NULL, prompt_version INTEGER NOT NULL, seconds REAL NOT NULL, photo_sha256 TEXT NOT NULL,
      raw TEXT NOT NULL, lines_found INTEGER NOT NULL, adds_up INTEGER NOT NULL,
      lines_unchanged INTEGER, lines_edited INTEGER, lines_added INTEGER, lines_removed INTEGER,
      header_edited INTEGER, created_at TEXT NOT NULL, finished_at TEXT);
    CREATE TABLE purchases (
      id INTEGER PRIMARY KEY, receipt_id INTEGER NOT NULL REFERENCES receipts(id),
      product_id INTEGER NOT NULL REFERENCES products(id), raw_name TEXT, category TEXT NOT NULL,
      quantity REAL NOT NULL DEFAULT 1 CHECK (quantity > 0), unit TEXT, price_cents INTEGER NOT NULL,
      produced_on TEXT, expires_on TEXT, note TEXT);
    CREATE TABLE stock_events (
      id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(id),
      purchase_id INTEGER REFERENCES purchases(id), change REAL NOT NULL CHECK (change <> 0),
      reason TEXT NOT NULL CHECK (reason IN ('bought', 'used', 'thrown', 'corrected')),
      person_id INTEGER REFERENCES people(id), at TEXT NOT NULL);
    CREATE INDEX purchases_product ON purchases(product_id);
    CREATE INDEX purchases_receipt ON purchases(receipt_id);
    CREATE INDEX events_product ON stock_events(product_id, at);
    CREATE INDEX extractions_photo ON extractions(photo_sha256);
    CREATE INDEX receipts_match ON receipts(store, purchased_on, total_cents);

    CREATE TRIGGER purchases_keep_u BEFORE UPDATE ON purchases BEGIN SELECT RAISE(ABORT, 'append_only'); END;
    CREATE TRIGGER purchases_keep_d BEFORE DELETE ON purchases BEGIN SELECT RAISE(ABORT, 'append_only'); END;
    CREATE TRIGGER events_keep_u BEFORE UPDATE ON stock_events BEGIN SELECT RAISE(ABORT, 'append_only'); END;
    CREATE TRIGGER events_keep_d BEFORE DELETE ON stock_events BEGIN SELECT RAISE(ABORT, 'append_only'); END;

    -- What statistics read. Keep these stable: charts depend on them, not on the tables.
    CREATE VIEW v_purchases AS
      SELECT p.id AS purchase_id, r.id AS receipt_id, r.purchased_on, substr(r.purchased_on, 1, 7) AS month,
             r.store, d.id AS product_id, d.name AS product, p.category, p.quantity, p.unit, p.price_cents,
             p.produced_on, p.expires_on, p.note, h.name AS person
      FROM purchases p JOIN receipts r ON r.id = p.receipt_id JOIN products d ON d.id = p.product_id
      LEFT JOIN people h ON h.id = r.person_id;
    CREATE VIEW v_stock_events AS
      SELECT e.id AS event_id, e.at, substr(e.at, 1, 10) AS day, substr(e.at, 1, 7) AS month, e.reason, e.change,
             d.id AS product_id, d.name AS product, d.category, d.unit, h.name AS person
      FROM stock_events e JOIN products d ON d.id = e.product_id LEFT JOIN people h ON h.id = e.person_id;
    CREATE VIEW v_monthly_spending AS
      SELECT month, category, store, SUM(price_cents) AS spent_cents, COUNT(*) AS lines
      FROM v_purchases WHERE month IS NOT NULL GROUP BY month, category, store;
    CREATE VIEW v_monthly_consumption AS
      SELECT month, product_id, product, category, reason, -SUM(change) AS quantity
      FROM v_stock_events WHERE change < 0 GROUP BY month, product_id, reason;
    CREATE VIEW v_price_history AS
      SELECT product_id, product, purchased_on, store, quantity, unit, price_cents,
             CAST(ROUND(price_cents / quantity) AS INTEGER) AS cents_per_unit
      FROM v_purchases WHERE price_cents > 0;
    """,
    # 2: what fair price comparison needs: brand, barcode, pack size, branch, currency and price terms.
    """
    ALTER TABLE receipts ADD COLUMN branch TEXT;
    ALTER TABLE receipts ADD COLUMN currency TEXT NOT NULL DEFAULT 'EUR';
    ALTER TABLE products ADD COLUMN brand TEXT;
    ALTER TABLE products ADD COLUMN barcode TEXT;
    ALTER TABLE purchases ADD COLUMN brand TEXT;
    ALTER TABLE purchases ADD COLUMN barcode TEXT;
    ALTER TABLE purchases ADD COLUMN pack_amount REAL;
    ALTER TABLE purchases ADD COLUMN pack_unit TEXT;
    ALTER TABLE purchases ADD COLUMN price_terms TEXT NOT NULL DEFAULT 'normal'
      CHECK (price_terms IN ('normal', 'member', 'coupon', 'discount'));
    CREATE INDEX products_barcode ON products(barcode);

    DROP VIEW v_price_history;
    DROP VIEW v_monthly_spending;
    DROP VIEW v_purchases;
    CREATE VIEW v_purchases AS
      SELECT p.id AS purchase_id, r.id AS receipt_id, r.purchased_on, substr(r.purchased_on, 1, 7) AS month,
             r.store, r.branch, d.id AS product_id, d.name AS product, COALESCE(p.brand, d.brand) AS brand,
             COALESCE(p.barcode, d.barcode) AS barcode, p.category, p.quantity, p.unit, p.pack_amount, p.pack_unit,
             p.price_cents, r.currency, p.price_terms, p.produced_on, p.expires_on, p.note, h.name AS person
      FROM purchases p JOIN receipts r ON r.id = p.receipt_id JOIN products d ON d.id = p.product_id
      LEFT JOIN people h ON h.id = r.person_id;
    CREATE VIEW v_monthly_spending AS
      SELECT month, category, store, currency, SUM(price_cents) AS spent_cents, COUNT(*) AS lines
      FROM v_purchases WHERE month IS NOT NULL GROUP BY month, category, store, currency;
    -- Prices on one scale: per kg, per litre or per piece, so a 250 g and a 500 g pack compare fairly.
    CREATE VIEW v_price_history AS
      SELECT product_id, product, brand, barcode, purchased_on, store, branch, quantity, unit, pack_amount, pack_unit,
             price_cents, currency, price_terms,
             CAST(ROUND(price_cents / quantity) AS INTEGER) AS cents_per_unit,
             CASE pack_unit WHEN 'g' THEN 'kg' WHEN 'kg' THEN 'kg' WHEN 'ml' THEN 'l' WHEN 'cl' THEN 'l' WHEN 'l' THEN 'l'
                            WHEN 'piece' THEN 'piece' END AS base_unit,
             CAST(ROUND(price_cents / (quantity * pack_amount * CASE pack_unit WHEN 'g' THEN 0.001 WHEN 'ml' THEN 0.001
               WHEN 'cl' THEN 0.01 ELSE 1 END)) AS INTEGER) AS cents_per_base_unit
      FROM v_purchases WHERE price_cents > 0;
    """,
    # 3: settings, and stock added without a receipt. A price there may be missing or an estimate, so it's
    # kept apart from purchases: real spending never contains a guess.
    """
    CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL);
    CREATE TABLE additions (
      id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(id), barcode TEXT, brand TEXT,
      category TEXT NOT NULL, quantity REAL NOT NULL CHECK (quantity > 0), unit TEXT, pack_amount REAL, pack_unit TEXT,
      price_cents INTEGER, estimated_cents INTEGER, estimate_basis TEXT,
      produced_on TEXT, expires_on TEXT, note TEXT, person_id INTEGER REFERENCES people(id), at TEXT NOT NULL);
    ALTER TABLE stock_events ADD COLUMN addition_id INTEGER REFERENCES additions(id);
    CREATE TRIGGER additions_keep_u BEFORE UPDATE ON additions BEGIN SELECT RAISE(ABORT, 'append_only'); END;
    CREATE TRIGGER additions_keep_d BEFORE DELETE ON additions BEGIN SELECT RAISE(ABORT, 'append_only'); END;
    CREATE VIEW v_additions AS
      SELECT a.id AS addition_id, substr(a.at, 1, 10) AS added_on, substr(a.at, 1, 7) AS month, d.id AS product_id,
             d.name AS product, COALESCE(a.brand, d.brand) AS brand, COALESCE(a.barcode, d.barcode) AS barcode, a.category,
             a.quantity, a.unit, a.pack_amount, a.pack_unit, a.price_cents, a.estimated_cents, a.estimate_basis,
             CASE WHEN a.price_cents IS NOT NULL THEN 'entered' WHEN a.estimated_cents IS NOT NULL THEN 'estimated'
                  ELSE 'unknown' END AS price_source,
             a.produced_on, a.expires_on, a.note, h.name AS person
      FROM additions a JOIN products d ON d.id = a.product_id LEFT JOIN people h ON h.id = a.person_id;
    -- Spending from receipts, plus what's known or estimated for items with no receipt, always shown apart.
    CREATE VIEW v_monthly_spending_with_estimates AS
      SELECT month, category, SUM(receipts_cents) AS receipts_cents, SUM(entered_cents) AS entered_cents,
             SUM(estimated_cents) AS estimated_cents, SUM(unknown_items) AS unknown_items
      FROM (SELECT month, category, price_cents AS receipts_cents, 0 AS entered_cents, 0 AS estimated_cents, 0 AS unknown_items
            FROM v_purchases WHERE month IS NOT NULL
            UNION ALL
            SELECT month, category, 0, COALESCE(price_cents, 0), CASE WHEN price_cents IS NULL THEN COALESCE(estimated_cents, 0) ELSE 0 END,
                   price_source = 'unknown' FROM v_additions)
      GROUP BY month, category;
    """,
    # 4: what people did with a reminder. The reminders themselves are worked out from stock, not stored.
    """
    CREATE TABLE reminder_actions (
      id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(id), expires_on TEXT NOT NULL,
      action TEXT NOT NULL CHECK (action IN ('snoozed', 'dismissed')), until TEXT,
      person_id INTEGER REFERENCES people(id), at TEXT NOT NULL);
    CREATE INDEX reminder_lookup ON reminder_actions(product_id, expires_on, id);
    """,
    # 5: the shared shopping list. This is working data that changes, unlike purchases, but rows are
    # kept with their outcome, so how good the suggestions were can be measured later.
    """
    CREATE TABLE shopping_items (
      id INTEGER PRIMARY KEY, product_id INTEGER REFERENCES products(id), name TEXT NOT NULL,
      quantity REAL NOT NULL DEFAULT 1 CHECK (quantity > 0), unit TEXT, note TEXT,
      source TEXT NOT NULL DEFAULT 'manual' CHECK (source IN ('manual', 'suggested')),
      reason TEXT, runs_out TEXT, status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'ticked', 'bought', 'removed')),
      receipt_id INTEGER REFERENCES receipts(id), added_by INTEGER REFERENCES people(id), added_at TEXT NOT NULL, closed_at TEXT);
    CREATE INDEX shopping_status ON shopping_items(status);
    CREATE TABLE suggestion_skips (product_id INTEGER PRIMARY KEY REFERENCES products(id), until TEXT NOT NULL);
    """,
    # 6: the family calendar. Plans change, so these rows can be edited, and removal only marks them.
    """
    CREATE TABLE events (
      id INTEGER PRIMARY KEY, uid TEXT NOT NULL UNIQUE, title TEXT NOT NULL, starts_on TEXT NOT NULL, start_time TEXT, end_time TEXT,
      person_id INTEGER REFERENCES people(id), location TEXT, note TEXT,
      repeat TEXT NOT NULL DEFAULT 'none' CHECK (repeat IN ('none', 'daily', 'weekly', 'monthly', 'yearly')), until TEXT,
      task_id INTEGER, created_by INTEGER REFERENCES people(id), created_at TEXT NOT NULL, removed_at TEXT);
    CREATE TABLE tasks (
      id INTEGER PRIMARY KEY, title TEXT NOT NULL, person_id INTEGER REFERENCES people(id), due_on TEXT, note TEXT,
      repeat TEXT NOT NULL DEFAULT 'none' CHECK (repeat IN ('none', 'daily', 'weekly', 'monthly', 'yearly')),
      status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'done', 'removed')),
      created_by INTEGER REFERENCES people(id), created_at TEXT NOT NULL, closed_at TEXT);
    -- Each time a task is done, for "tasks done per person" statistics. Append-only.
    CREATE TABLE task_completions (
      id INTEGER PRIMARY KEY, task_id INTEGER NOT NULL REFERENCES tasks(id), due_on TEXT,
      person_id INTEGER REFERENCES people(id), at TEXT NOT NULL);
    CREATE TRIGGER completions_keep_u BEFORE UPDATE ON task_completions BEGIN SELECT RAISE(ABORT, 'append_only'); END;
    CREATE TRIGGER completions_keep_d BEFORE DELETE ON task_completions BEGIN SELECT RAISE(ABORT, 'append_only'); END;
    CREATE INDEX events_day ON events(starts_on);
    CREATE INDEX tasks_due ON tasks(status, due_on);
    CREATE VIEW v_task_completions AS
      SELECT c.id AS completion_id, substr(c.at, 1, 7) AS month, c.at, t.title, c.due_on, h.name AS person
      FROM task_completions c JOIN tasks t ON t.id = c.task_id LEFT JOIN people h ON h.id = c.person_id;
    """,
    # 7: correcting a saved receipt. Purchases stay as they were; a receipt is marked as replaced or
    # deleted, its stock is reversed by new events, and every view leaves it out.
    """
    ALTER TABLE receipts ADD COLUMN voided_at TEXT;
    ALTER TABLE receipts ADD COLUMN voided_by INTEGER REFERENCES people(id);
    ALTER TABLE receipts ADD COLUMN void_reason TEXT CHECK (void_reason IN ('corrected', 'deleted'));
    ALTER TABLE receipts ADD COLUMN replaces INTEGER REFERENCES receipts(id);
    ALTER TABLE receipts ADD COLUMN replaced_by INTEGER REFERENCES receipts(id);

    DROP VIEW v_monthly_spending_with_estimates;
    DROP VIEW v_price_history;
    DROP VIEW v_monthly_spending;
    DROP VIEW v_purchases;
    CREATE VIEW v_purchases AS
      SELECT p.id AS purchase_id, r.id AS receipt_id, r.purchased_on, substr(r.purchased_on, 1, 7) AS month,
             r.store, r.branch, d.id AS product_id, d.name AS product, COALESCE(p.brand, d.brand) AS brand,
             COALESCE(p.barcode, d.barcode) AS barcode, p.category, p.quantity, p.unit, p.pack_amount, p.pack_unit,
             p.price_cents, r.currency, p.price_terms, p.produced_on, p.expires_on, p.note, h.name AS person
      FROM purchases p JOIN receipts r ON r.id = p.receipt_id JOIN products d ON d.id = p.product_id
      LEFT JOIN people h ON h.id = r.person_id
      WHERE r.voided_at IS NULL;
    CREATE VIEW v_monthly_spending AS
      SELECT month, category, store, currency, SUM(price_cents) AS spent_cents, COUNT(*) AS lines
      FROM v_purchases WHERE month IS NOT NULL GROUP BY month, category, store, currency;
    CREATE VIEW v_price_history AS
      SELECT product_id, product, brand, barcode, purchased_on, store, branch, quantity, unit, pack_amount, pack_unit,
             price_cents, currency, price_terms,
             CAST(ROUND(price_cents / quantity) AS INTEGER) AS cents_per_unit,
             CASE pack_unit WHEN 'g' THEN 'kg' WHEN 'kg' THEN 'kg' WHEN 'ml' THEN 'l' WHEN 'cl' THEN 'l' WHEN 'l' THEN 'l'
                            WHEN 'piece' THEN 'piece' END AS base_unit,
             CAST(ROUND(price_cents / (quantity * pack_amount * CASE pack_unit WHEN 'g' THEN 0.001 WHEN 'ml' THEN 0.001
               WHEN 'cl' THEN 0.01 ELSE 1 END)) AS INTEGER) AS cents_per_base_unit
      FROM v_purchases WHERE price_cents > 0;
    CREATE VIEW v_monthly_spending_with_estimates AS
      SELECT month, category, SUM(receipts_cents) AS receipts_cents, SUM(entered_cents) AS entered_cents,
             SUM(estimated_cents) AS estimated_cents, SUM(unknown_items) AS unknown_items
      FROM (SELECT month, category, price_cents AS receipts_cents, 0 AS entered_cents, 0 AS estimated_cents, 0 AS unknown_items
            FROM v_purchases WHERE month IS NOT NULL
            UNION ALL
            SELECT month, category, 0, COALESCE(price_cents, 0), CASE WHEN price_cents IS NULL THEN COALESCE(estimated_cents, 0) ELSE 0 END,
                   price_source = 'unknown' FROM v_additions)
      GROUP BY month, category;
    """,
    # 8: categories people add themselves, on top of the built-in ones.
    """
    CREATE TABLE categories (name TEXT PRIMARY KEY COLLATE NOCASE, created_at TEXT NOT NULL);
    """,
    # 9: each typed request and what became of it, to measure the AI on the family's own words.
    """
    CREATE TABLE requests (
      id INTEGER PRIMARY KEY, at TEXT NOT NULL, person_id INTEGER REFERENCES people(id), text TEXT NOT NULL,
      model TEXT, prompt_version INTEGER NOT NULL, action TEXT, form TEXT, proposed TEXT, seconds REAL,
      outcome TEXT NOT NULL CHECK (outcome IN ('answered', 'proposed', 'confirmed', 'changed', 'refused', 'failed'))
    );
    """,
    # 10: each name in English and German, so people see their own language (household/names.py).
    """
    CREATE TABLE names (
      id INTEGER PRIMARY KEY, en TEXT NOT NULL COLLATE NOCASE, de TEXT NOT NULL COLLATE NOCASE,
      source TEXT NOT NULL CHECK (source IN ('model', 'person')), model TEXT, updated_at TEXT NOT NULL, UNIQUE (en, de));
    CREATE INDEX names_en ON names (en);
    CREATE INDEX names_de ON names (de);
    """,
    # 11: a corrected expiry date for stock on the shelf. Purchases stay as they were, because they're append-only.
    """
    CREATE TABLE lot_dates (
      event_id INTEGER PRIMARY KEY REFERENCES stock_events(id), expires_on TEXT, person_id INTEGER REFERENCES people(id), at TEXT NOT NULL);
    """,
    # 12: a person's say on suggestions. Empty means the shopping plan decides from the history.
    """
    ALTER TABLE products ADD COLUMN buying TEXT CHECK (buying IN ('regular', 'one_off'));
    """,
    # 13: how far an always-keep product may fall before it goes on the list.
    """
    ALTER TABLE products ADD COLUMN reorder_at REAL NOT NULL DEFAULT 1 CHECK (reorder_at >= 0);
    """,
    # 14: stock with no receipt can be corrected like a receipt: the old row stays, marked as replaced or deleted.
    """
    CREATE TABLE additions_voided (
      addition_id INTEGER PRIMARY KEY REFERENCES additions(id), replaced_by INTEGER REFERENCES additions(id),
      reason TEXT NOT NULL CHECK (reason IN ('corrected', 'deleted')), person_id INTEGER REFERENCES people(id), at TEXT NOT NULL);
    DROP VIEW v_monthly_spending_with_estimates;
    DROP VIEW v_additions;
    CREATE VIEW v_additions AS
      SELECT a.id AS addition_id, substr(a.at, 1, 10) AS added_on, substr(a.at, 1, 7) AS month, d.id AS product_id,
             d.name AS product, COALESCE(a.brand, d.brand) AS brand, COALESCE(a.barcode, d.barcode) AS barcode, a.category,
             a.quantity, a.unit, a.pack_amount, a.pack_unit, a.price_cents, a.estimated_cents, a.estimate_basis,
             CASE WHEN a.price_cents IS NOT NULL THEN 'entered' WHEN a.estimated_cents IS NOT NULL THEN 'estimated'
                  ELSE 'unknown' END AS price_source,
             a.produced_on, a.expires_on, a.note, h.name AS person
      FROM additions a JOIN products d ON d.id = a.product_id LEFT JOIN people h ON h.id = a.person_id
      WHERE a.id NOT IN (SELECT addition_id FROM additions_voided);
    CREATE VIEW v_monthly_spending_with_estimates AS
      SELECT month, category, SUM(receipts_cents) AS receipts_cents, SUM(entered_cents) AS entered_cents,
             SUM(estimated_cents) AS estimated_cents, SUM(unknown_items) AS unknown_items
      FROM (SELECT month, category, price_cents AS receipts_cents, 0 AS entered_cents, 0 AS estimated_cents, 0 AS unknown_items
            FROM v_purchases WHERE month IS NOT NULL
            UNION ALL
            SELECT month, category, 0, COALESCE(price_cents, 0), CASE WHEN price_cents IS NULL THEN COALESCE(estimated_cents, 0) ELSE 0 END,
                   price_source = 'unknown' FROM v_additions)
      GROUP BY month, category;
    """,
    # 15: removing a suggestion no longer hides it. Always keep and Only once say what comes back.
    """
    DROP TABLE suggestion_skips;
    """,
    # 16: a product's own pack size, so a person can correct it. Purchases keep what was on the receipt.
    """
    ALTER TABLE products ADD COLUMN pack_amount REAL CHECK (pack_amount > 0);
    ALTER TABLE products ADD COLUMN pack_unit TEXT CHECK (pack_unit IN ('g', 'kg', 'ml', 'cl', 'l', 'piece'));
    """,
    # 17: how much a calendar entry matters, so lists can be ordered by it.
    """
    ALTER TABLE events ADD COLUMN priority TEXT NOT NULL DEFAULT 'normal' CHECK (priority IN ('high', 'normal', 'low'));
    ALTER TABLE tasks ADD COLUMN priority TEXT NOT NULL DEFAULT 'normal' CHECK (priority IN ('high', 'normal', 'low'));
    """,
    # 18: routines, such as the gym. The rhythm is a row, and each ticked day is a row. Removing one keeps its history.
    """
    CREATE TABLE routines (
      id INTEGER PRIMARY KEY, name TEXT NOT NULL, person_id INTEGER REFERENCES people(id), days TEXT NOT NULL, weeks TEXT NOT NULL DEFAULT 'all',
      start_time TEXT, duration_minutes INTEGER CHECK (duration_minutes > 0), starts_on TEXT NOT NULL, ends_on TEXT, note TEXT,
      created_by INTEGER REFERENCES people(id), created_at TEXT NOT NULL, removed_at TEXT);
    CREATE TABLE routine_checks (
      routine_id INTEGER NOT NULL REFERENCES routines(id), on_date TEXT NOT NULL, done INTEGER NOT NULL CHECK (done IN (0, 1)),
      person_id INTEGER REFERENCES people(id), at TEXT NOT NULL, PRIMARY KEY (routine_id, on_date));
    """,
    # 19: a routine can happen several times a day. Each time has its own tick.
    """
    ALTER TABLE routines ADD COLUMN slots TEXT;
    CREATE TABLE routine_ticks (
      routine_id INTEGER NOT NULL REFERENCES routines(id), on_date TEXT NOT NULL, slot TEXT NOT NULL DEFAULT '', done INTEGER NOT NULL CHECK (done IN (0, 1)),
      person_id INTEGER REFERENCES people(id), at TEXT NOT NULL, PRIMARY KEY (routine_id, on_date, slot));
    INSERT INTO routine_ticks (routine_id, on_date, done, person_id, at) SELECT routine_id, on_date, done, person_id, at FROM routine_checks;
    DROP TABLE routine_checks;
    """,
    # 20: what a coupon took off a line. price_cents is what was paid, so the price before it is the two together.
    """
    ALTER TABLE purchases ADD COLUMN discount_cents INTEGER NOT NULL DEFAULT 0;
    """,
    # 21: what counts as spending. Bottle deposit and its refunds are left out, unless the family chose to count them.
    """
    CREATE VIEW v_spending AS
      SELECT * FROM v_purchases
      WHERE category <> 'deposit' OR COALESCE((SELECT json_extract(value, '$.count') FROM settings WHERE key = 'deposit'), 0) = 1;
    """,
    # 22: children. A person with a birth date has check-ups, dental checks, vaccinations and own activities, each
    # with an age window or dates, and a reminder task. Each time one is done is kept.
    """
    ALTER TABLE people ADD COLUMN born_on TEXT;
    CREATE TABLE child_checks (
      id INTEGER PRIMARY KEY, person_id INTEGER NOT NULL REFERENCES people(id),
      kind TEXT NOT NULL CHECK (kind IN ('u', 'dental', 'vaccine', 'own')), code TEXT, name_en TEXT NOT NULL, name_de TEXT NOT NULL,
      from_age TEXT, until_age TEXT, from_on TEXT, until_on TEXT, every_months INTEGER CHECK (every_months > 0),
      done_on TEXT, last_done_on TEXT, remind_days INTEGER CHECK (remind_days BETWEEN 0 AND 730), note TEXT,
      task_id INTEGER REFERENCES tasks(id), created_at TEXT NOT NULL, removed_at TEXT);
    CREATE TABLE child_check_log (
      id INTEGER PRIMARY KEY, check_id INTEGER NOT NULL REFERENCES child_checks(id), done_on TEXT NOT NULL,
      person_id INTEGER REFERENCES people(id), at TEXT NOT NULL);
    CREATE TRIGGER child_log_keep_u BEFORE UPDATE ON child_check_log BEGIN SELECT RAISE(ABORT, 'append_only'); END;
    CREATE TRIGGER child_log_keep_d BEFORE DELETE ON child_check_log BEGIN SELECT RAISE(ABORT, 'append_only'); END;
    """,
    # 23: waste collection. One row per bin and day, from the company's calendar or typed in. The evening before
    # each day with a bin to put out has a task. Which bins remind, their colours and who puts them out are settings.
    """
    CREATE TABLE waste_pickups (
      id INTEGER PRIMARY KEY, day TEXT NOT NULL, bin TEXT NOT NULL,
      source TEXT NOT NULL DEFAULT 'hand' CHECK (source IN ('pdf', 'photo', 'hand')),
      task_id INTEGER REFERENCES tasks(id), created_at TEXT NOT NULL, removed_at TEXT);
    CREATE INDEX waste_day ON waste_pickups(day);
    """,
    # 24: market data a person brings as a file (products, and prices per market). Kept apart from receipts and
    # purchases, which stay the truth. One row per item: a newer file replaces it, a blank never erases a value.
    # market_undo holds what the newest import changed, so it can be taken back. market_matches is the family's
    # own "same item" or "not the same", kept for good.
    """
    CREATE TABLE market_imports (
      id INTEGER PRIMARY KEY, filename TEXT NOT NULL, sha256 TEXT NOT NULL, kind TEXT NOT NULL CHECK (kind IN ('products', 'prices')),
      data_date TEXT NOT NULL, rows_total INTEGER NOT NULL, rows_new INTEGER NOT NULL, rows_updated INTEGER NOT NULL,
      rows_unchanged INTEGER NOT NULL, rows_skipped INTEGER NOT NULL, details TEXT NOT NULL,
      person_id INTEGER REFERENCES people(id), created_at TEXT NOT NULL, undone_at TEXT);
    CREATE TABLE market_products (
      key TEXT PRIMARY KEY, barcode TEXT, name TEXT, plain TEXT, brand TEXT, pack_amount REAL, pack_unit TEXT, pack_text TEXT,
      category TEXT, data_date TEXT NOT NULL, import_id INTEGER NOT NULL REFERENCES market_imports(id),
      first_import_id INTEGER NOT NULL REFERENCES market_imports(id)) WITHOUT ROWID;
    CREATE INDEX market_products_plain ON market_products(plain);
    CREATE TABLE market_prices (
      key TEXT NOT NULL, market TEXT NOT NULL COLLATE NOCASE, kind TEXT NOT NULL CHECK (kind IN ('normal', 'offer')),
      price_cents INTEGER NOT NULL CHECK (price_cents > 0), valid_from TEXT, valid_to TEXT, data_date TEXT NOT NULL,
      import_id INTEGER NOT NULL REFERENCES market_imports(id), first_import_id INTEGER NOT NULL REFERENCES market_imports(id),
      PRIMARY KEY (key, market, kind)) WITHOUT ROWID;
    CREATE TABLE market_undo (
      import_id INTEGER NOT NULL REFERENCES market_imports(id), tbl TEXT NOT NULL CHECK (tbl IN ('products', 'prices')), old TEXT NOT NULL);
    CREATE TABLE market_matches (
      product_id INTEGER NOT NULL REFERENCES products(id), key TEXT NOT NULL, same INTEGER NOT NULL CHECK (same IN (0, 1)),
      person_id INTEGER REFERENCES people(id), at TEXT NOT NULL, PRIMARY KEY (product_id, key));
    """,
    # 25: an admin is the one who may change people: names, who else is an admin, who is a child, and removing a profile.
    # The first grown-up becomes the admin. A removed profile keeps its row, so everything it saved still has a name.
    """
    ALTER TABLE people ADD COLUMN role TEXT NOT NULL DEFAULT 'member' CHECK (role IN ('admin', 'member'));
    ALTER TABLE people ADD COLUMN removed_at TEXT;
    UPDATE people SET role = 'admin' WHERE id = (SELECT MIN(id) FROM people WHERE born_on IS NULL);
    """,
    # 26: which computer answered each AI call: 'here', or host:port of the AI server on the home network (AI2). Old rows: NULL.
    """
    ALTER TABLE requests ADD COLUMN ai_host TEXT;
    ALTER TABLE extractions ADD COLUMN ai_host TEXT;
    """,
    # 27: imported plans (F1). A source is a file the family brings again each year ('KITA Sonnenschein'), with its
    # person and the choices made per kind. Every saved row keeps its source, a fingerprint of what the file said, and
    # what it became, so a revised file shows new, changed and gone rows instead of duplicates.
    """
    CREATE TABLE import_sources (
      id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, person_id INTEGER REFERENCES people(id),
      presets TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
    CREATE TABLE imported_rows (
      id INTEGER PRIMARY KEY, source_id INTEGER NOT NULL REFERENCES import_sources(id), row_hash TEXT NOT NULL, uid TEXT,
      title TEXT NOT NULL, starts_on TEXT, kind TEXT NOT NULL, choice TEXT NOT NULL,
      event_id INTEGER REFERENCES events(id), task_id INTEGER REFERENCES tasks(id), routine_id INTEGER REFERENCES routines(id),
      created_at TEXT NOT NULL, removed_at TEXT);
    CREATE INDEX imported_rows_source ON imported_rows (source_id) WHERE removed_at IS NULL;
    """,
    # 28: devices that unlocked the household PIN (P1), each for 30 days. Only a hash of the device's token is kept.
    """
    CREATE TABLE pin_devices (token_hash TEXT PRIMARY KEY, created_at TEXT NOT NULL, expires_at TEXT NOT NULL);
    """,
    # 29: calendar links for the phones (F4). One per person and phone, off until made, taken back by marking it. The
    # token was kept in plain text here so the link could be shown again; migration 68 replaces it with its hash.
    """
    CREATE TABLE calendar_feeds (
      id INTEGER PRIMARY KEY, person_id INTEGER NOT NULL REFERENCES people(id), token TEXT NOT NULL UNIQUE,
      bins INTEGER NOT NULL DEFAULT 1, plans INTEGER NOT NULL DEFAULT 1, alerts INTEGER NOT NULL DEFAULT 1,
      created_by INTEGER REFERENCES people(id), created_at TEXT NOT NULL, last_used_at TEXT, revoked_at TEXT);
    """,
    # 30: findings of What stands out (ML7) a person dismissed with ✕, by the finding's key, so they don't come back.
    """
    CREATE TABLE insights_dismissed (key TEXT PRIMARY KEY, person_id INTEGER REFERENCES people(id), at TEXT NOT NULL);
    """,
    # 31: a suggested list line keeps the pace it was planned with, so "how sure" (ML4) can say "about 3 a week".
    """
    ALTER TABLE shopping_items ADD COLUMN pace_per_week REAL;
    """,
    # 32: a model's self-test on made-up receipts (AI3), per model and computer ('here' or the AI server's address), with
    # the test's version, so a later model is compared with the same test. Every result is kept.
    """
    CREATE TABLE model_tests (id INTEGER PRIMARY KEY, model TEXT NOT NULL, place TEXT NOT NULL, version INTEGER NOT NULL,
        receipts INTEGER NOT NULL, lines INTEGER NOT NULL, lines_right INTEGER NOT NULL, totals_right INTEGER, seconds REAL,
        ok INTEGER NOT NULL, error TEXT, at TEXT NOT NULL);
    CREATE INDEX model_tests_place ON model_tests (place, version);
    """,
    # 33: the installable app (P3). A tick a phone made in the shop with no connection arrives later, maybe twice: its
    # id is kept, so it counts once. Web Push (an online extra): each phone's subscription, and which reminders went out.
    """
    CREATE TABLE done_ops (op TEXT PRIMARY KEY, at TEXT NOT NULL);
    CREATE TABLE push_subscriptions (id INTEGER PRIMARY KEY, person_id INTEGER NOT NULL REFERENCES people(id),
        endpoint TEXT NOT NULL UNIQUE, p256dh TEXT NOT NULL, auth TEXT NOT NULL, created_at TEXT NOT NULL,
        last_sent_at TEXT, last_error TEXT);
    CREATE TABLE push_sent (key TEXT PRIMARY KEY, at TEXT NOT NULL);
    """,
    # 34: who is using a device (P1, second version). A grown-up may have a personal PIN, a child what a parent allows,
    # and each signed-in device a session for 30 days (only its token's hash). The old household PIN becomes each
    # admin's own PIN, so nothing that was protected opens up.
    """
    ALTER TABLE people ADD COLUMN pin TEXT;
    ALTER TABLE people ADD COLUMN may TEXT;
    CREATE TABLE sessions (token_hash TEXT PRIMARY KEY, person_id INTEGER NOT NULL REFERENCES people(id),
        created_at TEXT NOT NULL, expires_at TEXT NOT NULL);
    UPDATE people SET pin = (SELECT value FROM settings WHERE key = 'pin') WHERE role = 'admin' AND removed_at IS NULL;
    DELETE FROM settings WHERE key = 'pin';
    DROP TABLE pin_devices;
    """,
    # 35: a person's own look on the sign-in page: an icon instead of their first letter, and the colour chosen under Look.
    """
    ALTER TABLE people ADD COLUMN icon TEXT;
    ALTER TABLE people ADD COLUMN theme TEXT;
    """,
    # 36: devices a parent trusted (P1): once anyone has a PIN, a profile without one, such as a child's, may only be
    # chosen on these. Only the hash of the device's token is kept.
    """
    CREATE TABLE trusted_devices (token_hash TEXT PRIMARY KEY, by_person INTEGER NOT NULL REFERENCES people(id), created_at TEXT NOT NULL);
    """,
    # 37: an entry for several people, such as a child's appointment both parents see but the child doesn't: their ids
    # as ",1,2,". Set, it replaces "everyone"; one person stays in person_id as before.
    """
    ALTER TABLE events ADD COLUMN for_ids TEXT;
    ALTER TABLE tasks ADD COLUMN for_ids TEXT;
    ALTER TABLE routines ADD COLUMN for_ids TEXT;
    """,
    # 38: taking back a tick, and an alert of its own for an event or task, rung by the phone's calendar app through the calendar link (F4):
    # minutes before it starts (a whole day starts at midnight, so -480 is 08:00 that morning), 'none', or empty for
    # the link's own choice.
    """
    ALTER TABLE events ADD COLUMN alert TEXT;
    ALTER TABLE tasks ADD COLUMN alert TEXT;
    -- A tick taken back (ticked by mistake). Completions stay append-only; an undone one is left out of every count.
    CREATE TABLE task_undos (
      completion_id INTEGER PRIMARY KEY REFERENCES task_completions(id), person_id INTEGER REFERENCES people(id), at TEXT NOT NULL);
    DROP VIEW v_task_completions;
    CREATE VIEW v_task_completions AS
      SELECT c.id AS completion_id, substr(c.at, 1, 7) AS month, c.at, t.title, c.due_on, h.name AS person
      FROM task_completions c JOIN tasks t ON t.id = c.task_id LEFT JOIN people h ON h.id = c.person_id
      WHERE c.id NOT IN (SELECT completion_id FROM task_undos);
    """,
    # 39: each phone chooses what sends it a push (Web Push): the day's list, tasks' and appointments' own alerts, bins.
    """
    ALTER TABLE push_subscriptions ADD COLUMN kinds TEXT NOT NULL DEFAULT 'day,tasks,events';
    """,
    # 40: the market for a shopping list line. Chosen for the line, remembered for the product; without a choice the
    # list suggests where the family buys it most (its receipts).
    """
    ALTER TABLE shopping_items ADD COLUMN market TEXT;
    ALTER TABLE products ADD COLUMN market TEXT;
    """,
    # 41: an imported plan for several people, such as both parents for a school plan: their ids as ",1,2," (as in 37).
    # Set, it replaces person_id; Yusri offers the same people the next time the plan is imported.
    """
    ALTER TABLE import_sources ADD COLUMN for_ids TEXT;
    """,
    # 42: contracts, papers and warranties (C1–C7). Only what the family typed or confirmed from their own documents;
    # code works out the last day to cancel from it. Prices keep their history, each from its own date, so totals
    # across a price change stay right. Contract costs stay apart from receipt spending: nothing is counted twice.
    """
    CREATE TABLE contracts (
      id INTEGER PRIMARY KEY,
      kind TEXT NOT NULL DEFAULT 'contract' CHECK (kind IN ('contract', 'paper', 'warranty')),
      category TEXT NOT NULL DEFAULT 'other',
      name TEXT NOT NULL, provider TEXT, person_id INTEGER REFERENCES people(id),
      every_months INTEGER NOT NULL DEFAULT 1 CHECK (every_months IN (1, 3, 6, 12)),
      starts_on TEXT, term_ends_on TEXT, renews_months INTEGER NOT NULL DEFAULT 0 CHECK (renews_months >= 0),
      notice_count INTEGER CHECK (notice_count >= 0), notice_unit TEXT CHECK (notice_unit IN ('days', 'weeks', 'months')),
      cancel_by TEXT, number TEXT, note TEXT,
      status TEXT NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'cancelled', 'ended')),
      cancelled_on TEXT, cancelled_how TEXT, confirmed INTEGER NOT NULL DEFAULT 0, ends_on TEXT,
      expires_on TEXT, remind_months INTEGER CHECK (remind_months >= 0),
      purchase_id INTEGER REFERENCES purchases(id),
      created_by INTEGER REFERENCES people(id), created_at TEXT NOT NULL, removed_at TEXT);
    CREATE TABLE contract_prices (
      id INTEGER PRIMARY KEY, contract_id INTEGER NOT NULL REFERENCES contracts(id),
      price_cents INTEGER NOT NULL CHECK (price_cents >= 0), from_on TEXT NOT NULL, created_at TEXT NOT NULL);
    CREATE INDEX contract_prices_contract ON contract_prices(contract_id, from_on);
    """,
    # 43: a market entry corrected by hand (#15). `fixed` lists the fields a person typed ("name,pack"); a later
    # import never changes them, and undoing an import leaves them as typed.
    """
    ALTER TABLE market_products ADD COLUMN fixed TEXT;
    ALTER TABLE market_products ADD COLUMN fixed_by INTEGER REFERENCES people(id);
    ALTER TABLE market_products ADD COLUMN fixed_at TEXT;
    """,
    # 44: training data, only when an admin switched it on (household/training.py): a grown-up's ✓ (the question was
    # understood right) or ✗ with what they meant instead, one of training.CHOICES, or none when they weren't sure.
    """
    ALTER TABLE requests ADD COLUMN checked TEXT CHECK (checked IN ('right', 'wrong'));
    ALTER TABLE requests ADD COLUMN meant TEXT;
    ALTER TABLE requests ADD COLUMN checked_at TEXT;
    """,
    # 45: a child's line set as not planned (a vaccination the family and doctor decided against, given abroad, or not
    # needed). It stays on the list with an optional short note, has no reminder and is never counted as missed.
    """
    ALTER TABLE child_checks ADD COLUMN skipped_at TEXT;
    ALTER TABLE child_checks ADD COLUMN skip_note TEXT;
    """,
    # 46: the language of a market file's names ("de" or "en"), told by an Open Food Facts file or guessed from the
    # words, and changeable before importing. A scan under Stock → Add puts the name into the box of its language.
    # Empty for a file without names and for imports made before. name_import_id is the import that last brought an
    # entry's name, so a later price list without names doesn't change which language it is in.
    """
    ALTER TABLE market_imports ADD COLUMN name_language TEXT CHECK (name_language IN ('de', 'en'));
    ALTER TABLE market_products ADD COLUMN name_import_id INTEGER REFERENCES market_imports(id);
    """,
    # 47: the price check reads each product's items added by hand; this finds them without reading the whole table.
    """
    CREATE INDEX additions_product ON additions(product_id);
    """,
    # 48: stars and rewards for children's routines (household/stars.py). A routine's ticks earn its stars (0 for
    # none); a parent's rewards per child, and each time one was given. Stars count from today, not for the past.
    """
    ALTER TABLE routines ADD COLUMN stars INTEGER NOT NULL DEFAULT 1 CHECK (stars BETWEEN 0 AND 10);
    CREATE TABLE rewards (
      id INTEGER PRIMARY KEY, person_id INTEGER NOT NULL REFERENCES people(id), name TEXT NOT NULL,
      stars INTEGER NOT NULL CHECK (stars BETWEEN 1 AND 1000), created_by INTEGER REFERENCES people(id), created_at TEXT NOT NULL, removed_at TEXT);
    CREATE TABLE reward_redemptions (
      id INTEGER PRIMARY KEY, reward_id INTEGER NOT NULL REFERENCES rewards(id), person_id INTEGER NOT NULL REFERENCES people(id),
      stars INTEGER NOT NULL, by_person INTEGER REFERENCES people(id), at TEXT NOT NULL);
    INSERT OR IGNORE INTO settings (key, value, updated_at) VALUES ('stars_since', date('now', 'localtime'), datetime('now'));
    """,
    # 49: snapshot each tick's original award. Edits and reassignment never rewrite earned history.
    """
    ALTER TABLE routine_ticks ADD COLUMN earned_person_id INTEGER REFERENCES people(id);
    ALTER TABLE routine_ticks ADD COLUMN earned_stars INTEGER CHECK (earned_stars BETWEEN 0 AND 10);
    ALTER TABLE routine_ticks ADD COLUMN earned_name TEXT;
    UPDATE routine_ticks SET
      earned_person_id = (SELECT r.person_id FROM routines r JOIN people p ON p.id = r.person_id
        WHERE r.id = routine_ticks.routine_id AND p.born_on IS NOT NULL AND p.role != 'admin'
        AND routine_ticks.on_date >= (SELECT value FROM settings WHERE key = 'stars_since')),
      earned_stars = COALESCE((SELECT r.stars FROM routines r JOIN people p ON p.id = r.person_id
        WHERE r.id = routine_ticks.routine_id AND p.born_on IS NOT NULL AND p.role != 'admin'
        AND routine_ticks.on_date >= (SELECT value FROM settings WHERE key = 'stars_since')), 0),
      earned_name = (SELECT name FROM routines WHERE id = routine_ticks.routine_id) WHERE done = 1;
    CREATE TRIGGER routine_award_insert AFTER INSERT ON routine_ticks
      WHEN NEW.done = 1 AND NEW.earned_stars IS NULL BEGIN
      UPDATE routine_ticks SET
      earned_person_id = (SELECT r.person_id FROM routines r JOIN people p ON p.id = r.person_id
        WHERE r.id = routine_ticks.routine_id AND p.born_on IS NOT NULL AND p.role != 'admin'
        AND routine_ticks.on_date >= (SELECT value FROM settings WHERE key = 'stars_since')),
      earned_stars = COALESCE((SELECT r.stars FROM routines r JOIN people p ON p.id = r.person_id
        WHERE r.id = routine_ticks.routine_id AND p.born_on IS NOT NULL AND p.role != 'admin'
        AND routine_ticks.on_date >= (SELECT value FROM settings WHERE key = 'stars_since')), 0),
      earned_name = (SELECT name FROM routines WHERE id = routine_ticks.routine_id) WHERE routine_id = NEW.routine_id AND on_date = NEW.on_date AND slot = NEW.slot;
    END;
    CREATE TRIGGER routine_award_tick AFTER UPDATE OF done ON routine_ticks
      WHEN NEW.done = 1 AND NEW.earned_stars IS NULL BEGIN
      UPDATE routine_ticks SET
      earned_person_id = (SELECT r.person_id FROM routines r JOIN people p ON p.id = r.person_id
        WHERE r.id = routine_ticks.routine_id AND p.born_on IS NOT NULL AND p.role != 'admin'
        AND routine_ticks.on_date >= (SELECT value FROM settings WHERE key = 'stars_since')),
      earned_stars = COALESCE((SELECT r.stars FROM routines r JOIN people p ON p.id = r.person_id
        WHERE r.id = routine_ticks.routine_id AND p.born_on IS NOT NULL AND p.role != 'admin'
        AND routine_ticks.on_date >= (SELECT value FROM settings WHERE key = 'stars_since')), 0),
      earned_name = (SELECT name FROM routines WHERE id = routine_ticks.routine_id) WHERE routine_id = NEW.routine_id AND on_date = NEW.on_date AND slot = NEW.slot;
    END;
    CREATE INDEX routine_awards_person ON routine_ticks(earned_person_id);
    """,
    # 50: explicitly uploaded household photographs; included in database backups.
    """
    CREATE TABLE photo_albums (id INTEGER PRIMARY KEY, name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 80));
    CREATE TABLE photos (id INTEGER PRIMARY KEY, name TEXT NOT NULL, digest TEXT NOT NULL UNIQUE,
      image BLOB NOT NULL, thumbnail BLOB NOT NULL, width INTEGER NOT NULL, height INTEGER NOT NULL,
      featured INTEGER NOT NULL DEFAULT 1 CHECK(featured IN (0,1)), position INTEGER NOT NULL, created_at TEXT NOT NULL);
    CREATE TABLE photo_album_items (photo_id INTEGER NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
      album_id INTEGER NOT NULL REFERENCES photo_albums(id) ON DELETE CASCADE, PRIMARY KEY(photo_id, album_id));
    """,
    # 51: each reward can choose its dashboard celebration.
    """
    ALTER TABLE rewards ADD COLUMN effect TEXT NOT NULL DEFAULT 'stars'
      CHECK(effect IN ('stars','fireworks','balloons','confetti','hearts'));
    """,
    # 52: optional time for a task, shown in its calendar day.
    """
    ALTER TABLE tasks ADD COLUMN start_time TEXT;
    """,
    # 53: each person chooses the illustration color set for routine activities, independent of gender.
    """
    ALTER TABLE people ADD COLUMN routine_icon_set TEXT NOT NULL DEFAULT 'neutral'
      CHECK (routine_icon_set IN ('neutral','pink','blue'));
    """,
    # 54: keep a private full name for account management and use a short nickname throughout the app.
    """
    ALTER TABLE people ADD COLUMN nickname TEXT NOT NULL DEFAULT '' CHECK (length(nickname) <= 8);
    UPDATE people SET nickname = substr(
      CASE WHEN instr(trim(name), ' ') > 0 THEN substr(trim(name), 1, instr(trim(name), ' ') - 1) ELSE trim(name) END,
      1, 8);
    CREATE TRIGGER people_nickname_default AFTER INSERT ON people WHEN NEW.nickname = '' BEGIN
      UPDATE people SET nickname = substr(
        CASE WHEN instr(trim(NEW.name), ' ') > 0 THEN substr(trim(NEW.name), 1, instr(trim(NEW.name), ' ') - 1) ELSE trim(NEW.name) END,
        1, 8) WHERE id = NEW.id;
    END;
    """,
    # 55: Statistics, exports and the views behind them name people by their nickname; the full name stays in People.
    """
    DROP VIEW v_stock_events;
    CREATE VIEW v_stock_events AS
      SELECT e.id AS event_id, e.at, substr(e.at, 1, 10) AS day, substr(e.at, 1, 7) AS month, e.reason, e.change,
             d.id AS product_id, d.name AS product, d.category, d.unit, h.nickname AS person
      FROM stock_events e JOIN products d ON d.id = e.product_id LEFT JOIN people h ON h.id = e.person_id;
    DROP VIEW v_purchases;
    CREATE VIEW v_purchases AS
      SELECT p.id AS purchase_id, r.id AS receipt_id, r.purchased_on, substr(r.purchased_on, 1, 7) AS month,
             r.store, r.branch, d.id AS product_id, d.name AS product, COALESCE(p.brand, d.brand) AS brand,
             COALESCE(p.barcode, d.barcode) AS barcode, p.category, p.quantity, p.unit, p.pack_amount, p.pack_unit,
             p.price_cents, r.currency, p.price_terms, p.produced_on, p.expires_on, p.note, h.nickname AS person
      FROM purchases p JOIN receipts r ON r.id = p.receipt_id JOIN products d ON d.id = p.product_id
      LEFT JOIN people h ON h.id = r.person_id
      WHERE r.voided_at IS NULL;
    DROP VIEW v_additions;
    CREATE VIEW v_additions AS
      SELECT a.id AS addition_id, substr(a.at, 1, 10) AS added_on, substr(a.at, 1, 7) AS month, d.id AS product_id,
             d.name AS product, COALESCE(a.brand, d.brand) AS brand, COALESCE(a.barcode, d.barcode) AS barcode, a.category,
             a.quantity, a.unit, a.pack_amount, a.pack_unit, a.price_cents, a.estimated_cents, a.estimate_basis,
             CASE WHEN a.price_cents IS NOT NULL THEN 'entered' WHEN a.estimated_cents IS NOT NULL THEN 'estimated'
                  ELSE 'unknown' END AS price_source,
             a.produced_on, a.expires_on, a.note, h.nickname AS person
      FROM additions a JOIN products d ON d.id = a.product_id LEFT JOIN people h ON h.id = a.person_id
      WHERE a.id NOT IN (SELECT addition_id FROM additions_voided);
    DROP VIEW v_task_completions;
    CREATE VIEW v_task_completions AS
      SELECT c.id AS completion_id, substr(c.at, 1, 7) AS month, c.at, t.title, c.due_on, h.nickname AS person
      FROM task_completions c JOIN tasks t ON t.id = c.task_id LEFT JOIN people h ON h.id = c.person_id
      WHERE c.id NOT IN (SELECT completion_id FROM task_undos);
    """,
    # 56: custom PNG artwork belongs to one routine and stays inside database backups.
    """
    CREATE TABLE routine_custom_icons (
      routine_id INTEGER PRIMARY KEY REFERENCES routines(id) ON DELETE CASCADE,
      image BLOB NOT NULL CHECK (length(image) BETWEEN 1 AND 319488),
      created_at TEXT NOT NULL);
    """,
    # 57: source icon occurrences stay separate from legacy bin-key pickups.
    """
    CREATE TABLE waste_icon_occurrences (
      source_fingerprint TEXT NOT NULL, icon_id TEXT NOT NULL,
      day TEXT NOT NULL, observed_color TEXT NOT NULL, created_at TEXT NOT NULL,
      PRIMARY KEY (source_fingerprint, icon_id));
    CREATE INDEX waste_icon_day ON waste_icon_occurrences(day);
    """,
    # 58: a person's own settings (look, Home cards, tabs, sort orders) follow them to every device, and each person's
    # routines keep one order for the whole family.
    """
    ALTER TABLE people ADD COLUMN prefs TEXT NOT NULL DEFAULT '{}';
    ALTER TABLE routines ADD COLUMN position INTEGER;
    """,
    # 59: a reward can be renamed, so each time it was given keeps the name it had then, like a tick keeps its routine's.
    """
    ALTER TABLE reward_redemptions ADD COLUMN name TEXT;
    UPDATE reward_redemptions SET name = (SELECT w.name FROM rewards w WHERE w.id = reward_redemptions.reward_id);
    """,
    # 60: family routines: a routine with its picture kept once and added to any person, so a picture shared by
    # several people is stored one time. Removing one keeps it for the routines that already use it.
    """
    CREATE TABLE family_routines (
      id INTEGER PRIMARY KEY,
      name TEXT NOT NULL,
      stars INTEGER NOT NULL DEFAULT 0 CHECK (stars BETWEEN 0 AND 10),
      image BLOB CHECK (image IS NULL OR length(image) BETWEEN 1 AND 319488),
      created_by INTEGER REFERENCES people(id),
      created_at TEXT NOT NULL,
      removed_at TEXT);
    ALTER TABLE routines ADD COLUMN family_routine_id INTEGER REFERENCES family_routines(id);
    """,

    # A family-made category in both languages (Hadi, 4 Dec 2026), the same idea as the names table: the stored word
    # stays the key that products and receipt lines point at, and only what a person reads changes. en and de start as
    # that word, so an untranslated category reads as it was typed, exactly as before.
    """
    ALTER TABLE categories ADD COLUMN en TEXT;
    ALTER TABLE categories ADD COLUMN de TEXT;
    ALTER TABLE categories ADD COLUMN source TEXT CHECK (source IN ('model', 'person'));
    ALTER TABLE categories ADD COLUMN model TEXT;
    ALTER TABLE categories ADD COLUMN updated_at TEXT;
    UPDATE categories SET en = name, de = name WHERE en IS NULL;
    """,
    # Whose data an account may see, set by an admin (Hadi, 5 Dec 2026). NULL means the starting rule in `may_see()`:
    # a grown-up sees the children's entries as well as their own, a child only their own. An admin who taps the
    # people on the access card stores an explicit ",id,id," list here instead. The family's shared entries (nobody
    # named) and anything naming the person are never in this list: they always reach everyone.
    """
    ALTER TABLE people ADD COLUMN may_see TEXT;
    """,
    # The country whose check-up schedule a child's lines came from (Hadi, 9 Dec 2026), so Yusri works in any country
    # and not only in Germany. A child keeps it: a family that moves to another country still reads its own booklet,
    # and a code such as U3 stays a German U3. NULL means no country's schedule, which is what every country without a
    # pack in household/checkups/ gets: nothing is filled in. Every child that exists was filled in from the German
    # schedule, the only one Yusri had, so they are marked DE.
    """
    ALTER TABLE people ADD COLUMN checks_country TEXT;
    UPDATE people SET checks_country = 'DE' WHERE born_on IS NOT NULL;
    """,
    # 64: four more celebrations a reward can choose: snow, bubbles, petals and sparkles (Hadi, 10 Dec 2026). The page
    # and the request offered them, but the column's CHECK still allowed only the first five, so saving one failed.
    # SQLite can't change a CHECK in place, so the table is rebuilt with every row and id kept; given rewards point at
    # it, which is why this migration runs with foreign keys off and is checked before it commits (see `create`).
    REBUILD + """
    CREATE TABLE rewards_new (
      id INTEGER PRIMARY KEY, person_id INTEGER NOT NULL REFERENCES people(id), name TEXT NOT NULL,
      stars INTEGER NOT NULL CHECK (stars BETWEEN 1 AND 1000), created_by INTEGER REFERENCES people(id), created_at TEXT NOT NULL, removed_at TEXT,
      effect TEXT NOT NULL DEFAULT 'stars'
      CHECK(effect IN ('stars','fireworks','balloons','confetti','hearts','snow','bubbles','petals','sparkles')));
    INSERT INTO rewards_new (id, person_id, name, stars, created_by, created_at, removed_at, effect)
      SELECT id, person_id, name, stars, created_by, created_at, removed_at, effect FROM rewards;
    DROP TABLE rewards;
    ALTER TABLE rewards_new RENAME TO rewards;
    """,
    # 65: a receipt text corrected on Stock translation (Hadi, 11 Dec 2026). Receipt lines are append-only and keep
    # what was read; this says what a misread text really is, so the page shows the corrected text and the next
    # receipt matches either spelling to the same product.
    """
    CREATE TABLE text_fixes (
      raw_name TEXT PRIMARY KEY COLLATE NOCASE, fixed TEXT NOT NULL, product_id INTEGER NOT NULL REFERENCES products(id),
      fixed_at TEXT NOT NULL);
    """,
    # 66: every row of a table that syncs gets a name of its own that means the same thing on every device, so
    # the phones can sync (MS1). The integer id stays the local key: a phone opens a copy of this database
    # unchanged and every query in the app keeps working. `uuid` is the row's name across devices, `changed_at`
    # when it was last written (the server's own stamp format) and `changed_by` which device wrote it, in the
    # order the phone adds them (apps/ios/gen/schema.py's PHONE_SYNC_COLUMNS).
    #
    # Only the twelve tables household/sync.py syncs get them (Hadi, 11 December 2026). The other forty would
    # carry three columns no code reads, and `market_products` alone -- 238,700 rows of shop prices a phone never
    # edits -- would add 30 MB to this file and to every backup of it. Measured on his own database: twelve
    # tables is 0.03 s and leaves the file at 37.8 MB, all fifty-two was 2.35 s and 70.0 MB. The phone is not
    # affected either way, because its generator adds the three columns to any table the server did not give them
    # to and creates the index IF NOT EXISTS. Should a table need to sync later, that is a new migration -- the
    # normal way -- and far better than carrying dead columns now. `sync.NEVER_SYNC` records a reason for every
    # table left out, and a test fails on a table in neither list.
    """
    -- The three columns, on the tables that sync, in the order the phone adds them.
    ALTER TABLE child_checks ADD COLUMN uuid TEXT;
    ALTER TABLE child_checks ADD COLUMN changed_at TEXT;
    ALTER TABLE child_checks ADD COLUMN changed_by TEXT;
    ALTER TABLE events ADD COLUMN uuid TEXT;
    ALTER TABLE events ADD COLUMN changed_at TEXT;
    ALTER TABLE events ADD COLUMN changed_by TEXT;
    ALTER TABLE products ADD COLUMN uuid TEXT;
    ALTER TABLE products ADD COLUMN changed_at TEXT;
    ALTER TABLE products ADD COLUMN changed_by TEXT;
    ALTER TABLE receipts ADD COLUMN uuid TEXT;
    ALTER TABLE receipts ADD COLUMN changed_at TEXT;
    ALTER TABLE receipts ADD COLUMN changed_by TEXT;
    ALTER TABLE reward_redemptions ADD COLUMN uuid TEXT;
    ALTER TABLE reward_redemptions ADD COLUMN changed_at TEXT;
    ALTER TABLE reward_redemptions ADD COLUMN changed_by TEXT;
    ALTER TABLE rewards ADD COLUMN uuid TEXT;
    ALTER TABLE rewards ADD COLUMN changed_at TEXT;
    ALTER TABLE rewards ADD COLUMN changed_by TEXT;
    ALTER TABLE routine_ticks ADD COLUMN uuid TEXT;
    ALTER TABLE routine_ticks ADD COLUMN changed_at TEXT;
    ALTER TABLE routine_ticks ADD COLUMN changed_by TEXT;
    ALTER TABLE routines ADD COLUMN uuid TEXT;
    ALTER TABLE routines ADD COLUMN changed_at TEXT;
    ALTER TABLE routines ADD COLUMN changed_by TEXT;
    ALTER TABLE shopping_items ADD COLUMN uuid TEXT;
    ALTER TABLE shopping_items ADD COLUMN changed_at TEXT;
    ALTER TABLE shopping_items ADD COLUMN changed_by TEXT;
    ALTER TABLE stock_events ADD COLUMN uuid TEXT;
    ALTER TABLE stock_events ADD COLUMN changed_at TEXT;
    ALTER TABLE stock_events ADD COLUMN changed_by TEXT;
    ALTER TABLE task_completions ADD COLUMN uuid TEXT;
    ALTER TABLE task_completions ADD COLUMN changed_at TEXT;
    ALTER TABLE task_completions ADD COLUMN changed_by TEXT;
    ALTER TABLE tasks ADD COLUMN uuid TEXT;
    ALTER TABLE tasks ADD COLUMN changed_at TEXT;
    ALTER TABLE tasks ADD COLUMN changed_by TEXT;

    -- Naming rows that are already here is a write, and two of these tables refuse one. The guards come
    -- back further down, inside this same transaction.
    DROP TRIGGER events_keep_u;
    DROP TRIGGER completions_keep_u;

    -- Every row here now gets a name. `changed_at` takes the row's own stamp where it has one, so a
    -- phone syncing for the first time is told when the row really changed, not when this migration ran.
    UPDATE child_checks SET uuid = lower(hex(randomblob(4)) || '-' || hex(randomblob(2)) || '-4' || substr(hex(randomblob(2)), 2) || '-' || substr('89ab', abs(random()) % 4 + 1, 1) || substr(hex(randomblob(2)), 2) || '-' || hex(randomblob(6))),
      changed_at = COALESCE(created_at, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')), changed_by = 'server';
    UPDATE events SET uuid = lower(hex(randomblob(4)) || '-' || hex(randomblob(2)) || '-4' || substr(hex(randomblob(2)), 2) || '-' || substr('89ab', abs(random()) % 4 + 1, 1) || substr(hex(randomblob(2)), 2) || '-' || hex(randomblob(6))),
      changed_at = COALESCE(created_at, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')), changed_by = 'server';
    UPDATE products SET uuid = lower(hex(randomblob(4)) || '-' || hex(randomblob(2)) || '-4' || substr(hex(randomblob(2)), 2) || '-' || substr('89ab', abs(random()) % 4 + 1, 1) || substr(hex(randomblob(2)), 2) || '-' || hex(randomblob(6))),
      changed_at = COALESCE(created_at, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')), changed_by = 'server';
    UPDATE receipts SET uuid = lower(hex(randomblob(4)) || '-' || hex(randomblob(2)) || '-4' || substr(hex(randomblob(2)), 2) || '-' || substr('89ab', abs(random()) % 4 + 1, 1) || substr(hex(randomblob(2)), 2) || '-' || hex(randomblob(6))),
      changed_at = COALESCE(created_at, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')), changed_by = 'server';
    UPDATE reward_redemptions SET uuid = lower(hex(randomblob(4)) || '-' || hex(randomblob(2)) || '-4' || substr(hex(randomblob(2)), 2) || '-' || substr('89ab', abs(random()) % 4 + 1, 1) || substr(hex(randomblob(2)), 2) || '-' || hex(randomblob(6))),
      changed_at = COALESCE(at, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')), changed_by = 'server';
    UPDATE rewards SET uuid = lower(hex(randomblob(4)) || '-' || hex(randomblob(2)) || '-4' || substr(hex(randomblob(2)), 2) || '-' || substr('89ab', abs(random()) % 4 + 1, 1) || substr(hex(randomblob(2)), 2) || '-' || hex(randomblob(6))),
      changed_at = COALESCE(created_at, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')), changed_by = 'server';
    UPDATE routine_ticks SET uuid = lower(hex(randomblob(4)) || '-' || hex(randomblob(2)) || '-4' || substr(hex(randomblob(2)), 2) || '-' || substr('89ab', abs(random()) % 4 + 1, 1) || substr(hex(randomblob(2)), 2) || '-' || hex(randomblob(6))),
      changed_at = COALESCE(at, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')), changed_by = 'server';
    UPDATE routines SET uuid = lower(hex(randomblob(4)) || '-' || hex(randomblob(2)) || '-4' || substr(hex(randomblob(2)), 2) || '-' || substr('89ab', abs(random()) % 4 + 1, 1) || substr(hex(randomblob(2)), 2) || '-' || hex(randomblob(6))),
      changed_at = COALESCE(created_at, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')), changed_by = 'server';
    UPDATE shopping_items SET uuid = lower(hex(randomblob(4)) || '-' || hex(randomblob(2)) || '-4' || substr(hex(randomblob(2)), 2) || '-' || substr('89ab', abs(random()) % 4 + 1, 1) || substr(hex(randomblob(2)), 2) || '-' || hex(randomblob(6))),
      changed_at = COALESCE(added_at, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')), changed_by = 'server';
    UPDATE stock_events SET uuid = lower(hex(randomblob(4)) || '-' || hex(randomblob(2)) || '-4' || substr(hex(randomblob(2)), 2) || '-' || substr('89ab', abs(random()) % 4 + 1, 1) || substr(hex(randomblob(2)), 2) || '-' || hex(randomblob(6))),
      changed_at = COALESCE(at, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')), changed_by = 'server';
    UPDATE task_completions SET uuid = lower(hex(randomblob(4)) || '-' || hex(randomblob(2)) || '-4' || substr(hex(randomblob(2)), 2) || '-' || substr('89ab', abs(random()) % 4 + 1, 1) || substr(hex(randomblob(2)), 2) || '-' || hex(randomblob(6))),
      changed_at = COALESCE(at, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')), changed_by = 'server';
    UPDATE tasks SET uuid = lower(hex(randomblob(4)) || '-' || hex(randomblob(2)) || '-4' || substr(hex(randomblob(2)), 2) || '-' || substr('89ab', abs(random()) % 4 + 1, 1) || substr(hex(randomblob(2)), 2) || '-' || hex(randomblob(6))),
      changed_at = COALESCE(created_at, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')), changed_by = 'server';

    CREATE TRIGGER events_keep_u BEFORE UPDATE ON stock_events BEGIN SELECT RAISE(ABORT, 'append_only'); END;
    CREATE TRIGGER completions_keep_u BEFORE UPDATE ON task_completions BEGIN SELECT RAISE(ABORT, 'append_only'); END;

    -- One name per table. Partial, so rows still waiting for a name do not collide with each other.
    CREATE UNIQUE INDEX uuid_child_checks ON child_checks(uuid) WHERE uuid IS NOT NULL;
    CREATE UNIQUE INDEX uuid_events ON events(uuid) WHERE uuid IS NOT NULL;
    CREATE UNIQUE INDEX uuid_products ON products(uuid) WHERE uuid IS NOT NULL;
    CREATE UNIQUE INDEX uuid_receipts ON receipts(uuid) WHERE uuid IS NOT NULL;
    CREATE UNIQUE INDEX uuid_reward_redemptions ON reward_redemptions(uuid) WHERE uuid IS NOT NULL;
    CREATE UNIQUE INDEX uuid_rewards ON rewards(uuid) WHERE uuid IS NOT NULL;
    CREATE UNIQUE INDEX uuid_routine_ticks ON routine_ticks(uuid) WHERE uuid IS NOT NULL;
    CREATE UNIQUE INDEX uuid_routines ON routines(uuid) WHERE uuid IS NOT NULL;
    CREATE UNIQUE INDEX uuid_shopping_items ON shopping_items(uuid) WHERE uuid IS NOT NULL;
    CREATE UNIQUE INDEX uuid_stock_events ON stock_events(uuid) WHERE uuid IS NOT NULL;
    CREATE UNIQUE INDEX uuid_task_completions ON task_completions(uuid) WHERE uuid IS NOT NULL;
    CREATE UNIQUE INDEX uuid_tasks ON tasks(uuid) WHERE uuid IS NOT NULL;
    """,
    # 67: the operation log, and what each phone has seen. Every insert, update and delete of a table that syncs
    # is written here by the table's own trigger, so a write from any of the 83 modules is recorded without one
    # of them being changed. The update trigger asks that the row already had a name: the one write that gives an
    # unnamed row its name is its first appearance, and household/sync.py writes that line as an 'insert'. The log holds no copy of the row: table, name, kind and stamp are enough, and the
    # endpoint reads the row itself when it sends it. That is deliberate — a log that copied the columns would
    # have to be rewritten by every later migration that adds one, and the day somebody forgot, the column would
    # quietly stop reaching the phones. A delete leaves its line behind for good (the log is append-only), which
    # is how an erased child stays erased when another device offers its old rows back.
    """
    CREATE TABLE sync_ops (
      id INTEGER PRIMARY KEY, table_name TEXT NOT NULL, row_uuid TEXT NOT NULL,
      kind TEXT NOT NULL CHECK (kind IN ('insert', 'update', 'delete')),
      changed_at TEXT, changed_by TEXT, at TEXT NOT NULL);
    CREATE INDEX sync_ops_row ON sync_ops(row_uuid, id);
    CREATE INDEX sync_ops_table ON sync_ops(table_name, id);
    CREATE TRIGGER sync_ops_keep_u BEFORE UPDATE ON sync_ops BEGIN SELECT RAISE(ABORT, 'append_only'); END;
    CREATE TRIGGER sync_ops_keep_d BEFORE DELETE ON sync_ops BEGIN SELECT RAISE(ABORT, 'append_only'); END;
    CREATE TABLE sync_devices (
      device TEXT PRIMARY KEY, person_id INTEGER REFERENCES people(id),
      seen_op INTEGER NOT NULL DEFAULT 0, last_sync TEXT NOT NULL);

    CREATE TRIGGER ops_child_checks_i AFTER INSERT ON child_checks WHEN NEW.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('child_checks', NEW.uuid, 'insert', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_child_checks_u AFTER UPDATE ON child_checks WHEN NEW.uuid IS NOT NULL AND OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('child_checks', NEW.uuid, 'update', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_child_checks_d AFTER DELETE ON child_checks WHEN OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('child_checks', OLD.uuid, 'delete', OLD.changed_at, OLD.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_events_i AFTER INSERT ON events WHEN NEW.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('events', NEW.uuid, 'insert', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_events_u AFTER UPDATE ON events WHEN NEW.uuid IS NOT NULL AND OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('events', NEW.uuid, 'update', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_events_d AFTER DELETE ON events WHEN OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('events', OLD.uuid, 'delete', OLD.changed_at, OLD.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_products_i AFTER INSERT ON products WHEN NEW.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('products', NEW.uuid, 'insert', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_products_u AFTER UPDATE ON products WHEN NEW.uuid IS NOT NULL AND OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('products', NEW.uuid, 'update', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_products_d AFTER DELETE ON products WHEN OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('products', OLD.uuid, 'delete', OLD.changed_at, OLD.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_receipts_i AFTER INSERT ON receipts WHEN NEW.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('receipts', NEW.uuid, 'insert', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_receipts_u AFTER UPDATE ON receipts WHEN NEW.uuid IS NOT NULL AND OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('receipts', NEW.uuid, 'update', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_receipts_d AFTER DELETE ON receipts WHEN OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('receipts', OLD.uuid, 'delete', OLD.changed_at, OLD.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_reward_redemptions_i AFTER INSERT ON reward_redemptions WHEN NEW.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('reward_redemptions', NEW.uuid, 'insert', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_reward_redemptions_u AFTER UPDATE ON reward_redemptions WHEN NEW.uuid IS NOT NULL AND OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('reward_redemptions', NEW.uuid, 'update', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_reward_redemptions_d AFTER DELETE ON reward_redemptions WHEN OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('reward_redemptions', OLD.uuid, 'delete', OLD.changed_at, OLD.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_rewards_i AFTER INSERT ON rewards WHEN NEW.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('rewards', NEW.uuid, 'insert', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_rewards_u AFTER UPDATE ON rewards WHEN NEW.uuid IS NOT NULL AND OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('rewards', NEW.uuid, 'update', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_rewards_d AFTER DELETE ON rewards WHEN OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('rewards', OLD.uuid, 'delete', OLD.changed_at, OLD.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_routine_ticks_i AFTER INSERT ON routine_ticks WHEN NEW.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('routine_ticks', NEW.uuid, 'insert', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_routine_ticks_u AFTER UPDATE ON routine_ticks WHEN NEW.uuid IS NOT NULL AND OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('routine_ticks', NEW.uuid, 'update', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_routine_ticks_d AFTER DELETE ON routine_ticks WHEN OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('routine_ticks', OLD.uuid, 'delete', OLD.changed_at, OLD.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_routines_i AFTER INSERT ON routines WHEN NEW.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('routines', NEW.uuid, 'insert', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_routines_u AFTER UPDATE ON routines WHEN NEW.uuid IS NOT NULL AND OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('routines', NEW.uuid, 'update', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_routines_d AFTER DELETE ON routines WHEN OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('routines', OLD.uuid, 'delete', OLD.changed_at, OLD.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_shopping_items_i AFTER INSERT ON shopping_items WHEN NEW.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('shopping_items', NEW.uuid, 'insert', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_shopping_items_u AFTER UPDATE ON shopping_items WHEN NEW.uuid IS NOT NULL AND OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('shopping_items', NEW.uuid, 'update', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_shopping_items_d AFTER DELETE ON shopping_items WHEN OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('shopping_items', OLD.uuid, 'delete', OLD.changed_at, OLD.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_stock_events_i AFTER INSERT ON stock_events WHEN NEW.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('stock_events', NEW.uuid, 'insert', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_stock_events_u AFTER UPDATE ON stock_events WHEN NEW.uuid IS NOT NULL AND OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('stock_events', NEW.uuid, 'update', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_stock_events_d AFTER DELETE ON stock_events WHEN OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('stock_events', OLD.uuid, 'delete', OLD.changed_at, OLD.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_task_completions_i AFTER INSERT ON task_completions WHEN NEW.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('task_completions', NEW.uuid, 'insert', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_task_completions_u AFTER UPDATE ON task_completions WHEN NEW.uuid IS NOT NULL AND OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('task_completions', NEW.uuid, 'update', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_task_completions_d AFTER DELETE ON task_completions WHEN OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('task_completions', OLD.uuid, 'delete', OLD.changed_at, OLD.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_tasks_i AFTER INSERT ON tasks WHEN NEW.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('tasks', NEW.uuid, 'insert', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_tasks_u AFTER UPDATE ON tasks WHEN NEW.uuid IS NOT NULL AND OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('tasks', NEW.uuid, 'update', NEW.changed_at, NEW.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    CREATE TRIGGER ops_tasks_d AFTER DELETE ON tasks WHEN OLD.uuid IS NOT NULL BEGIN
      INSERT INTO sync_ops (table_name, row_uuid, kind, changed_at, changed_by, at)
      VALUES ('tasks', OLD.uuid, 'delete', OLD.changed_at, OLD.changed_by, strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));
    END;
    """,
    # 68: calendar links are kept hashed, like every other token (pin_devices, sessions, trusted_devices). Migration 29
    # kept the plaintext so the link could be shown again; a backup is a plain copy of the whole database, so anybody
    # holding one held a working, never-expiring calendar link for every person. Hashing changes only how the token is
    # stored, so a link already in somebody's phone keeps working; it can no longer be shown again, so the page shows
    # it once when it is made and an admin issues a fresh one when somebody needs it again.
    REBUILD + """
    CREATE TABLE calendar_feeds_new (
      id INTEGER PRIMARY KEY, person_id INTEGER NOT NULL REFERENCES people(id), token_hash TEXT NOT NULL UNIQUE,
      bins INTEGER NOT NULL DEFAULT 1, plans INTEGER NOT NULL DEFAULT 1, alerts INTEGER NOT NULL DEFAULT 1,
      created_by INTEGER REFERENCES people(id), created_at TEXT NOT NULL, last_used_at TEXT, revoked_at TEXT);
    INSERT INTO calendar_feeds_new (id, person_id, token_hash, bins, plans, alerts, created_by, created_at, last_used_at, revoked_at)
      SELECT id, person_id, yusri_token_hash(token), bins, plans, alerts, created_by, created_at, last_used_at, revoked_at
      FROM calendar_feeds;
    DROP TABLE calendar_feeds;
    ALTER TABLE calendar_feeds_new RENAME TO calendar_feeds;
    """,
]


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def home_day(at: str) -> str:
    """SQL for the home's own day of a stored moment. Moments are stored in UTC, so what is done at half past midnight on the 1st would otherwise count for
    the day, and the month, before. A moment SQLite cannot read keeps the day it is written with."""
    return f"COALESCE(date({at}, 'localtime'), substr({at}, 1, 10))"


def home_month(at: str) -> str:
    return f"substr({home_day(at)}, 1, 7)"


def new_uuid() -> str:
    """A row's name across devices (migration 66). The same shape the migration's own SQL makes."""
    return str(uuid.uuid4())


def connect(path: pathlib.Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=30, isolation_level=None, check_same_thread=False)  # transactions are opened by hand
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    return db


@contextlib.contextmanager
def tx(conn: sqlite3.Connection):
    """All of it or none of it. Opens BEGIN IMMEDIATE (the write lock is taken at once, so two phones saving together
    wait for each other instead of failing halfway), commits at the end and rolls back on any error, an HTTPException
    included. Inside another tx it becomes a savepoint, so a helper can wrap itself and still be part of the caller's
    transaction: a failure rolls back only its own part, and the caller decides what happens to the rest."""
    if conn.in_transaction:
        name = f"sp_{uuid.uuid4().hex[:12]}"
        conn.execute(f"SAVEPOINT {name}")
        try:
            yield conn
        except BaseException:
            conn.execute(f"ROLLBACK TO {name}")
            conn.execute(f"RELEASE {name}")
            raise
        conn.execute(f"RELEASE {name}")
        return
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")


def create(path: pathlib.Path) -> pathlib.Path | None:
    """Bring the database up to the newest structure. Each migration runs once, in order. Before changing a database
    that already has data, it saves a copy, backups/before-migration-v<old>-to-v<new>-<time>.db, which rotation never
    removes. Returns that copy, or None when nothing was migrated."""
    db = connect(path)
    try:
        return _bring_up(db, path)
    finally:
        db.close()  # also when it breaks off, on a full disk for one: a file still open can't be removed on Windows


def _bring_up(db: sqlite3.Connection, path: pathlib.Path) -> pathlib.Path | None:
    # Migration 68 hashes the calendar links in place, and SQLite has no hash of its own. It is the one hashing path
    # the server has (household/pin.py), imported here rather than at the top: pin imports db, not the other way round.
    from .pin import _token_hash
    db.create_function("yusri_token_hash", 1, _token_hash)
    version = db.execute("PRAGMA user_version").fetchone()[0]
    saved = None
    if 0 < version < len(MIGRATIONS):
        saved = path.parent / "backups" / f"before-migration-v{version}-to-v{len(MIGRATIONS)}-{datetime.now():%Y%m%d-%H%M%S}.db"
        save_copy(db, saved)  # without the copy nothing is changed: the database stays as the older version left it
    for number, script in enumerate(MIGRATIONS[version:], start=version + 1):
        if not script.startswith(REBUILD):
            db.executescript(f"BEGIN; {script}; PRAGMA user_version = {number}; COMMIT;")
            continue
        db.execute("PRAGMA foreign_keys=OFF")  # only outside a transaction does this take effect
        broken = lambda: {tuple(r) for r in db.execute("PRAGMA foreign_key_check")}  # noqa: E731
        before = broken()  # an old broken link elsewhere must not block the update: only a new one stops it
        try:
            db.executescript(f"BEGIN; {script}; PRAGMA user_version = {number};")
            if broken() - before:
                raise sqlite3.IntegrityError(f"migration {number} would break a link between tables")
            db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        db.execute("PRAGMA foreign_keys=ON")
    if version < HASHED_FEEDS <= len(MIGRATIONS):
        # Migration 68 drops the column that held the calendar links in plain text, and SQLite leaves a dropped
        # table's pages lying in the file until something reuses them: the old links would still be readable in the
        # raw bytes of data/household.db. VACUUM rewrites the file, so they are gone from the computer as well. It
        # cannot run inside a transaction, which is why it is here and not in the migration.
        db.execute("VACUUM")
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")  # the vacuumed pages sit in the write-ahead log until this
    return saved


class DiskFull(Exception):
    """There is no room left on the disk for what was to be written. The routes answer it as 507 disk_full."""


def is_disk_full(exc: BaseException, where: pathlib.Path) -> bool:
    """Whether a write failed because the disk is full (or a quota is used up). SQLite sometimes says only "disk I/O error"."""
    if isinstance(exc, OSError):
        return exc.errno in (errno.ENOSPC, errno.EDQUOT)
    code = getattr(exc, "sqlite_errorcode", None)
    return code == sqlite3.SQLITE_FULL or code is not None and code & 0xFF == sqlite3.SQLITE_IOERR and shutil.disk_usage(where).free < 1_000_000


def save_copy(source: sqlite3.Connection, target: pathlib.Path) -> None:
    """A whole copy of an open database, or none: it is written beside its place under another name and gets its own only once
    it is complete. So a copy that broke off is never listed, counted, restored or downloaded as a backup."""
    part = target.with_name(target.name + ".part")
    try:
        target.parent.mkdir(exist_ok=True)
        copy = sqlite3.connect(part)
        try:
            with copy:
                source.backup(copy)
        finally:
            copy.close()
        os.replace(part, target)
    except (OSError, sqlite3.Error) as exc:
        for left in ("", "-journal", "-wal", "-shm"):
            part.with_name(part.name + left).unlink(missing_ok=True)
        if is_disk_full(exc, target.parent.parent):
            logging.getLogger("yusri").error("the disk is full: %s was not written, nothing half-written is left", target.name)
            raise DiskFull(target.name) from exc
        raise


def backup(path: pathlib.Path, target: pathlib.Path) -> None:
    source = connect(path)
    try:
        save_copy(source, target)
    finally:
        source.close()


def may_see(conn, person_id: int | None) -> set[int]:
    """Whose data this account may see, as an admin set it on the access card (`people.may_see`). Their own is always
    in it. With nothing stored the home starts as it always did: a grown-up also sees every child's entries, so both
    parents see the same, and a child sees nobody else's (Hadi, 5 Dec 2026)."""
    if not person_id:
        return set()
    row = conn.execute("SELECT id, born_on, may_see FROM people WHERE id = ?", (person_id,)).fetchone()
    if row is None:
        return {person_id}
    if row["may_see"] is not None:
        picked = {int(x) for x in str(row["may_see"]).strip(",").split(",") if x.strip().isdigit()}
        return picked | {person_id}
    if row["born_on"] is not None:  # a child: only their own
        return {person_id}
    children = conn.execute("SELECT id FROM people WHERE born_on IS NOT NULL AND removed_at IS NULL").fetchall()
    return {person_id, *(r["id"] for r in children)}


def set_may_see(conn, person_id: int, allowed) -> None:
    """Store whose data this account may see. Their own always stays in, so an admin cannot lock someone out of
    their own entries."""
    ids = sorted({int(x) for x in allowed} | {int(person_id)})
    conn.execute("UPDATE people SET may_see = ? WHERE id = ?", ("," + ",".join(str(i) for i in ids) + ",", person_id))


def scope(conn, viewer_id: int | None, subject_id: int | None = None) -> tuple[str, tuple]:
    """The SQL for what this viewer may see, read from the access card's list, narrowed to one person if a page asked.
    Every query that shows plans goes through here, so changing the list takes effect at once: an entry that falls out
    of someone's reach simply stops coming back."""
    if not viewer_id:  # nobody to hold back (no PINs, or an admin, see pin.viewing): only a page's own narrowing
        if not subject_id:
            return "", ()
        return " AND (person_id = ? OR instr(COALESCE(for_ids, ''), ',' || ? || ',') > 0)", (subject_id, subject_id)
    return for_person(viewer_id, may_see(conn, viewer_id), subject_id)


def for_person(person_id: int | None, allowed: set[int] | None = None, subject_id: int | None = None) -> tuple[str, tuple]:
    """What one person sees: the whole family's shared entries (nobody named), their own, an entry that names them,
    and the entries of everyone an admin let them see (`may_see`). `subject_id` only narrows that down to one
    person's entries, for a page that filters by name: it can never widen what the viewer may see, which is why the
    viewer and the person being looked at are two separate arguments (Hadi, 5 Dec 2026)."""
    if not person_id:
        return "", ()
    others = sorted((allowed if allowed is not None else {person_id}) - {person_id})
    clause = ["(person_id IS NULL AND for_ids IS NULL)", "person_id = ?", "instr(COALESCE(for_ids, ''), ',' || ? || ',') > 0"]
    args: list = [person_id, person_id]
    if allowed is None:  # no list to hand: the starting rule, a grown-up also sees the children's
        clause.append("(NOT EXISTS (SELECT 1 FROM people v WHERE v.id = ? AND v.born_on IS NOT NULL)"
                      " AND (person_id IN (SELECT id FROM people WHERE born_on IS NOT NULL)"
                      " OR EXISTS (SELECT 1 FROM people k WHERE k.born_on IS NOT NULL AND instr(COALESCE(for_ids, ''), ',' || k.id || ',') > 0)))")
        args.append(person_id)
    elif others:
        marks = ", ".join("?" for _ in others)
        clause.append(f"person_id IN ({marks})")
        args.extend(others)
        clause.append(" OR ".join(["instr(COALESCE(for_ids, ''), ',' || ? || ',') > 0"] * len(others)))
        args.extend(others)
    who = " AND (" + " OR ".join(clause) + ")"
    if subject_id:  # the page asked for one person: their own entries and the ones naming them, nothing wider
        who += " AND (person_id = ? OR instr(COALESCE(for_ids, ''), ',' || ? || ',') > 0)"
        args.extend([subject_id, subject_id])
    return who, tuple(args)
