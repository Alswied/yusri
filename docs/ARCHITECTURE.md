# Architecture

> For developers. How Yusri is built: where it runs, its parts, how a receipt, an import and a typed request flow
> through it, where the trust boundaries are, and the ways to install it. [Back to the README](../README.md) ·
> [Data pipeline](DATA_PIPELINE.md) · [How Yusri learns](LEARNING.md) · [Developer guide](dev/README.md)

## Contents

- [1. System context](#1-system-context)
- [2. Components](#2-components)
- [3. Data flows](#3-data-flows)
  - [A receipt](#a-receipt)
  - [An import](#an-import)
  - [A typed request](#a-typed-request)
  - [A phone syncing](#a-phone-syncing)
- [4. Where the data is kept](#4-where-the-data-is-kept)
- [5. Trust boundaries](#5-trust-boundaries)
- [6. Install choices](#6-install-choices)
- [Keeping this page true](#keeping-this-page-true)

## 1. System context

One computer at home runs everything. Phones and tablets open it in the browser on the home Wi-Fi and install nothing.
The AI runs in Ollama on the same computer, or on an optional AI server in the home. Nothing goes to the internet: the
app fetches nothing, and market data comes only from files the family brings.

```mermaid
flowchart LR
  subgraph home["The home network"]
    phones["Phones and tablets<br/>browser only"]
    subgraph computer["Yusri's computer"]
      app["Yusri app<br/>FastAPI, port 8080"]
      db[("SQLite<br/>data/household.db")]
      ollama["Ollama<br/>local AI model"]
      backups[("Backups<br/>data/backups")]
    end
    aiserver["AI server, optional<br/>Ollama on another computer"]
    phonecal["Phone calendar apps<br/>read the feed"]
    ha["Home Assistant, optional<br/>reads a summary"]
    copyfolder[("Second backup folder, optional<br/>USB disk or NAS")]
  end
  internet["The internet"]
  phones -- "pages and API over HTTP" --> app
  phonecal -- "/cal/token.ics" --> app
  ha -. "/api/ha/summary with a token" .-> app
  app --> db
  app --> backups
  app -.-> copyfolder
  app -- "one picture or page and a prompt" --> ollama
  app -. "the same, when chosen" .-> aiserver
  internet -. "only to install Yusri and download models" .-> computer
```

What never leaves the home: photos (read in memory and never stored, unless an admin keeps confirmed receipts' photos for training: then on this computer only), the database, backups, typed requests and the
AI's answers. Home Assistant, when a family links it (H1, More → Settings → Home extras), sits inside the home network too: it reads
`/api/ha/summary` with a token, and Yusri never calls it.

## 2. Components

`create_app` in `household/server.py` builds the shared core and hands it to one router per feature
(`household/routes/__init__.py`, `ROUTERS`). Routers call feature modules; only the reader talks to the AI. `routes/home.py` is the one exception: it is
registered last and asks the other routers' own GET routes inside the server, each still behind its own permission,
so Home arrives in one request instead of fourteen.

```mermaid
flowchart TB
  page["household/web<br/>index.html, core.js, chrome.js, pages, i18n"]
  subgraph core["household/server.py: create_app"]
    mw["Middleware<br/>home_host, who_guard, moved_away, job_header, body_size, same_origin, daily"]
    ctx["Shared core ctx<br/>settings, Db, reader, AI place, with_ai line"]
  end
  subgraph routers["household/routes: one APIRouter per feature"]
    r1["receipts, stock, shopping, analytics"]
    r2["calendar, imports, feeds, routines, kids, waste"]
    r3["ask, names, people, settings, pin"]
    r4["models, backup, market, about"]
    r5["contracts, photos, training, extras"]
    r6["sync"]
    r7["home"]
  end
  subgraph modules["Feature modules"]
    m1["receipts.py Reader<br/>prep.py, details.py, deposit.py"]
    m2["imports.py, plans.py, calendar.py, feeds.py"]
    m3["ask.py, emergency.py, yusri_questions.py<br/>help.py, app_guide.py, names.py, similar.py"]
    m4["shopping.py, analytics.py, insights.py"]
    m5["models.py, catalog.json, selftest.py, synth.py, place.py"]
    m6["backups.py, backup_box.py, moving.py, hosts.py, pin.py"]
    m7["sync.py: the server decides<br/>kids.py with household/checkups"]
    m8["pricecheck.py, market.py: the price check"]
  end
  subgraph learn["household/learn: plain Python, off until they win"]
    l1["matcher.py: products and categories"]
    l2["forecast.py, backtest.py: how sure stock lasts"]
  end
  db[("household/db.py<br/>SQLite, MIGRATIONS")]
  ai["Ollama, here or on the AI server"]
  page -- "fetch /api/..." --> mw --> routers
  ctx --> routers
  routers --> modules
  routers --> learn
  modules --> db
  learn --> db
  m1 -- "the only AI calls" --> ai
```

| Part | Where | What it does |
|---|---|---|
| Page | `household/web/` | ES modules: `index.html` loads `main.js`, which brings in every file; each file says what it takes from which other file. No build step. All text in `i18n/en.js` and `de.js` |
| Core | `household/server.py` | Settings, the `Db` dependency, the reader, the AI place, middleware and the one line AI jobs wait in |
| Routers | `household/routes/` | The API, one file per feature, each with `register(app, ctx)`. `tests/routes.snapshot.json` keeps every route |
| Reader | `household/receipts.py` | Every AI call: receipts, booklets, bin calendars, plan pages, typed requests, translations |
| Learned helpers | `household/learn/` | Product matcher, categories and forecasts from the family's own data, no AI |
| Sync | `household/sync.py`, `household/routes/sync.py` | One route, `/api/sync`, for the phone apps: the server decides every clash, and a phone receives only what `db.may_see` allows it |
| Country packs | `household/kids.py`, `household/checkups/` | A child's check-up schedule as data, one JSON file per country. The code asks whether the file exists, never which country |
| Price check | `household/pricecheck.py`, `household/market.py` | Compares what the family paid with the market prices they brought, ranked by what a year could save. Nothing is fetched |
| Storage | `household/db.py` | Migrations, `tx` (all or nothing), `for_person` (who sees what) |

## 3. Data flows

### A receipt

The photo is read in memory and dropped when the answer returns. Code checks every number; nothing is saved until a
person taps Save. Routes: `/api/scan`, `/api/drafts/{did}/confirm`. An iPhone that read the receipt itself sends the
checked receipt in one step to `POST /api/receipts`, with its own id (`uuid`) so that sending it twice saves it once.

```mermaid
sequenceDiagram
  autonumber
  participant P as Phone
  participant R as routes/receipts.py
  participant Q as with_ai line
  participant D as Reader in receipts.py
  participant O as Ollama
  participant L as learn/matcher.py
  participant S as SQLite
  P->>R: POST /api/scan with the photo
  R->>Q: wait for the AI, the page shows waiting or reading
  Q->>D: read
  D->>D: prep.prepare, the steps an admin switched on
  D->>O: the picture and the prompt
  O-->>D: store, date, total, lines as printed
  D->>D: clean prices, sort, savings, a sharper read, read again or cascade if it does not add up
  D->>L: know_category when learned categories are on
  D-->>R: draft
  R->>L: best product for unknown lines when the matcher is on
  R->>S: INSERT drafts and extractions
  R-->>P: draft with checks and suggestions
  P->>R: POST /api/drafts/did/confirm after the person checks it
  R->>S: receipts, purchases, stock events in one transaction
  R-->>P: saved
```

### An import

A table or calendar file is read by code alone. A PDF or photo is read page by page: code finds every date, the AI
writes rows, and code flags any date that isn't in the file. Routes: `/api/imports/read`, `/api/imports/pages`,
`/api/imports/page`, `/api/imports/review`, `/api/imports/save`.

```mermaid
sequenceDiagram
  autonumber
  participant P as Phone
  participant I as routes/imports.py
  participant M as imports.py and calendar.py
  participant N as plans.py
  participant D as Reader
  participant S as SQLite
  alt CSV, TSV or ics
    P->>I: POST /api/imports/read with the files
    I->>M: read_files, a kind per row by words
    M-->>I: rows
    I->>S: the last import from the same source
    I-->>P: rows marked new, changed or same, and what is gone
  else PDF or photo
    P->>I: POST /api/imports/pages
    I->>N: page_texts
    I-->>P: number of pages
    loop each page
      P->>I: POST /api/imports/page
      I->>N: find the dates on the page
      I->>D: read_plan or read_plan_photo
      D-->>I: rows
      I->>N: checked, any date not in the file is flagged
      I-->>P: rows of this page
    end
    P->>I: POST /api/imports/review
    I-->>P: rows marked like a table
  end
  P->>I: POST /api/imports/save with what the person chose
  I->>S: entries, tasks or routines in one transaction
  I-->>P: saved
```

### A typed request

The AI only picks an action and fills a short form; code answers from the database and proposes changes. Routes:
`/api/ask`, `/api/ask/confirm`.

```mermaid
sequenceDiagram
  autonumber
  participant P as Phone
  participant A as routes/ask.py
  participant K as ask.py
  participant D as Reader
  participant S as SQLite
  P->>A: POST /api/ask with the text
  A->>K: understand
  Note over K: what may be an emergency (emergency.py) and questions about Yusri itself (yusri_questions.py) are answered here, with no AI
  K->>D: fill, pick an action and a short form
  D-->>K: form
  K->>K: settle_action fixes mix-ups by keywords
  A->>K: answer
  K->>S: read facts, counts, dates
  K-->>A: answer text and proposals
  A->>S: INSERT requests, what was asked and the outcome
  A-->>P: answer, and proposals to confirm
  P->>A: POST /api/ask/confirm when the person taps Confirm
  A->>S: the change, in one transaction
  A-->>P: done
```

### A phone syncing

Built for phone apps that keep their own copy of a home beside the server. A home now lives on a server or on the
iPhones, chosen once, so the iPhone app in a server home does not keep such a copy: it uses the same routes as the page
(and `POST /api/receipts` for a receipt it read itself). The route stays for older iPhone apps and a possible Android
app; `docs/dev/API.md` says more. A phone that syncs sends its changes to this one route, `/api/sync`. The rule is
one sentence, and nothing else is weighed: **the server decides — a change a phone sends is taken only when nobody
else changed that row first, and otherwise it is refused and the server's own version goes back to the phone.** Not
which clock is later, not which device is bigger. `household/sync.py` holds that sentence as `RULE`, so the phones
are proved against the same words. `changed_at` is always this computer's own stamp, never a phone's, so a phone with
a wrong clock cannot make its change look newer.

Twelve tables sync (`SYNC_TABLES`), and every other table is in `NEVER_SYNC` with the reason, so a table added later
cannot quietly start or stop syncing (`tests/test_sync.py` fails on a table in neither list). What a phone receives is
`db.may_see`'s answer and nothing wider, so sync can never show a phone more than the pages would: money never reaches
a child.

```mermaid
sequenceDiagram
  autonumber
  participant F as Phone app
  participant R as routes/sync.py
  participant Y as sync.py
  participant S as SQLite
  F->>R: POST /api/sync with the device, how far it had got, and its changes
  R->>Y: run, behind the same sign-in and levels as every page
  Y->>S: for each change, is the row still as the phone last saw it?
  S-->>Y: yes, or somebody else was first
  Y->>S: taken, with this computer's stamp and the device as changed_by
  Y->>S: refused, and the server's own row goes back
  Y->>S: everything the phone has not seen, inside db.may_see
  Y->>S: remember how far this device has got
  Y-->>R: what was taken, what was refused and why, and the rows to keep
  R-->>F: the phone shows a refusal to the person
```

A row that only ever adds (a stock event, a tick done) never collides: a new row has nothing to disagree with, and
changing or deleting one is refused by the database's own append-only guard.

## 4. Where the data is kept

One SQLite file, `data/household.db`, and nothing anywhere else. 54 tables at schema version 68; `MIGRATIONS` in
`household/db.py` is the only place the structure is defined, each entry running once and in order. Every table
with its columns, keys and checks is in [the database schema](dev/SCHEMA.md), written from the database itself;
the picture below is only what points at what. The groups below
name the tables that carry the family's records; the rest hold what the app needs to work (`sessions`,
`trusted_devices`, `settings`, `push_subscriptions`, `done_ops`, `extractions`, `requests`, `drafts`, and sync's own
`sync_ops` and `sync_devices`).

```mermaid
flowchart LR
  subgraph who["Who"]
    people["people<br/>family, role, PIN hash, language, may, prefs"]
  end
  subgraph buying["What was bought"]
    receipts["receipts<br/>shop, date, total"]
    purchases["purchases<br/>one receipt line, append-only"]
    products["products<br/>name, brand, barcode, pack, category"]
    categories["categories<br/>the family's own, each in en and de"]
    names["names<br/>a product name in en and de"]
    stock["stock_events<br/>bought, used, thrown away"]
    shopping["shopping_items"]
  end
  subgraph plans["What is planned"]
    tasks["tasks + task_completions"]
    routines["routines + routine_ticks + rewards"]
    kids["child_checks + child_check_log"]
    bins["waste_pickups"]
  end
  subgraph papers["Kept apart from spending"]
    contracts["contracts + contract_prices"]
  end
  receipts --> purchases
  purchases --> products
  products --> categories
  products --> names
  products --> stock
  products --> shopping
  people --> tasks
  people --> routines
  people --> kids
```

Three rules this picture is built on:

- **A receipt line is never changed.** `purchases` carries the triggers `purchases_keep_u` and `purchases_keep_d`,
  which abort any UPDATE or DELETE, so spending and statistics always match the receipts the family saved. A mistake is
  fixed by voiding the whole receipt (`voided_at`, `void_reason`) and saving it again. Only `household/erase.py` lifts
  those triggers, inside one transaction, to delete a child completely.
- **Stock is a log, not a number.** The amount in stock is the sum of its `stock_events`, so the history stays whole.
- **A synced row carries its own name, when and by whom.** The twelve tables sync carries have `uuid`, `changed_at`
  and `changed_by` (migration 66), so a phone can name a row without this computer's integer id and the server can
  tell whether anybody else changed it first. The other tables do not: they would hold columns no code reads, and
  `market_products` alone would add about 30 MB to the file and to every backup.
- **A category keeps the word it was saved under,** because `products.category` and `purchases.category` point at it.
  `household/categories.py` stores only the two sides a person reads, the same way `household/names.py` does for
  product names. The six built-in categories are keys the page translates from its own texts and are not rows here.

## 5. Trust boundaries

There are no accounts: anyone on the home Wi-Fi who opens the page is family. These checks keep the rest out.

```mermaid
flowchart LR
  req["A request"] --> host{"home_host<br/>Host header a home name?"}
  host -- "no" --> deny1["400 unknown_host"]
  host -- "yes" --> pinck{"who_guard<br/>signed in, admin, child?"}
  pinck -- "not allowed" --> deny2["401 who_needed / 403"]
  pinck -- "allowed" --> origin{"same_origin<br/>a write from another website?"}
  origin -- "yes" --> deny3["403 other_origin"]
  origin -- "no" --> route["The route"]
  route --> aibox["The AI may read and suggest"]
  aibox --> person{"A person confirms"}
  person --> saved[("Saved")]
  route -- "AI server address" --> priv{"place.check<br/>a private address in the home?"}
  priv -- "no" --> deny4["refused"]
```

| Boundary | Code | Rule |
|---|---|---|
| Host check | `hosts.allowed` in `home_host` | Only localhost, private addresses, `*.local`, the computer's own name and `HOUSEHOLD_HOSTS`. Stops DNS rebinding |
| Sign-in and personal PINs | `pin.ADMIN`, `pin.PAGE_ROUTES`, `pin.CHILD_READS`, `who_guard` | Choosing a person signs the device in. Once anyone has a PIN, a device that isn't signed in gets nothing; admin pages need an admin, a child gets one level per page from a parent, a route that belongs to no page is refused to a child unless `CHILD_READS` names it, and a profile without a PIN is chosen only on a trusted device. A changed or removed PIN ends that person's other sign-ins and their reminders there. Five wrong PINs mean a minute's wait, doubling with each further five up to an hour. Over HTTPS the cookies are marked Secure |
| A home that moved | `moving.refused_after_move` in `moved_away` | After the moving backup every change is refused (409 `moved_away`). Signing in, view choices, Ask, another backup and whatever shuts a lost phone out still work, until an admin keeps using this computer |
| Same origin | `same_origin` | A write from another website a family member visits is refused |
| Upload size | `body_size` | An upload bigger than any Yusri takes (`MAX_BODY`) is refused before it arrives, and a restore once the home has data, so nobody on the Wi-Fi can fill the disk |
| Private network | `hosts.is_home_address`, `place.check` | The AI server must be an address in the home. Photos cross the home network unencrypted, so only a trusted network |
| The AI | `household/receipts.py`, `household/ask.py` | It reads and classifies. Code computes every fact, date and number, and nothing it produces is saved without a tap. No medical advice: a medical question is refused by code before the AI writes, and where one names a medicine in a question about the app, only the written guide answers |
| Sync | `household/sync.py`, `household/routes/sync.py` | `/api/sync` sits behind the same sign-in, levels and `db.may_see` as the pages, so a phone is never shown more than the app would show. A clash is settled by the server alone, never by a phone's clock |
| Data | `household/db.py`, `household/backups.py` | Photos aren't stored. Backups stay in `data/backups` and an optional folder the family picks |
| Connected features | `household/online.py`, `household/push.py` | Offline first. Everything that needs the internet is listed in `online.EXTRAS`, off until an admin switches it on under More → Settings → Connected features, with what leaves the home. Web Push accepts only push services' addresses and encrypts the text for the phone. `tests/test_online.py` fails when a module reaches the network unlisted |
| HTTPS | `household/secure.py`, `Caddyfile` | Optional. Caddy's own certificate authority, no internet; or Tailscale, a connected feature, after which only this computer's own Tailscale name is answered |

## 6. Install choices

```mermaid
flowchart TB
  how{"How to run Yusri"}
  how --> script["start.sh or start.bat<br/>the main way: uv sets up Python, Ollama runs beside it"]
  how --> docker["Docker, optional<br/>Dockerfile and compose.yaml, Ollama on the host or in compose"]
  script --> pick["models.py picks a model that fits the memory"]
  docker --> pick
  pick --> where{"Where the AI runs"}
  where --> here["This computer"]
  where --> other["An AI server in the home<br/>set up with scripts/ai-server.sh or ai-server.ps1"]
  other -. "doesn't answer" .-> here
```

| Choice | Files | When |
|---|---|---|
| Start script | `start.sh`, `start.bat` | Most homes. Installs what's missing, downloads the model, starts on port 8080 |
| Docker | `Dockerfile`, `compose.yaml` | When the computer already runs containers |
| HTTPS | `Caddyfile`, `household/secure.py` | Optional, for the installable app: Caddy on port 8443 (start scripts, or Compose's `https` profile), or Tailscale Serve ([user guide](user/README.md#https-optional)) |
| AI server | `household/place.py`, `household/aisetup.py`, `scripts/ai-server.sh`, `scripts/ai-server.ps1` | When Yusri's computer is slow at the AI. If the server doesn't answer, this computer reads, slower |
| Moving | `household/moving.py` | To a new computer with a moving backup ([user guide](user/README.md#backups-and-taking-your-home-elsewhere)) |

## Keeping this page true

`tests/test_docs.py` checks that every module, file and route this page names exists, and that each diagram is one
GitHub draws. After adding a router, a middleware or a new AI call, update the diagram it belongs to.


## Private continuation integrity boundary

`household/pin.py` supplies shared plan visibility and session-derived actor helpers. Calendar/routine mutations apply object checks in addition to the middleware's route levels. Retry/recovery caches are session/device scoped. SQLite migration 49 snapshots tick awards through database triggers, including import paths; `household/stars.py` derives balances from those snapshots and explicit redemptions. `household/erase.py` removes reward and award references in the same deletion transaction.


## Photo library and calendar idle display

`household/photos.py` normalizes uploads and builds metadata; `routes/photos.py` handles guarded uploads, media, bulk edits, ordering and album CRUD. Schema migration 50 stores images/thumbnails as database BLOBs so existing transactional backups/restores remain complete. Request models live in schemas.py. There is no new service, directory mount or internet dependency.

`web/pages/photos.js` manages library state in the main More settings list; `web/screensaver.js` owns device-local preferences, idle detection and the overlay lifecycle. Only featured media identifiers and album memberships enter the adult slideshow manifest. Each slide refreshes access/membership; failures close the overlay. Navigation and activity invalidate in-flight openings, and profile/background checks dismiss private content. Ask's photo_query and facts_photos count from SQLite only for signed-in admins; help never generates mutations.
