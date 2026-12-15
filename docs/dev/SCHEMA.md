# Database schema

> For developers. Every table in the database, with its columns, keys and checks, and an entity diagram per area. Written from the database itself by `scripts/schema_docs.py`, so it cannot drift from the real schema. [Back to the developer guide](README.md) · [Architecture](../ARCHITECTURE.md)

<!-- generated: scripts/schema_docs.py writes everything below; don't edit it by hand -->
The database is one SQLite file, `data/household.db`, at **schema version 68** with **54 tables**. Every change to it is one entry in `MIGRATIONS` in `household/db.py`, which runs once and in order; nothing else creates or alters a table.

## Contents

- [People and sign-in](#people-and-sign-in)
- [Receipts, products and stock](#receipts-products-and-stock)
- [Calendar, tasks and routines](#calendar-tasks-and-routines)
- [Children, bins and papers](#children-bins-and-papers)
- [Market data and imports](#market-data-and-imports)
- [Photos](#photos)
- [Settings, insights and Ask](#settings-insights-and-ask)
- [Sync with the phones](#sync-with-the-phones)
- [Views](#views)
- [Triggers](#triggers)

## People and sign-in

```mermaid
erDiagram
  people {
    INTEGER id PK
    TEXT name
    TEXT language
    TEXT created_at
    TEXT born_on
    TEXT role
    TEXT removed_at
    TEXT pin
    TEXT may
    TEXT icon
    TEXT theme
    TEXT routine_icon_set
    TEXT nickname
    TEXT prefs
    TEXT may_see
    TEXT checks_country
  }
  sessions {
    TEXT token_hash PK
    INTEGER person_id FK
    TEXT created_at
    TEXT expires_at
  }
  trusted_devices {
    TEXT token_hash PK
    INTEGER by_person FK
    TEXT created_at
  }
  push_subscriptions {
    INTEGER id PK
    INTEGER person_id FK
    TEXT endpoint
    TEXT p256dh
    TEXT auth
    TEXT created_at
    TEXT last_sent_at
    TEXT last_error
    TEXT kinds
  }
  push_sent {
    TEXT key PK
    TEXT at
  }
  aliases {
    TEXT raw_name PK
    INTEGER product_id FK
  }
  people ||--o{ push_subscriptions : "person_id"
  people ||--o{ sessions : "person_id"
  people ||--o{ trusted_devices : "by_person"
```

### `people`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `name` | TEXT | required |
| `language` | TEXT | required; default 'en' |
| `created_at` | TEXT | required |
| `born_on` | TEXT |  |
| `role` | TEXT | required; default 'member'; only admin, member |
| `removed_at` | TEXT |  |
| `pin` | TEXT |  |
| `may` | TEXT |  |
| `icon` | TEXT |  |
| `theme` | TEXT |  |
| `routine_icon_set` | TEXT | required; default 'neutral'; only neutral, pink, blue |
| `nickname` | TEXT | required; default '' |
| `prefs` | TEXT | required; default '{}' |
| `may_see` | TEXT |  |
| `checks_country` | TEXT |  |

### `sessions`

| Column | Type | |
|---|---|---|
| `token_hash` | TEXT | primary key |
| `person_id` | INTEGER | → people.id; required |
| `created_at` | TEXT | required |
| `expires_at` | TEXT | required |

### `trusted_devices`

| Column | Type | |
|---|---|---|
| `token_hash` | TEXT | primary key |
| `by_person` | INTEGER | → people.id; required |
| `created_at` | TEXT | required |

### `push_subscriptions`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `person_id` | INTEGER | → people.id; required |
| `endpoint` | TEXT | required |
| `p256dh` | TEXT | required |
| `auth` | TEXT | required |
| `created_at` | TEXT | required |
| `last_sent_at` | TEXT |  |
| `last_error` | TEXT |  |
| `kinds` | TEXT | required; default 'day,tasks,events' |

### `push_sent`

| Column | Type | |
|---|---|---|
| `key` | TEXT | primary key |
| `at` | TEXT | required |

### `aliases`

| Column | Type | |
|---|---|---|
| `raw_name` | TEXT | primary key |
| `product_id` | INTEGER | → products.id; required |

## Receipts, products and stock

```mermaid
erDiagram
  receipts {
    INTEGER id PK
    TEXT store
    TEXT purchased_on
    INTEGER total_cents
    INTEGER lines_cents
    INTEGER person_id FK
    TEXT created_at
    TEXT branch
    TEXT currency
    TEXT voided_at
    INTEGER voided_by FK
    TEXT void_reason
    INTEGER replaces FK
    INTEGER replaced_by FK
    TEXT uuid
    TEXT changed_at
    TEXT changed_by
  }
  purchases {
    INTEGER id PK
    INTEGER receipt_id FK
    INTEGER product_id FK
    TEXT raw_name
    TEXT category
    REAL quantity
    TEXT unit
    INTEGER price_cents
    TEXT produced_on
    TEXT expires_on
    TEXT note
    TEXT brand
    TEXT barcode
    REAL pack_amount
    TEXT pack_unit
    TEXT price_terms
    INTEGER discount_cents
  }
  additions {
    INTEGER id PK
    INTEGER product_id FK
    TEXT barcode
    TEXT brand
    TEXT category
    REAL quantity
    TEXT unit
    REAL pack_amount
    TEXT pack_unit
    INTEGER price_cents
    INTEGER estimated_cents
    TEXT estimate_basis
    TEXT produced_on
    TEXT expires_on
    TEXT note
    INTEGER person_id FK
    TEXT at
  }
  additions_voided {
    INTEGER addition_id PK
    INTEGER replaced_by FK
    TEXT reason
    INTEGER person_id FK
    TEXT at
  }
  products {
    INTEGER id PK
    TEXT name
    TEXT category
    TEXT unit
    TEXT note
    TEXT created_at
    TEXT brand
    TEXT barcode
    TEXT buying
    REAL reorder_at
    REAL pack_amount
    TEXT pack_unit
    TEXT market
    TEXT uuid
    TEXT changed_at
    TEXT changed_by
  }
  categories {
    TEXT name PK
    TEXT created_at
    TEXT en
    TEXT de
    TEXT source
    TEXT model
    TEXT updated_at
  }
  names {
    INTEGER id PK
    TEXT en
    TEXT de
    TEXT source
    TEXT model
    TEXT updated_at
  }
  text_fixes {
    TEXT raw_name PK
    TEXT fixed
    INTEGER product_id FK
    TEXT fixed_at
  }
  stock_events {
    INTEGER id PK
    INTEGER product_id FK
    INTEGER purchase_id FK
    REAL change
    TEXT reason
    INTEGER person_id FK
    TEXT at
    INTEGER addition_id FK
    TEXT uuid
    TEXT changed_at
    TEXT changed_by
  }
  lot_dates {
    INTEGER event_id PK
    TEXT expires_on
    INTEGER person_id FK
    TEXT at
  }
  shopping_items {
    INTEGER id PK
    INTEGER product_id FK
    TEXT name
    REAL quantity
    TEXT unit
    TEXT note
    TEXT source
    TEXT reason
    TEXT runs_out
    TEXT status
    INTEGER receipt_id FK
    INTEGER added_by FK
    TEXT added_at
    TEXT closed_at
    REAL pace_per_week
    TEXT market
    TEXT uuid
    TEXT changed_at
    TEXT changed_by
  }
  extractions {
    INTEGER id PK
    INTEGER draft_id
    INTEGER receipt_id FK
    TEXT status
    TEXT model
    INTEGER prompt_version
    REAL seconds
    TEXT photo_sha256
    TEXT raw
    INTEGER lines_found
    INTEGER adds_up
    INTEGER lines_unchanged
    INTEGER lines_edited
    INTEGER lines_added
    INTEGER lines_removed
    INTEGER header_edited
    TEXT created_at
    TEXT finished_at
    TEXT ai_host
  }
  drafts {
    INTEGER id PK
    INTEGER person_id FK
    TEXT data
    TEXT created_at
  }
  done_ops {
    TEXT op PK
    TEXT at
  }
  model_tests {
    INTEGER id PK
    TEXT model
    TEXT place
    INTEGER version
    INTEGER receipts
    INTEGER lines
    INTEGER lines_right
    INTEGER totals_right
    REAL seconds
    INTEGER ok
    TEXT error
    TEXT at
  }
  products ||--o{ additions : "product_id"
  additions ||--o{ additions_voided : "addition_id"
  additions ||--o{ additions_voided : "replaced_by"
  receipts ||--o{ extractions : "receipt_id"
  stock_events ||--o{ lot_dates : "event_id"
  products ||--o{ purchases : "product_id"
  receipts ||--o{ purchases : "receipt_id"
  receipts ||--o{ receipts : "replaced_by"
  receipts ||--o{ receipts : "replaces"
  products ||--o{ shopping_items : "product_id"
  receipts ||--o{ shopping_items : "receipt_id"
  additions ||--o{ stock_events : "addition_id"
  products ||--o{ stock_events : "product_id"
  purchases ||--o{ stock_events : "purchase_id"
  products ||--o{ text_fixes : "product_id"
```

### `receipts`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `store` | TEXT |  |
| `purchased_on` | TEXT |  |
| `total_cents` | INTEGER |  |
| `lines_cents` | INTEGER | required |
| `person_id` | INTEGER | → people.id |
| `created_at` | TEXT | required |
| `branch` | TEXT |  |
| `currency` | TEXT | required; default 'EUR' |
| `voided_at` | TEXT |  |
| `voided_by` | INTEGER | → people.id |
| `void_reason` | TEXT | only corrected, deleted |
| `replaces` | INTEGER | → receipts.id |
| `replaced_by` | INTEGER | → receipts.id |
| `uuid` | TEXT |  |
| `changed_at` | TEXT |  |
| `changed_by` | TEXT |  |

Indexes: `receipts_match`, `uuid_receipts`

### `purchases`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `receipt_id` | INTEGER | → receipts.id; required |
| `product_id` | INTEGER | → products.id; required |
| `raw_name` | TEXT |  |
| `category` | TEXT | required |
| `quantity` | REAL | required; default 1 |
| `unit` | TEXT |  |
| `price_cents` | INTEGER | required |
| `produced_on` | TEXT |  |
| `expires_on` | TEXT |  |
| `note` | TEXT |  |
| `brand` | TEXT |  |
| `barcode` | TEXT |  |
| `pack_amount` | REAL |  |
| `pack_unit` | TEXT |  |
| `price_terms` | TEXT | required; default 'normal'; only normal, member, coupon, discount |
| `discount_cents` | INTEGER | required; default 0 |

Indexes: `purchases_product`, `purchases_receipt`

### `additions`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `product_id` | INTEGER | → products.id; required |
| `barcode` | TEXT |  |
| `brand` | TEXT |  |
| `category` | TEXT | required |
| `quantity` | REAL | required |
| `unit` | TEXT |  |
| `pack_amount` | REAL |  |
| `pack_unit` | TEXT |  |
| `price_cents` | INTEGER |  |
| `estimated_cents` | INTEGER |  |
| `estimate_basis` | TEXT |  |
| `produced_on` | TEXT |  |
| `expires_on` | TEXT |  |
| `note` | TEXT |  |
| `person_id` | INTEGER | → people.id |
| `at` | TEXT | required |

Indexes: `additions_product`

### `additions_voided`

| Column | Type | |
|---|---|---|
| `addition_id` | INTEGER | primary key; → additions.id |
| `replaced_by` | INTEGER | → additions.id |
| `reason` | TEXT | required; only corrected, deleted |
| `person_id` | INTEGER | → people.id |
| `at` | TEXT | required |

### `products`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `name` | TEXT | required |
| `category` | TEXT | required; default 'other' |
| `unit` | TEXT |  |
| `note` | TEXT |  |
| `created_at` | TEXT | required |
| `brand` | TEXT |  |
| `barcode` | TEXT |  |
| `buying` | TEXT | only regular, one_off |
| `reorder_at` | REAL | required; default 1 |
| `pack_amount` | REAL |  |
| `pack_unit` | TEXT | only g, kg, ml, cl, l, piece |
| `market` | TEXT |  |
| `uuid` | TEXT |  |
| `changed_at` | TEXT |  |
| `changed_by` | TEXT |  |

Indexes: `products_barcode`, `uuid_products`

### `categories`

| Column | Type | |
|---|---|---|
| `name` | TEXT | primary key |
| `created_at` | TEXT | required |
| `en` | TEXT |  |
| `de` | TEXT |  |
| `source` | TEXT | only model, person |
| `model` | TEXT |  |
| `updated_at` | TEXT |  |

### `names`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `en` | TEXT | required |
| `de` | TEXT | required |
| `source` | TEXT | required; only model, person |
| `model` | TEXT |  |
| `updated_at` | TEXT | required |

Indexes: `names_de`, `names_en`

### `text_fixes`

| Column | Type | |
|---|---|---|
| `raw_name` | TEXT | primary key |
| `fixed` | TEXT | required |
| `product_id` | INTEGER | → products.id; required |
| `fixed_at` | TEXT | required |

### `stock_events`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `product_id` | INTEGER | → products.id; required |
| `purchase_id` | INTEGER | → purchases.id |
| `change` | REAL | required |
| `reason` | TEXT | required; only bought, used, thrown, corrected |
| `person_id` | INTEGER | → people.id |
| `at` | TEXT | required |
| `addition_id` | INTEGER | → additions.id |
| `uuid` | TEXT |  |
| `changed_at` | TEXT |  |
| `changed_by` | TEXT |  |

Indexes: `events_product`, `uuid_stock_events`

### `lot_dates`

| Column | Type | |
|---|---|---|
| `event_id` | INTEGER | primary key; → stock_events.id |
| `expires_on` | TEXT |  |
| `person_id` | INTEGER | → people.id |
| `at` | TEXT | required |

### `shopping_items`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `product_id` | INTEGER | → products.id |
| `name` | TEXT | required |
| `quantity` | REAL | required; default 1 |
| `unit` | TEXT |  |
| `note` | TEXT |  |
| `source` | TEXT | required; default 'manual'; only manual, suggested |
| `reason` | TEXT |  |
| `runs_out` | TEXT |  |
| `status` | TEXT | required; default 'open'; only open, ticked, bought, removed |
| `receipt_id` | INTEGER | → receipts.id |
| `added_by` | INTEGER | → people.id |
| `added_at` | TEXT | required |
| `closed_at` | TEXT |  |
| `pace_per_week` | REAL |  |
| `market` | TEXT |  |
| `uuid` | TEXT |  |
| `changed_at` | TEXT |  |
| `changed_by` | TEXT |  |

Indexes: `shopping_status`, `uuid_shopping_items`

### `extractions`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `draft_id` | INTEGER |  |
| `receipt_id` | INTEGER | → receipts.id |
| `status` | TEXT | required; default 'waiting'; only waiting, confirmed, discarded |
| `model` | TEXT | required |
| `prompt_version` | INTEGER | required |
| `seconds` | REAL | required |
| `photo_sha256` | TEXT | required |
| `raw` | TEXT | required |
| `lines_found` | INTEGER | required |
| `adds_up` | INTEGER | required |
| `lines_unchanged` | INTEGER |  |
| `lines_edited` | INTEGER |  |
| `lines_added` | INTEGER |  |
| `lines_removed` | INTEGER |  |
| `header_edited` | INTEGER |  |
| `created_at` | TEXT | required |
| `finished_at` | TEXT |  |
| `ai_host` | TEXT |  |

Indexes: `extractions_photo`

### `drafts`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `person_id` | INTEGER | → people.id |
| `data` | TEXT | required |
| `created_at` | TEXT | required |

### `done_ops`

| Column | Type | |
|---|---|---|
| `op` | TEXT | primary key |
| `at` | TEXT | required |

### `model_tests`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `model` | TEXT | required |
| `place` | TEXT | required |
| `version` | INTEGER | required |
| `receipts` | INTEGER | required |
| `lines` | INTEGER | required |
| `lines_right` | INTEGER | required |
| `totals_right` | INTEGER |  |
| `seconds` | REAL |  |
| `ok` | INTEGER | required |
| `error` | TEXT |  |
| `at` | TEXT | required |

Indexes: `model_tests_place`

## Calendar, tasks and routines

```mermaid
erDiagram
  tasks {
    INTEGER id PK
    TEXT title
    INTEGER person_id FK
    TEXT due_on
    TEXT note
    TEXT repeat
    TEXT status
    INTEGER created_by FK
    TEXT created_at
    TEXT closed_at
    TEXT priority
    TEXT for_ids
    TEXT alert
    TEXT start_time
    TEXT uuid
    TEXT changed_at
    TEXT changed_by
  }
  task_completions {
    INTEGER id PK
    INTEGER task_id FK
    TEXT due_on
    INTEGER person_id FK
    TEXT at
    TEXT uuid
    TEXT changed_at
    TEXT changed_by
  }
  task_undos {
    INTEGER completion_id PK
    INTEGER person_id FK
    TEXT at
  }
  events {
    INTEGER id PK
    TEXT uid
    TEXT title
    TEXT starts_on
    TEXT start_time
    TEXT end_time
    INTEGER person_id FK
    TEXT location
    TEXT note
    TEXT repeat
    TEXT until
    INTEGER task_id
    INTEGER created_by FK
    TEXT created_at
    TEXT removed_at
    TEXT priority
    TEXT for_ids
    TEXT alert
    TEXT uuid
    TEXT changed_at
    TEXT changed_by
  }
  calendar_feeds {
    INTEGER id PK
    INTEGER person_id FK
    TEXT token_hash
    INTEGER bins
    INTEGER plans
    INTEGER alerts
    INTEGER created_by FK
    TEXT created_at
    TEXT last_used_at
    TEXT revoked_at
  }
  reminder_actions {
    INTEGER id PK
    INTEGER product_id FK
    TEXT expires_on
    TEXT action
    TEXT until
    INTEGER person_id FK
    TEXT at
  }
  routines {
    INTEGER id PK
    TEXT name
    INTEGER person_id FK
    TEXT days
    TEXT weeks
    TEXT start_time
    INTEGER duration_minutes
    TEXT starts_on
    TEXT ends_on
    TEXT note
    INTEGER created_by FK
    TEXT created_at
    TEXT removed_at
    TEXT slots
    TEXT for_ids
    INTEGER stars
    INTEGER position
    INTEGER family_routine_id FK
    TEXT uuid
    TEXT changed_at
    TEXT changed_by
  }
  routine_ticks {
    INTEGER routine_id PK
    TEXT on_date PK
    TEXT slot PK
    INTEGER done
    INTEGER person_id FK
    TEXT at
    INTEGER earned_person_id FK
    INTEGER earned_stars
    TEXT earned_name
    TEXT uuid
    TEXT changed_at
    TEXT changed_by
  }
  routine_custom_icons {
    INTEGER routine_id PK
    BLOB image
    TEXT created_at
  }
  family_routines {
    INTEGER id PK
    TEXT name
    INTEGER stars
    BLOB image
    INTEGER created_by FK
    TEXT created_at
    TEXT removed_at
  }
  rewards {
    INTEGER id PK
    INTEGER person_id FK
    TEXT name
    INTEGER stars
    INTEGER created_by FK
    TEXT created_at
    TEXT removed_at
    TEXT effect
    TEXT uuid
    TEXT changed_at
    TEXT changed_by
  }
  reward_redemptions {
    INTEGER id PK
    INTEGER reward_id FK
    INTEGER person_id FK
    INTEGER stars
    INTEGER by_person FK
    TEXT at
    TEXT name
    TEXT uuid
    TEXT changed_at
    TEXT changed_by
  }
  rewards ||--o{ reward_redemptions : "reward_id"
  routines ||--o{ routine_custom_icons : "routine_id"
  routines ||--o{ routine_ticks : "routine_id"
  family_routines ||--o{ routines : "family_routine_id"
  tasks ||--o{ task_completions : "task_id"
  task_completions ||--o{ task_undos : "completion_id"
```

### `tasks`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `title` | TEXT | required |
| `person_id` | INTEGER | → people.id |
| `due_on` | TEXT |  |
| `note` | TEXT |  |
| `repeat` | TEXT | required; default 'none'; only none, daily, weekly, monthly, yearly |
| `status` | TEXT | required; default 'open'; only open, done, removed |
| `created_by` | INTEGER | → people.id |
| `created_at` | TEXT | required |
| `closed_at` | TEXT |  |
| `priority` | TEXT | required; default 'normal'; only high, normal, low |
| `for_ids` | TEXT |  |
| `alert` | TEXT |  |
| `start_time` | TEXT |  |
| `uuid` | TEXT |  |
| `changed_at` | TEXT |  |
| `changed_by` | TEXT |  |

Indexes: `tasks_due`, `uuid_tasks`

### `task_completions`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `task_id` | INTEGER | → tasks.id; required |
| `due_on` | TEXT |  |
| `person_id` | INTEGER | → people.id |
| `at` | TEXT | required |
| `uuid` | TEXT |  |
| `changed_at` | TEXT |  |
| `changed_by` | TEXT |  |

Indexes: `uuid_task_completions`

### `task_undos`

| Column | Type | |
|---|---|---|
| `completion_id` | INTEGER | primary key; → task_completions.id |
| `person_id` | INTEGER | → people.id |
| `at` | TEXT | required |

### `events`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `uid` | TEXT | required |
| `title` | TEXT | required |
| `starts_on` | TEXT | required |
| `start_time` | TEXT |  |
| `end_time` | TEXT |  |
| `person_id` | INTEGER | → people.id |
| `location` | TEXT |  |
| `note` | TEXT |  |
| `repeat` | TEXT | required; default 'none'; only none, daily, weekly, monthly, yearly |
| `until` | TEXT |  |
| `task_id` | INTEGER |  |
| `created_by` | INTEGER | → people.id |
| `created_at` | TEXT | required |
| `removed_at` | TEXT |  |
| `priority` | TEXT | required; default 'normal'; only high, normal, low |
| `for_ids` | TEXT |  |
| `alert` | TEXT |  |
| `uuid` | TEXT |  |
| `changed_at` | TEXT |  |
| `changed_by` | TEXT |  |

Indexes: `events_day`, `uuid_events`

### `calendar_feeds`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `person_id` | INTEGER | → people.id; required |
| `token_hash` | TEXT | required |
| `bins` | INTEGER | required; default 1 |
| `plans` | INTEGER | required; default 1 |
| `alerts` | INTEGER | required; default 1 |
| `created_by` | INTEGER | → people.id |
| `created_at` | TEXT | required |
| `last_used_at` | TEXT |  |
| `revoked_at` | TEXT |  |

### `reminder_actions`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `product_id` | INTEGER | → products.id; required |
| `expires_on` | TEXT | required |
| `action` | TEXT | required; only snoozed, dismissed |
| `until` | TEXT |  |
| `person_id` | INTEGER | → people.id |
| `at` | TEXT | required |

Indexes: `reminder_lookup`

### `routines`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `name` | TEXT | required |
| `person_id` | INTEGER | → people.id |
| `days` | TEXT | required |
| `weeks` | TEXT | required; default 'all' |
| `start_time` | TEXT |  |
| `duration_minutes` | INTEGER |  |
| `starts_on` | TEXT | required |
| `ends_on` | TEXT |  |
| `note` | TEXT |  |
| `created_by` | INTEGER | → people.id |
| `created_at` | TEXT | required |
| `removed_at` | TEXT |  |
| `slots` | TEXT |  |
| `for_ids` | TEXT |  |
| `stars` | INTEGER | required; default 1 |
| `position` | INTEGER |  |
| `family_routine_id` | INTEGER | → family_routines.id |
| `uuid` | TEXT |  |
| `changed_at` | TEXT |  |
| `changed_by` | TEXT |  |

Indexes: `uuid_routines`

### `routine_ticks`

| Column | Type | |
|---|---|---|
| `routine_id` | INTEGER | primary key; → routines.id |
| `on_date` | TEXT | primary key |
| `slot` | TEXT | primary key; default '' |
| `done` | INTEGER | required; only 0, 1 |
| `person_id` | INTEGER | → people.id |
| `at` | TEXT | required |
| `earned_person_id` | INTEGER | → people.id |
| `earned_stars` | INTEGER |  |
| `earned_name` | TEXT |  |
| `uuid` | TEXT |  |
| `changed_at` | TEXT |  |
| `changed_by` | TEXT |  |

Indexes: `routine_awards_person`, `uuid_routine_ticks`

### `routine_custom_icons`

| Column | Type | |
|---|---|---|
| `routine_id` | INTEGER | primary key; → routines.id |
| `image` | BLOB | required |
| `created_at` | TEXT | required |

### `family_routines`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `name` | TEXT | required |
| `stars` | INTEGER | required; default 0 |
| `image` | BLOB |  |
| `created_by` | INTEGER | → people.id |
| `created_at` | TEXT | required |
| `removed_at` | TEXT |  |

### `rewards`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `person_id` | INTEGER | → people.id; required |
| `name` | TEXT | required |
| `stars` | INTEGER | required |
| `created_by` | INTEGER | → people.id |
| `created_at` | TEXT | required |
| `removed_at` | TEXT |  |
| `effect` | TEXT | required; default 'stars'; only stars, fireworks, balloons, confetti, hearts, snow, bubbles, petals, sparkles |
| `uuid` | TEXT |  |
| `changed_at` | TEXT |  |
| `changed_by` | TEXT |  |

Indexes: `uuid_rewards`

### `reward_redemptions`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `reward_id` | INTEGER | → rewards.id; required |
| `person_id` | INTEGER | → people.id; required |
| `stars` | INTEGER | required |
| `by_person` | INTEGER | → people.id |
| `at` | TEXT | required |
| `name` | TEXT |  |
| `uuid` | TEXT |  |
| `changed_at` | TEXT |  |
| `changed_by` | TEXT |  |

Indexes: `uuid_reward_redemptions`

## Children, bins and papers

```mermaid
erDiagram
  child_checks {
    INTEGER id PK
    INTEGER person_id FK
    TEXT kind
    TEXT code
    TEXT name_en
    TEXT name_de
    TEXT from_age
    TEXT until_age
    TEXT from_on
    TEXT until_on
    INTEGER every_months
    TEXT done_on
    TEXT last_done_on
    INTEGER remind_days
    TEXT note
    INTEGER task_id FK
    TEXT created_at
    TEXT removed_at
    TEXT skipped_at
    TEXT skip_note
    TEXT uuid
    TEXT changed_at
    TEXT changed_by
  }
  child_check_log {
    INTEGER id PK
    INTEGER check_id FK
    TEXT done_on
    INTEGER person_id FK
    TEXT at
  }
  waste_pickups {
    INTEGER id PK
    TEXT day
    TEXT bin
    TEXT source
    INTEGER task_id FK
    TEXT created_at
    TEXT removed_at
  }
  waste_icon_occurrences {
    TEXT source_fingerprint PK
    TEXT icon_id PK
    TEXT day
    TEXT observed_color
    TEXT created_at
  }
  contracts {
    INTEGER id PK
    TEXT kind
    TEXT category
    TEXT name
    TEXT provider
    INTEGER person_id FK
    INTEGER every_months
    TEXT starts_on
    TEXT term_ends_on
    INTEGER renews_months
    INTEGER notice_count
    TEXT notice_unit
    TEXT cancel_by
    TEXT number
    TEXT note
    TEXT status
    TEXT cancelled_on
    TEXT cancelled_how
    INTEGER confirmed
    TEXT ends_on
    TEXT expires_on
    INTEGER remind_months
    INTEGER purchase_id FK
    INTEGER created_by FK
    TEXT created_at
    TEXT removed_at
  }
  contract_prices {
    INTEGER id PK
    INTEGER contract_id FK
    INTEGER price_cents
    TEXT from_on
    TEXT created_at
  }
  child_checks ||--o{ child_check_log : "check_id"
  contracts ||--o{ contract_prices : "contract_id"
```

### `child_checks`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `person_id` | INTEGER | → people.id; required |
| `kind` | TEXT | required; only u, dental, vaccine, own |
| `code` | TEXT |  |
| `name_en` | TEXT | required |
| `name_de` | TEXT | required |
| `from_age` | TEXT |  |
| `until_age` | TEXT |  |
| `from_on` | TEXT |  |
| `until_on` | TEXT |  |
| `every_months` | INTEGER |  |
| `done_on` | TEXT |  |
| `last_done_on` | TEXT |  |
| `remind_days` | INTEGER |  |
| `note` | TEXT |  |
| `task_id` | INTEGER | → tasks.id |
| `created_at` | TEXT | required |
| `removed_at` | TEXT |  |
| `skipped_at` | TEXT |  |
| `skip_note` | TEXT |  |
| `uuid` | TEXT |  |
| `changed_at` | TEXT |  |
| `changed_by` | TEXT |  |

Indexes: `uuid_child_checks`

### `child_check_log`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `check_id` | INTEGER | → child_checks.id; required |
| `done_on` | TEXT | required |
| `person_id` | INTEGER | → people.id |
| `at` | TEXT | required |

### `waste_pickups`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `day` | TEXT | required |
| `bin` | TEXT | required |
| `source` | TEXT | required; default 'hand'; only pdf, photo, hand |
| `task_id` | INTEGER | → tasks.id |
| `created_at` | TEXT | required |
| `removed_at` | TEXT |  |

Indexes: `waste_day`

### `waste_icon_occurrences`

| Column | Type | |
|---|---|---|
| `source_fingerprint` | TEXT | primary key |
| `icon_id` | TEXT | primary key |
| `day` | TEXT | required |
| `observed_color` | TEXT | required |
| `created_at` | TEXT | required |

Indexes: `waste_icon_day`

### `contracts`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `kind` | TEXT | required; default 'contract'; only contract, paper, warranty |
| `category` | TEXT | required; default 'other' |
| `name` | TEXT | required |
| `provider` | TEXT |  |
| `person_id` | INTEGER | → people.id |
| `every_months` | INTEGER | required; default 1; only 1, 3, 6, 12 |
| `starts_on` | TEXT |  |
| `term_ends_on` | TEXT |  |
| `renews_months` | INTEGER | required; default 0 |
| `notice_count` | INTEGER |  |
| `notice_unit` | TEXT | only days, weeks, months |
| `cancel_by` | TEXT |  |
| `number` | TEXT |  |
| `note` | TEXT |  |
| `status` | TEXT | required; default 'running'; only running, cancelled, ended |
| `cancelled_on` | TEXT |  |
| `cancelled_how` | TEXT |  |
| `confirmed` | INTEGER | required; default 0 |
| `ends_on` | TEXT |  |
| `expires_on` | TEXT |  |
| `remind_months` | INTEGER |  |
| `purchase_id` | INTEGER | → purchases.id |
| `created_by` | INTEGER | → people.id |
| `created_at` | TEXT | required |
| `removed_at` | TEXT |  |

### `contract_prices`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `contract_id` | INTEGER | → contracts.id; required |
| `price_cents` | INTEGER | required |
| `from_on` | TEXT | required |
| `created_at` | TEXT | required |

Indexes: `contract_prices_contract`

## Market data and imports

```mermaid
erDiagram
  market_products {
    TEXT key PK
    TEXT barcode
    TEXT name
    TEXT plain
    TEXT brand
    REAL pack_amount
    TEXT pack_unit
    TEXT pack_text
    TEXT category
    TEXT data_date
    INTEGER import_id FK
    INTEGER first_import_id FK
    TEXT fixed
    INTEGER fixed_by FK
    TEXT fixed_at
    INTEGER name_import_id FK
  }
  market_prices {
    TEXT key PK
    TEXT market PK
    TEXT kind PK
    INTEGER price_cents
    TEXT valid_from
    TEXT valid_to
    TEXT data_date
    INTEGER import_id FK
    INTEGER first_import_id FK
  }
  market_imports {
    INTEGER id PK
    TEXT filename
    TEXT sha256
    TEXT kind
    TEXT data_date
    INTEGER rows_total
    INTEGER rows_new
    INTEGER rows_updated
    INTEGER rows_unchanged
    INTEGER rows_skipped
    TEXT details
    INTEGER person_id FK
    TEXT created_at
    TEXT undone_at
    TEXT name_language
  }
  market_matches {
    INTEGER product_id PK
    TEXT key PK
    INTEGER same
    INTEGER person_id FK
    TEXT at
  }
  market_undo {
    INTEGER import_id FK
    TEXT tbl
    TEXT old
  }
  import_sources {
    INTEGER id PK
    TEXT name
    INTEGER person_id FK
    TEXT presets
    TEXT created_at
    TEXT updated_at
    TEXT for_ids
  }
  imported_rows {
    INTEGER id PK
    INTEGER source_id FK
    TEXT row_hash
    TEXT uid
    TEXT title
    TEXT starts_on
    TEXT kind
    TEXT choice
    INTEGER event_id FK
    INTEGER task_id FK
    INTEGER routine_id FK
    TEXT created_at
    TEXT removed_at
  }
  import_sources ||--o{ imported_rows : "source_id"
  market_imports ||--o{ market_prices : "first_import_id"
  market_imports ||--o{ market_prices : "import_id"
  market_imports ||--o{ market_products : "first_import_id"
  market_imports ||--o{ market_products : "import_id"
  market_imports ||--o{ market_products : "name_import_id"
  market_imports ||--o{ market_undo : "import_id"
```

### `market_products`

| Column | Type | |
|---|---|---|
| `key` | TEXT | primary key |
| `barcode` | TEXT |  |
| `name` | TEXT |  |
| `plain` | TEXT |  |
| `brand` | TEXT |  |
| `pack_amount` | REAL |  |
| `pack_unit` | TEXT |  |
| `pack_text` | TEXT |  |
| `category` | TEXT |  |
| `data_date` | TEXT | required |
| `import_id` | INTEGER | → market_imports.id; required |
| `first_import_id` | INTEGER | → market_imports.id; required |
| `fixed` | TEXT |  |
| `fixed_by` | INTEGER | → people.id |
| `fixed_at` | TEXT |  |
| `name_import_id` | INTEGER | → market_imports.id |

Indexes: `market_products_plain`

### `market_prices`

| Column | Type | |
|---|---|---|
| `key` | TEXT | primary key |
| `market` | TEXT | primary key |
| `kind` | TEXT | primary key; only normal, offer |
| `price_cents` | INTEGER | required |
| `valid_from` | TEXT |  |
| `valid_to` | TEXT |  |
| `data_date` | TEXT | required |
| `import_id` | INTEGER | → market_imports.id; required |
| `first_import_id` | INTEGER | → market_imports.id; required |

### `market_imports`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `filename` | TEXT | required |
| `sha256` | TEXT | required |
| `kind` | TEXT | required; only products, prices |
| `data_date` | TEXT | required |
| `rows_total` | INTEGER | required |
| `rows_new` | INTEGER | required |
| `rows_updated` | INTEGER | required |
| `rows_unchanged` | INTEGER | required |
| `rows_skipped` | INTEGER | required |
| `details` | TEXT | required |
| `person_id` | INTEGER | → people.id |
| `created_at` | TEXT | required |
| `undone_at` | TEXT |  |
| `name_language` | TEXT | only de, en |

### `market_matches`

| Column | Type | |
|---|---|---|
| `product_id` | INTEGER | primary key; → products.id |
| `key` | TEXT | primary key |
| `same` | INTEGER | required; only 0, 1 |
| `person_id` | INTEGER | → people.id |
| `at` | TEXT | required |

### `market_undo`

| Column | Type | |
|---|---|---|
| `import_id` | INTEGER | → market_imports.id; required |
| `tbl` | TEXT | required; only products, prices |
| `old` | TEXT | required |

### `import_sources`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `name` | TEXT | required |
| `person_id` | INTEGER | → people.id |
| `presets` | TEXT | required; default '{}' |
| `created_at` | TEXT | required |
| `updated_at` | TEXT | required |
| `for_ids` | TEXT |  |

### `imported_rows`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `source_id` | INTEGER | → import_sources.id; required |
| `row_hash` | TEXT | required |
| `uid` | TEXT |  |
| `title` | TEXT | required |
| `starts_on` | TEXT |  |
| `kind` | TEXT | required |
| `choice` | TEXT | required |
| `event_id` | INTEGER | → events.id |
| `task_id` | INTEGER | → tasks.id |
| `routine_id` | INTEGER | → routines.id |
| `created_at` | TEXT | required |
| `removed_at` | TEXT |  |

Indexes: `imported_rows_source`

## Photos

```mermaid
erDiagram
  photos {
    INTEGER id PK
    TEXT name
    TEXT digest
    BLOB image
    BLOB thumbnail
    INTEGER width
    INTEGER height
    INTEGER featured
    INTEGER position
    TEXT created_at
  }
  photo_albums {
    INTEGER id PK
    TEXT name
  }
  photo_album_items {
    INTEGER photo_id PK
    INTEGER album_id PK
  }
  photo_albums ||--o{ photo_album_items : "album_id"
  photos ||--o{ photo_album_items : "photo_id"
```

### `photos`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `name` | TEXT | required |
| `digest` | TEXT | required |
| `image` | BLOB | required |
| `thumbnail` | BLOB | required |
| `width` | INTEGER | required |
| `height` | INTEGER | required |
| `featured` | INTEGER | required; default 1; only 0, 1 |
| `position` | INTEGER | required |
| `created_at` | TEXT | required |

### `photo_albums`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `name` | TEXT | required |

### `photo_album_items`

| Column | Type | |
|---|---|---|
| `photo_id` | INTEGER | primary key; → photos.id |
| `album_id` | INTEGER | primary key; → photo_albums.id |

## Settings, insights and Ask

```mermaid
erDiagram
  settings {
    TEXT key PK
    TEXT value
    TEXT updated_at
  }
  insights_dismissed {
    TEXT key PK
    INTEGER person_id FK
    TEXT at
  }
  requests {
    INTEGER id PK
    TEXT at
    INTEGER person_id FK
    TEXT text
    TEXT model
    INTEGER prompt_version
    TEXT action
    TEXT form
    TEXT proposed
    REAL seconds
    TEXT outcome
    TEXT ai_host
    TEXT checked
    TEXT meant
    TEXT checked_at
  }
```

### `settings`

| Column | Type | |
|---|---|---|
| `key` | TEXT | primary key |
| `value` | TEXT | required |
| `updated_at` | TEXT | required |

### `insights_dismissed`

| Column | Type | |
|---|---|---|
| `key` | TEXT | primary key |
| `person_id` | INTEGER | → people.id |
| `at` | TEXT | required |

### `requests`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `at` | TEXT | required |
| `person_id` | INTEGER | → people.id |
| `text` | TEXT | required |
| `model` | TEXT |  |
| `prompt_version` | INTEGER | required |
| `action` | TEXT |  |
| `form` | TEXT |  |
| `proposed` | TEXT |  |
| `seconds` | REAL |  |
| `outcome` | TEXT | required; only answered, proposed, confirmed, changed, refused, failed |
| `ai_host` | TEXT |  |
| `checked` | TEXT | only right, wrong |
| `meant` | TEXT |  |
| `checked_at` | TEXT |  |

## Sync with the phones

```mermaid
erDiagram
  sync_ops {
    INTEGER id PK
    TEXT table_name
    TEXT row_uuid
    TEXT kind
    TEXT changed_at
    TEXT changed_by
    TEXT at
  }
  sync_devices {
    TEXT device PK
    INTEGER person_id FK
    INTEGER seen_op
    TEXT last_sync
  }
```

### `sync_ops`

| Column | Type | |
|---|---|---|
| `id` | INTEGER | primary key |
| `table_name` | TEXT | required |
| `row_uuid` | TEXT | required |
| `kind` | TEXT | required; only insert, update, delete |
| `changed_at` | TEXT |  |
| `changed_by` | TEXT |  |
| `at` | TEXT | required |

Indexes: `sync_ops_row`, `sync_ops_table`

### `sync_devices`

| Column | Type | |
|---|---|---|
| `device` | TEXT | primary key |
| `person_id` | INTEGER | → people.id |
| `seen_op` | INTEGER | required; default 0 |
| `last_sync` | TEXT | required |

## Views

- `v_additions`
- `v_monthly_consumption`
- `v_monthly_spending`
- `v_monthly_spending_with_estimates`
- `v_price_history`
- `v_purchases`
- `v_spending`
- `v_stock_events`
- `v_task_completions`

## Triggers

A trigger is the database refusing something, whatever code asks. These are what keeps the family's records honest.

| Trigger | On | What it does |
|---|---|---|
| `additions_keep_d` | `additions` | aborts the change (`append_only`) |
| `additions_keep_u` | `additions` | aborts the change (`append_only`) |
| `child_log_keep_d` | `child_check_log` | aborts the change (`append_only`) |
| `child_log_keep_u` | `child_check_log` | aborts the change (`append_only`) |
| `completions_keep_d` | `task_completions` | aborts the change (`append_only`) |
| `completions_keep_u` | `task_completions` | aborts the change (`append_only`) |
| `events_keep_d` | `stock_events` | aborts the change (`append_only`) |
| `events_keep_u` | `stock_events` | aborts the change (`append_only`) |
| `ops_child_checks_d` | `child_checks` | keeps another table in step |
| `ops_child_checks_i` | `child_checks` | keeps another table in step |
| `ops_child_checks_u` | `child_checks` | keeps another table in step |
| `ops_events_d` | `events` | keeps another table in step |
| `ops_events_i` | `events` | keeps another table in step |
| `ops_events_u` | `events` | keeps another table in step |
| `ops_products_d` | `products` | keeps another table in step |
| `ops_products_i` | `products` | keeps another table in step |
| `ops_products_u` | `products` | keeps another table in step |
| `ops_receipts_d` | `receipts` | keeps another table in step |
| `ops_receipts_i` | `receipts` | keeps another table in step |
| `ops_receipts_u` | `receipts` | keeps another table in step |
| `ops_reward_redemptions_d` | `reward_redemptions` | keeps another table in step |
| `ops_reward_redemptions_i` | `reward_redemptions` | keeps another table in step |
| `ops_reward_redemptions_u` | `reward_redemptions` | keeps another table in step |
| `ops_rewards_d` | `rewards` | keeps another table in step |
| `ops_rewards_i` | `rewards` | keeps another table in step |
| `ops_rewards_u` | `rewards` | keeps another table in step |
| `ops_routine_ticks_d` | `routine_ticks` | keeps another table in step |
| `ops_routine_ticks_i` | `routine_ticks` | keeps another table in step |
| `ops_routine_ticks_u` | `routine_ticks` | keeps another table in step |
| `ops_routines_d` | `routines` | keeps another table in step |
| `ops_routines_i` | `routines` | keeps another table in step |
| `ops_routines_u` | `routines` | keeps another table in step |
| `ops_shopping_items_d` | `shopping_items` | keeps another table in step |
| `ops_shopping_items_i` | `shopping_items` | keeps another table in step |
| `ops_shopping_items_u` | `shopping_items` | keeps another table in step |
| `ops_stock_events_d` | `stock_events` | keeps another table in step |
| `ops_stock_events_i` | `stock_events` | keeps another table in step |
| `ops_stock_events_u` | `stock_events` | keeps another table in step |
| `ops_task_completions_d` | `task_completions` | keeps another table in step |
| `ops_task_completions_i` | `task_completions` | keeps another table in step |
| `ops_task_completions_u` | `task_completions` | keeps another table in step |
| `ops_tasks_d` | `tasks` | keeps another table in step |
| `ops_tasks_i` | `tasks` | keeps another table in step |
| `ops_tasks_u` | `tasks` | keeps another table in step |
| `people_nickname_default` | `people` | keeps another table in step |
| `purchases_keep_d` | `purchases` | aborts the change (`append_only`) |
| `purchases_keep_u` | `purchases` | aborts the change (`append_only`) |
| `routine_award_insert` | `routine_ticks` | keeps another table in step |
| `routine_award_tick` | `routine_ticks` | keeps another table in step |
| `sync_ops_keep_d` | `sync_ops` | aborts the change (`append_only`) |
| `sync_ops_keep_u` | `sync_ops` | aborts the change (`append_only`) |
