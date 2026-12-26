# Yusri: developer guide

> For people working on the code. [Back to the README](../../README.md) · [Contributing](../../CONTRIBUTING.md) · [Architecture](../ARCHITECTURE.md) · [Data pipeline](../DATA_PIPELINE.md) · [API](API.md)

## Working with Claude Code

Every change follows a few house rules: docs and help in both languages in the same commit, an ⓘ and a help topic for every page, and tests on made-up data only. Open work is in GitHub issues.

## Code map

```mermaid
flowchart LR
  B["Browser: household/web"] -- "/api" --> S["FastAPI: server.py"]
  S --> R["receipts.py: read and clean"] --> O["Ollama: qwen3.5:4b"]
  S --> A["ask.py: typed requests"] --> O
  S --> N["analytics.py: statistics"] --> Q
  S --> L["routines.py: rhythm, ticks, file"] --> Q
  S --> K["kids.py: schedule, windows, reminder tasks"] --> Q
  S --> D["db.py: migrations"] --> Q[("SQLite: data/household.db")]
  L --> F["data/exports/routines.json"]
```

| Path | Holds |
|---|---|
| `household/db.py` | Schema as numbered `MIGRATIONS` (a `before-migration-*` backup is written first), views, backup, and `tx`, the transaction every write with several steps runs in |
| `household/backups.py` | Manual and daily backups, rotation (how many: `backup_keep`, 10 by default), the optional second folder and its last result |
| `household/storage.py` | How much room Yusri takes, part by part, and where each part is (#8): one measurement for About, Data and backup and Ask. Paths come from the running app; in Docker the folder on the computer from `HOUSEHOLD_DATA_HOST` or `/proc/self/mountinfo` |
| `household/receipts.py` | Prompts, forms, and code conversion of prices, dates and pack sizes |
| `household/server.py` | `create_app`: the shared core (settings, the reader, the AI place, middleware, the `Db` dependency) and the helpers the routes use |
| `household/routes/` | The API, one `APIRouter` per feature (people, receipts, stock, models, shopping, calendar, routines, analytics, names, settings, ask, kids, waste, backup, market, about, imports, pin, feeds, online, secure). `home.py` is registered last and is the only router that calls the others' routes: `GET /api/home-start` runs the fourteen Home used to ask for one by one and sends one answer, each piece still checked against `pin.member_may` for its own path, so a piece a person may not see comes back null. Each module's `register(app, ctx)` takes the core from `ctx`, and calls another router's helper through `ctx` when it runs, so the order of registering doesn't matter for that. A new route goes into its feature's module; then write the route snapshot again (`YUSRI_WRITE_ROUTES=1 .venv/bin/python -m pytest -q tests/test_routes.py`), give it a one-line docstring, and write the API page again (`.venv/bin/python scripts/api_docs.py`, checked by `tests/test_api_docs.py`) |
| `household/schemas.py` | The request models, checked before any code runs |
| `household/same_name.py` | Whether a product on our receipts may be the same as an entry of a price list, by their names. Only finds what to ask. The names both apps must agree on are in `tests/pricecheck_names.json` |
| `household/backup_box.py` | Opens a backup the iPhone locked with a password (`.yusribox`: PBKDF2, AES-256-GCM), piece by piece so 4 GB fit a small server. Only opens, never writes one |
| `household/yusri_questions.py` | Questions about Yusri itself (is the server connected, how do I connect, no server, change the model, the weather), told by their words before the AI is called and answered (only when every word of the sentence is in that topic's list: when in doubt a word stays out, because an appointment taken for a question is not saved) in all five languages. Buttons are named as the page names them: a test fails when one is renamed. The fixed list is `proof/ask_fixed.json`; `proof/ask_fixed.py <address>` runs it against a made-up home |
| `household/emergency.py` | Sentences that may be an emergency, told by their words before the AI is asked, and the one answer: call for help. A thing that is no food counts only with swallowing, eating or drinking; words of the household's own business (buy, list, need) make it stricter. **It will always miss some:** a list of words is not understanding. A missed sentence goes on as any other, to the medical refusal (`ask.medical`) or to the AI, which is told to give no medical advice. The list is closed since 24 Dec 2026: don't widen it for single sentences, because each new word also takes something from the household |
| `household/app_guide.py` | The guide and these answers for somebody asking in the iPhone app (`client: ios`): its own Settings list and tab bar, and no step with a browser, HTTPS, Docker or a start script. A topic it does not list has the web guide's steps |
| `household/help.py` | How to use the app, written out in both languages. Change it when a screen changes |
| `household/analytics.py` | Statistics: any measure by any group for any period, the period before, and what stands out, all in code |
| `household/routines.py` | What's due, progress, the routines file, restore and CSV, all in code |
| `household/routine_icons.py` | Your own picture for a routine you make yourself: `prepare` takes only a PNG up to 10 MB (at most 40 million pixels), scales it down to fit 312 × 312 px keeping its shape, and saves it again without its metadata, with 256 colours if it would still be over 312 KB; `is_everyday` tells Yusri's routines, whose pictures can't change. Pictures live in `routine_custom_icons` (migration 56), at most 16 MB together with family routine pictures (`family_routines`, migration 60), so they go with every backup |
| `household/web/theme-motion.js` | What moves in a seasonal theme: Snow's falling flakes (one element each, moved by CSS alone) and the first 20 seconds of glow in Lanterns |
| `household/web/unsaved.js` | Nothing typed gets lost: what counts as changed on a form page (`data-keep`) or in a pop-up, and the one question before it is left (`data-leaves`, the back arrow, the menu, the browser's back) |
| `household/web/main.js`, `core.js`, `chrome.js`, `pages/*.js`, `i18n/*.js`, `start.js` | The pages, split from the old `app.js` (R4) into ES modules (T-7). `index.html` loads `main.js` alone; `main.js` brings in every file, then calls `boot()` in `start.js` to draw the page. Each file says at the top which names it takes from which other file (`import`) and marks with `export` what other files may take, so nothing depends on the order of a list in the HTML. Three rules the browser enforces quietly, and `tests/web/es-modules.test.cjs` loudly: a name must be imported to be used, a name must be exported where it comes from (one miss stops the whole page loading), and an imported name cannot be assigned to - the file that owns such a name has a `setX` for it. At load a file may use the browser but not another file, because the files refer to each other and the one still being read has nothing to give yet. The tests read them all in the order `main.js` names (`tests/shared.py`, `page_js()`). `show()` moves a page's leading back link and `h2` into the top bar, so pages write them as before. Each page function starts with `page("key")`, which shows the ⓘ there; **a new page needs `page("key")`, a `PAGE_TOPICS` entry and `about_key` text in both languages**, or `test_every_page_explains_itself_and_links_to_yusris_help` fails |
| `household/ask.py` | Ask Yusri: the AI's two steps, code corrections, answers, offers and written advice; code answers whatever it can. `FACT_PAGES` and the `facts_<page>` parts give the AI a summary of every page; **a new page needs its own `facts_` part**, or `test_every_page_of_the_app_is_known_to_the_ai` fails |
| `household/waste.py` | Bin collection: settings and company colours, reading a calendar PDF by code, the model's reading of a photo, comparing the two, and one reminder task per collection day |
| `household/contracts.py` | Contracts, papers and warranties: the last day to cancel by date arithmetic on the family's own data, costs from the price history (apart from receipt spending), and the scan check; never for a child |
| `household/kids.py` | Children's schedule, age windows, states, reminder tasks (rewritten only on a real change), done dates and their corrections, and matching booklet rows, all in code |
| `household/checkups/<code>.json` | The schedule itself, as data: one file per country (`de.json` today), each line with its code, both languages and its age window, plus the printed-code pattern and the booklet aliases. The condition in the code is whether the file exists, never which country it is: a country without a pack fills in nothing, because one country's dates would be wrong for another. Adding a country is one more file and no code change |
| `household/erase.py` | Deleting a child completely (HH-KID-06): what is theirs alone goes, shared entries lose them, household records lose the name; the append-only triggers are lifted only inside that one transaction and put back from their own SQL |
| `household/details.py` | Dates, times, periods, people and units, read from the request by code |
| `household/pricecheck.py` | Price check: what the family pays against the market data it brought. Every figure is worked out here, no AI; the page only draws it |
| `household/stars.py` | Stars and rewards for children's routines: the first tick keeps its owner, name and stars, so later edits change nothing earned |
| `household/packs.py` | What one pack of a product holds, and the choice "single pieces", kept as a setting so an iPhone app still takes this home's backup |
| `household/stock.py` | Stock and products: what is in the house, what a pack holds, how healthy the data is |
| `household/schedule.py` | The next timed appointment in the household's time zone, from the calendar the person may see |
| `household/worded.py` | Yusri's own reminders (bins, check-ups) worded again in the reader's language whenever they are shown |
| `household/ask_languages.py` | Ask's answers and the written help in French, Spanish and Arabic |
| `household/hosts.py` | Which addresses count as home; anything else gets `unknown_host` |
| `household/board_colors.py`, `identity.py` | The people's calendar colours, and comparing account names without changing how they are shown |
| `household/similar.py` | Saved products with nearly the same name, offered but never joined without a tap |
| `household/deposit.py` | Bottle deposit: the family's words, the match that allows one misread letter, and whether deposit counts as spending |
| `household/names.py` | Names in the home's two languages: the `names` table, how they're shown and found. The `de` column is the local language's slot whichever language that is (`details.slot`), so there is no table change per language |
| `household/db.py` and [`SCHEMA.md`](SCHEMA.md) | The schema lives in `MIGRATIONS`; `SCHEMA.md` shows every table, column, key, check, index and trigger, written by `scripts/schema_docs.py` and checked by `tests/test_schema_docs.py` |
| `household/categories.py` | The family's own product categories in English and German (HH-LANG-05): the two sides a person reads, on the `categories` table. The stored word is the key every product and receipt line points at and never changes; `names.sides` decides which side keeps it |
| `household/imports.py` | Import a plan (F1): reading CSV, TSV and `.ics` into rows of one shape, the kind of each row by words, dates as families write them, presets, and comparing with the last import of the same source. No AI, and nothing is fetched. Its routes are in `household/routes/imports.py` |
| `household/sync.py` | Sync with the phones (MS1), with the server as the only truth. **The server decides: a change a phone sends is taken only when nobody else changed that row first, and otherwise it is refused and the server's own version goes back to the phone.** `SYNC_TABLES` says which tables travel and `NEVER_SYNC` why each of the others does not, so a new table is in one list or fails `tests/test_sync.py`. A phone receives only what `db.may_see` allows and never more than its `pin.LEVELS` let it see; a child never gets money or the Children pages. Migration 66 put `uuid`, `changed_at` and `changed_by` on the twelve tables of `SYNC_TABLES` (Hadi, 11 December 2026: the rest would hold columns no code reads, and `market_products` alone would add about 30 MB to the file and to every backup) (matching the phone's own `PHONE_SYNC_COLUMNS`, shipped first) and migration 67 the log `sync_ops`, written by each table's own trigger. `routes/sync.py` is the one endpoint |
| `household/feeds.py` | The family calendar on the phones (F4): `build` writes one person's `.ics` feed (for_person, tasks, bins, imported plans, alarms). `routes/feeds.py` makes links, issues fresh ones, takes them back, and serves `/cal/<token>.ics`. Only the token's hash is stored (migration 68), as for sessions, PIN devices and trusted devices, so a backup carries no working link; the link and its QR code (zxing-cpp) therefore come back once, from the call that makes or renews it, and never again |
| `household/synth.py`, `proof/synth_receipts.py` | Made-up receipts (ML0), in the app since AI3 so the self-test can use them; the proof script builds a folder of them: German chain layouts, photo problems, an answer per picture, all from a seed. `proof/synth/` is rebuilt, never committed. `bench_receipts.py --set synth` scores them |
| `household/learn/` | Yusri's own small models (Phase 6b): `matcher.py` (product matcher and category guesser from confirmed receipt lines, ML1/ML2), `forecast.py` (Croston SBA and how sure stock lasts, ML4) and `backtest.py` (replays the stock history to compare shopping methods). Plain Python, seeded, no AI |
| `household/insights.py` | What stands out (ML7): price jumps, duplicate receipts, shelf life and products often thrown away, all by code, each finding with a key to dismiss it. `prefill_expiry` fills a scanned known product's best-before from its shelf life |
| `household/prep.py` | Preparing a receipt photo before reading (ML5): crop, deskew, contrast, strips, joining strips and marking fields two readings saw differently. `Reader.read` uses the steps in `settings.reading`; `Reader.read_sharper` reads a receipt that doesn't add up once more at `SHARP_SIDE` and keeps it only if it adds up; `Reader.cascade` (ML6) re-reads a receipt that still doesn't add up with `settings.reading.bigger` and keeps that reading only if it adds up |
| `household/pin.py` | Who uses a device (P1): choosing a person signs the device in (`sessions`, token hashed, 30 days); a grown-up may have a personal PIN (scrypt, on `people.pin`); `ADMIN` lists admin-only routes, `CHILD_NEVER` what a child never reads, `LEVELS` and `PAGE_ROUTES` a child's level per page, route by route (`people.may`), `CHILD_READS` the few reads that belong to no page and are open to a child anyway (each with its reason beside it); anything else is refused, so a route nobody lists is a visible 403 and not a silent leak (`tests/test_permission_default.py`); `trusted_devices` the devices on which a profile without a PIN may be chosen. The `who_guard` middleware in `server.py` answers 401 `who_needed` (a PIN exists and the device isn't signed in) or 403; `admin_or_403` refuses a `by` that isn't the signed-in person. `routes/pin.py` signs in and out and sets PINs and rights; `python -m household reset-pin` removes every PIN. A new admin route goes into `ADMIN` and `tests/test_pin.py` |
| `household/secure.py` | HTTPS as a choice (P2, decision D1): the mode in `settings` (`off`, `caddy`, `tailscale`), the sites Caddy makes certificates for, Caddy's root certificate in `data/caddy/`, this computer's own Tailscale name. `python -m household https` prints the plan the start scripts follow; `Caddyfile` (repo root) is the one Caddy config, for the start scripts and `compose.yaml`'s `https` profile. `routes/secure.py` is the page's API and the certificate download |
| `household/extras.py`, `routes/extras.py` | Home extras (H1–H5): `EXTRAS`, each off until an admin switches it on; the Home Assistant summary and its token, Use soon (code picks, the AI writes two dishes, numbers checked), the cheapest shop over 90 days, the weekly summary and a child's stickers. Code counts everything; no network calls |
| `household/online.py` | Connected features (P4): `EXTRAS`, every feature that needs the internet, each off until an admin switches it on in `routes/online.py`, with the modules that reach the internet for it; `HOME_ONLY`, the modules that only talk to home addresses; `reach`, the one internet check, only on a tap. `tests/test_online.py` fails when a module reaches out without being listed. A new online feature registers here and is switched on nowhere else |
| `household/push.py`, `routes/push.py` | Web Push (P3, D2), a connected feature: this home's VAPID keys, RFC 8291 encryption for *With reminder text*, `service_ok` (only push services' addresses), `send`. The router subscribes phones, picks the mode (admin) and runs the minute's check (`tick`), only in the real app; tests call `ctx.push_tick` with a fake `ctx.push_sender` |
| `household/web/sw.js`, `manifest.webmanifest`, `routes/install.py` | The installable app (P3): the manifest with its share target, icons drawn by Pillow at `/icons/<size>.png`, and the service worker (network first; a kept copy when the answer is late or there is no connection, see HH-APP-07; Share → Yusri; push). It runs only over HTTPS or on localhost; `start.js` registers it, and `core.js` queues ticks with an id (`sendTick`, `done_ops` on the server) |
| `household/plans.py` | Import a plan from PDFs and photos (F3): page texts, dates found by code (formats, ranges, weekdays, times, KW) and the year a plan means, the page prompt and schema for the AI, and `checked`, which flags the AI's rows against code's dates. Measured by `proof/bench_imports.py` |
| `household/market.py` | Market data from files a person brings: reading CSV, TSV, JSON and Excel (`.xlsx` via openpyxl: read-only, values only, parts measured before unpacking, rows and columns capped), guessing columns, the plan (what an import would do), the merge rules, undo, and comparing a product with market prices. No AI, and nothing is fetched |
| `household/barcode.py` | Reads barcodes from a photo with zxing-cpp, locally |
| `household/shopping.py` | The shopping plan: pace, cover and quantity, in code with no AI |
| `household/calendar.py` | Repeating dates and `.ics` files. Calendar search (`GET /api/agenda/search`, `find_entries` in `server.py`) matches every typed word in title, place, note or person name with `casefold`, over all dates, and dates a repeating event by its next time. A whole nickname also matches entries for everyone; past `FIND_LIMIT` those are cut first |
| `household/catalog.json` | The model catalogue (AI3): sizes, held memory, pick order, seconds per receipt. Data, refreshed by an update, and only a hint |
| `household/selftest.py` | A model's self-test (AI3): 5 made-up receipts read with the app's own steps, lines right and seconds, kept per model and computer in `model_tests`; `suggestion` names a model only when it beats the one in use on the same test version |
| `household/models.py` | Hardware fit, the catalogue loaded from `catalog.json`, the model a new home starts with, the memory guard, install and remove through Ollama |
| `household/aisetup.py` | The steps for setting up an AI server per system (macOS, Linux, Windows): one line that fetches `scripts/ai-server.sh` or `.ps1` from Yusri (`/api/ai-server/script.sh`, `.ps1`), the same line with `--off`, and the steps by hand, with this computer's address filled in. `place.find` is Find AI servers (one knock per address of the home /24). The scripts do the steps on the server; their tests run the shell script against fake `systemctl`, `ufw`, `launchctl` and `pfctl` |
| `household/firewall.py` | On Linux start: does ufw or firewalld keep phones out? Prints the one command for the home network, never changes anything |
| `household/moving.py` | Moving computers: counts to compare, checking a backup before it starts a new home |
| `Dockerfile`, `compose.yaml`, `compose.staging.yaml` | The optional Docker install. `docker build --target test .` runs the tests inside the image (CI: `.github/workflows/docker.yml`) |
| `household/place.py` | Where the AI runs: the check of an AI server on the network (reachable, version, models, images, speed; picks its model from what is installed there). `Reader.send` routes calls there and falls back to this computer |
| `household/web/` | One page with no build step. All text is in `TEXT`, in `i18n/en.js` and `i18n/de.js`. `suggestions()` gives every product name box its saved-product chips, `storeFields()` offers saved stores with their address from `GET /api/stores`, and `clearable()` gives every text box its grey x. Each page's area (`PAGE_AREAS`, `TAB_AREAS`) sets `data-area` on the page, and `style.css` gives each area a colour (`--c-shop` and so on, light and dark) for the top bar, the tab and the round icons. Home's cards for today come from `GET /api/home` (next bins after today, running-out and on-the-list counts) and `/api/today` |
| `proof/` | Accuracy tests against the real model: `typed.py`, `names.py`, `app_receipts.py`, `bench_receipts.py` for speed against quality, `bench_booklets.py` for children's booklet pages, `bench_waste.py` for a waste calendar, and `scoring.py`, which scores a read, and `machine.py`, which records the hardware (every benchmark takes `--ollama <url>`), and `compare_db.py`, which compares the counts of a backup and a running app after a move. Receipts in `proof/receipts/` booklets in `proof/booklets/` and waste calendars in `proof/waste/` are never committed |
| `proof/demo.py` | A made-up household filled through the app's own API and served with no AI model: for screenshots, the README tour and looking at every page without real data |
| `tests/` | Fast tests with a fake reader, one file per feature (`test_<feature>.py`, matching `household/routes`), plus `test_web.py` for the page. `shared.py` holds the fake reader, fixtures and helpers; `conftest.py` gives the fixtures to every file, and a test file takes the helpers with `from shared import *` |

## Setup

Install [Ollama](https://ollama.com/download), [uv](https://docs.astral.sh/uv/getting-started/installation/) and git. Python comes through uv.

```bash
git clone https://github.com/Alswied/yusri.git
cd yusri
./start.sh
```

On Windows, run `start.bat`, and the Python path below is `.venv\Scripts\python.exe`.

The start scripts check for Ollama and uv, install the app into `.venv`, start Ollama and pull the model. They copy `pyproject.toml` to `.venv/.installed` and reinstall whenever the two differ, so adding a dependency needs nothing more. Both scripts must stay in step, and `test_the_start_scripts_agree` checks the model name, the links and the line endings.

For the tests, add the developer tools once:

```bash
VIRTUAL_ENV=.venv uv pip install -e ".[dev]"
```

```bash
.venv/bin/python -m pytest
.venv/bin/ruff check .
for f in household/web/*.js household/web/*/*.js; do node --check "$f"; done
```

CI (`.github/workflows/tests.yml`) runs the same three on every pull request to `main` of the public repo, and a pull request can only be merged when they pass. Fork pull requests get no secrets, and the tests need none. In the private repo there is no `main`, so it runs only when started by hand (Actions → Run workflow), and `docker.yml` and `platforms.yml` run only that way everywhere, to keep Actions minutes for the runs that matter, such as before a release. Ruff checks only rules that catch real bugs (syntax errors, undefined names, unused imports, redefinitions, broken comparisons: `E9`, `F63`, `F7`, `F82`, `F401`, `F811`, set in `pyproject.toml`), not style. `node --check` catches a syntax error in the page, which the Python tests can't see.

```bash
.venv/bin/python proof/app_receipts.py http://127.0.0.1:8080
```

`HOUSEHOLD_DATA` and `HOUSEHOLD_PORT` override the data folder and port. `TZ` is the family's time zone (compose sets `Europe/Berlin`); calendar files from other zones are turned into it. `HOUSEHOLD_HOSTS` adds names the server answers to (commas or spaces, `*.example` for every sub-name), for example a Docker service name or a `*.ts.net` name.

## Every system

Code must run the same on Mac, Linux and Windows:

- Don't call tools that come with one system. Photos and PDFs go through `pi-heif` (read only: no GPL encoder) and `pypdfium2`, and memory through `psutil`.
- Open text files with `encoding="utf-8"`, because Windows defaults to something else.
- `.gitattributes` keeps `start.sh` on LF and `start.bat` on CRLF.
- `.github/workflows/platforms.yml` runs the tests on Linux and Windows, then a real first start: no Ollama, install Ollama, download the model, load the page, and ask the real model one question. Start it by hand when the start scripts, dependencies or system-specific code changed.
- The Mac has only been tested on Apple chips. The proof test lists what Linux and Windows have and have not been tried on.

## Rules

Read [the data pipeline](../DATA_PIPELINE.md) before changing anything that touches data.

- Follow-ups (Q4): `ask.follow_up_rest` tells a short follow-up by its words and `ask.follow_up` reuses the question before's form, changing only the day, period, person or thing the new words name (`asked` is the question put together from both). `household/routes/ask.py` keeps each answered question by its `ask_id` for `FOLLOW_MINUTES`, with the person, the sign-in cookie's hash and the signed-in profile; the page sends `follows` with the id of the question it shows. Only when the question before was answered by the AI does the model read both questions.
- The AI never calculates. Exact answers come from code. It writes text in only two places: `advise`, from a code-built summary with every number checked, and `chat`, labelled as possibly wrong. Medical questions never reach either. Fake models in tests prove nothing about accuracy, so re-score after touching a prompt or form: `proof/typed.py` for Ask, and `proof/app_receipts.py` plus a direct read of the Woolworth and Rossmann receipts for reading, because small wording changes move those results.
- Keep the reading form small. Later steps add anything beyond copying.
- Never edit an old migration. Add a new one.
- Connections run in autocommit, so a route that writes more than once runs those writes in `with db.tx(c):`. It opens `BEGIN IMMEDIATE` (two phones saving at once wait for each other), commits at the end and rolls back on any error, a refusal such as `HTTPException(409)` included. Inside another `db.tx` it becomes a savepoint, so a helper that writes several times (`kids.sync_tasks`, `waste.sync_tasks`, `names.change`, `routines.import_all`, `market.apply`) wraps itself and still joins the caller's transaction. Never write `BEGIN`, `COMMIT` or `ROLLBACK` by hand. Don't hold a transaction open across an AI call: read first, then save. A new route that writes more than once needs a test that makes a later write fail (`fail_on` and `all_or_nothing` in the tests) and checks nothing changed.
- Charts read `v_*` views. Anything that reads `purchases` or `receipts` directly must leave out rows where `voided_at` is set.
- Only list a model in `CATALOG` if Ollama labels it `vision`. `scored` is a test result, so leave it out until `proof/app_receipts.py` has measured it.
- The model a new home starts with comes from `models.pick`: the first of `PICK_ORDER` that fits well in the memory budget, else the smallest that fits. `held_gb` (what Ollama held in a real run) beats the size estimate. `SPEEDS` holds seconds per receipt by where the model runs (`shared`, `gpu`, `cpu`); a row with `measured: False` is an estimate, so replace it with the number from the Per hardware table in the proof test once it has run. `start.sh` asks `python -m household.models` which model to download, so it always matches the app. The memory guard (`Reader.guard`) runs before each call to the model on this computer and refuses to load it if less than the reserve would stay free.
- Live camera access needs HTTPS or `localhost`, which is why phones take a photo. `fileButton` lays the real file input over its button: a script's click on a hidden input is ignored on some phones. Tests must use a real tap, not only inject a file. On iPhone, Chrome also needs Camera turned on in Settings, and the page can't detect that.
- There's no password, so two checks in `server.py` keep other websites out. `home_host` runs before everything else and answers 400 `unknown_host` unless the Host header is `localhost`, an IP literal on the home network, a `*.local` name, this computer's name or a `HOUSEHOLD_HOSTS` name. That closes DNS rebinding: a site can point its own name at this computer, but the browser still sends that name. IP literals are safe because rebinding needs a domain name. `same_origin` then refuses writes whose Origin isn't this Host. Which addresses count as home is `hosts.is_home_address` (127/8, 10/8, 172.16/12, 192.168/16, 100.64/10, ::1, fc00::/7, fe80::/10): reuse it for any address the app connects to. Tests come for `http://localhost`, because Starlette's default `testserver` is refused. Assume a private home network.
- Sign-in is `choosePerson` in `chrome.js`, with the logo drawn by `logo()` in the theme colour (`web/icon.svg` is the same logo in green for the browser tab): the phone keeps the person's id in `localStorage`, nothing on the server. An error it can show by name is listed in `LOGIN_ERRORS` and needs an `err_` text in both languages; anything else says Something went wrong. Yusri being unreachable shows `cantReach` with Try again, never a blank page.
- Speed (Hadi, 4 Dec 2026): `cache_rule` in `server.py` says what a browser may keep. The family's data (`/api/`, `/cal/`), the page itself and every error are `no-store`; a script or style named with the version (`core.js?v=…`) is kept a year; every other file (pictures, icons) is `no-cache`, so the browser asks and gets a cheap 304 when it hasn't changed. A route that sets its own rule keeps it. On the page, `readOnce` in `core.js` sends a plain read that is already on its way only once (each caller still checks its own page), and the first `/api/changes` look only records where things stand, so Home is not drawn twice. Pictures are WebP; `tests/test_speed.py` and `tests/web/speed.test.cjs` guard all of this.
- Every screen string needs English and German (French, Spanish and Arabic files are in `household/web/i18n/`; a missing key reads English). A home has a main language (its country's) and a second one, `settings.main_language` and `settings.second_language`, fixed once a person exists; `details.home_languages()` reads them (a home from before 19 Dec 2026 keeps what its names are in, so nothing moves), `details.slot_languages()` says which language each stored slot holds (English keeps `en` whenever the home uses it), `details.slot(lang, conn)` maps a language to its slot. `local_language` and `slot_language` stay in the settings answer for older phones. `details.LANGS`, `details.slot()` and `core.js` (`localeTag`, `decimalMark`, `nameKey`, `slotOf`) are the one place a language's locale, decimal sign and name slot live. Never write `lang === "de"` for a name, a date or a number. Never write `left`/`right` in CSS (use `margin-inline-start`, `inset-inline-end`, `text-align:start`): Arabic sets `dir=rtl` and a test checks.
- Accessibility (V3): a button with only an icon needs an `aria-label` from `t()` (`tests/test_access.py` fails otherwise); a new colour keeps 4.5:1 (`.venv/bin/python proof/contrast.py`); anything that moves stops under `prefers-reduced-motion`; no control draws a focus ring (Hadi, 10 Dec 2026, `docs/UI.md` HH-UI-14).
- Every change updates its docs in the same commit, using the table below.
- A new data table must be covered by a backup, and a routine change must keep `data/exports/routines.json` up to date.

## What to update

| When you change | Update |
|---|---|
| A screen or how something is used | `docs/user/README.md`, `README.de.md` and `household/help.py`, in both languages |
| Data, the pipeline or statistics | `docs/DATA_PIPELINE.md` |
| A route: added, changed or what it takes | `docs/dev/API.md` (run `scripts/api_docs.py`; the rules at its top by hand) |
| Training data (`household/training.py`): what is collected, the photo folder, `CHOICES` |  `docs/FINE_TUNING.md`, `scripts/export_training.py`, `docs/DATA_PIPELINE.md` (Privacy and storage) |
| The receipt prompt or schema, the Ask actions, or how a model is put into Ollama | `docs/FINE_TUNING.md` and `scripts/export_training.py` (training files follow the prompt and the actions) |
| A router, a middleware, a new AI call or an install choice | `docs/ARCHITECTURE.md` (its diagram) |
| Code layout, setup or tools | This guide |
| A new dependency | `NOTICE`, with its licence and what its wheel bundles |
| The start scripts | `start.sh`, `start.bat`, and the install section of the user guides |
| Anything people will notice | `CHANGELOG.md` |


## Photo feature development

The standalone photo settings page is brought in by main.js before screensaver.js/start.js. Test with synthetic JPEG/PNG/WebP only; never commit family photos. Run `pytest tests/test_photos.py tests/test_ask_coverage.py` and `node --test tests/web/*.test.cjs`, then the full suite and JavaScript syntax checks. Migration 50 is additive. Route snapshots and generated API docs include photos. Do not bypass the local-first/private-release gates to preview or deploy this feature.
## Reviewing a UI board

Run `.venv/bin/python proof/demo.py "$(mktemp -d /tmp/yusri-board.XXXXXX)" 8093`
from the preview checkout. Open `http://localhost:8093/` in the in-app browser
and choose Lena. The demo seeds invented household data and uses a stub reader.
Restart this preview after a code change so it reports the current asset
fingerprint. Reload the browser before capturing.

For Family, capture Home and Calendar Week at 375 × 812 in Rosewood and Plum
Evening, then Home in White. At 320 px, check for page overflow and scroll to
the last action. At 1440 × 1000, inspect the timed Week grid and capture Home
with Botanical and then White. Compare with the matching references in
`yusri-ui-handoff/references/`. On the same data, test Add, Enter and Escape
on event details, the person filter, Today and task completion with Undo.

Use the Plum Evening board (R7) to check the desktop Week title and date,
progress cards, banner, toolbar, hour gutter and footer in their vertical
order. Use the Botanical board (R5) for the narrow rail, greeting and Add
alignment, three status cards, two main panels and single Ask/Scan strip.
On the phone, check the hero, pastel event rows, task checkbox and ownership
alignment, and selected bottom tab. Keep fixture values out of the comparison
criteria. The time-change badge and earned-stars card require matching data.
