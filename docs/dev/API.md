# Yusri's API

Yusri's page talks to the server over a JSON API under `/api/`. The iPhone app uses the same routes as the page, plus
the few described under [For the iPhone app](#for-the-iphone-app). Two are made for other programs: the **Home
Assistant summary** and the **calendar link** for phones. All of these are described in full below, and nothing else
should be called from outside.

The first part of this page is written by hand: the rules every route follows. The second part, from
[Every route](#every-route), is written by `scripts/api_docs.py` from the code: each route, who may call it, what it
takes, and every error code. `tests/test_api_docs.py` fails when that part is behind the code, so after changing a
route run:

```bash
.venv/bin/python scripts/api_docs.py
```

FastAPI's own `/docs` page is switched off: it loads its scripts from the internet, and Yusri works unplugged.

## The rules every route follows

**Home only.** A request whose `Host` is not one of the home's names or addresses gets `400 unknown_host` before
anything else runs. That stops a web page on the internet from reaching Yusri through the browser (DNS rebinding).
Names the family adds go in `HOUSEHOLD_HOSTS`. `household/hosts.py` decides.

**Who is calling.** A device signs in as a person with `POST /api/session` (`person_id`, and `pin` if that person has
one). The answer sets the cookie `yusri_who`, kept 30 days with `stay`, otherwise until the browser closes (at most 12
hours). Changing or removing one's own PIN answers with a new cookie of the same kind and end, and ends that person's other
sign-ins with their reminders. The `who_guard` middleware in `household/server.py` then applies `household/pin.py`:

| Case | Answer |
|---|---|
| Nobody has a PIN and the device isn't signed in | Everything works, as in a home without PINs |
| Someone has a PIN and the device isn't signed in | `401 who_needed`, except the routes marked *anyone at home* |
| An admin route, called by someone else | `403 admin_only` |
| A child, and the page level a parent chose isn't reached | `403 child_not_allowed` |

A profile without a PIN can only be chosen on a device an admin trusted. Routes that act for an admin also take `by`,
the acting person's id, and check it.

**A home that moved away is read only** (FN-12). After `POST /api/move/out` every change answers `409 moved_away`,
except signing in and out, also from afar (`/api/session/elsewhere`, `/api/people/{id}/sign-out`), a PIN
(`/api/people/{id}/pin`), `DELETE /api/device/trust`, `POST /api/push/unsubscribe`, a person's look and prefs, `POST /api/ask`, `POST /api/backup`, `POST /api/restore` (which
keeps its own `home_not_empty`), `POST /api/move/out` and `/stay`, and `POST /api/sync`, which answers but refuses each
change it is sent with `moved_away`. `POST /api/move/stay` takes `by` and needs an admin. `household/moving.py`
(`WHILE_MOVED`) holds the list.

**Conventions.**
- Dates are `YYYY-MM-DD`, times `HH:MM`, moments ISO 8601 with a time zone.
- Money is a whole number of cents, in the home's currency (`GET /api/settings/currency`). Yusri never converts.
- `person_ids` is "these people only"; empty or missing means everyone. One person is also stored as `person_id`.
- Product and category names are stored once and shown in the reader's language, through `GET /api/names` and `GET /api/categories`.
- Lists come in the order they are shown. A read the page no longer needs may be dropped by the page (`stale`).
- `GET /api/changes` returns a number that grows with every saved change. Pages poll it to know when to refresh. `who` is
  the person the device is signed in as, or `null`; in a home without PINs the answer may renew a 30-day sign-in's cookie.

**Errors.** A refused request answers `{"detail": "<code>"}`. A request whose fields fail a check answers 422 with
FastAPI's list. The list's first `msg` is `Value error, <code>` when Yusri's own check failed, such as
`repeat_needs_date`. [Error codes](#error-codes) lists every code and the words a person sees for it.

## For other programs

### Home Assistant summary

`GET /api/ha/summary` with `Authorization: Bearer <token>`. It is switched on, and the token made, under
More → Settings → Home extras → Home Assistant. That card also gives ready-made lines for `configuration.yaml` and a
dashboard card.

| Answer | When |
|---|---|
| `200` and the summary | The link is on and the token is right |
| `401 bad_token` | No token, or not the current one (New token stops the old one at once) |
| `404 not_found` | The link is switched off (switching off forgets the token) |
| `400 unknown_host` | The address isn't one of the home's |

Read it every few minutes: Home Assistant's `scan_interval: 300` is plenty. Each read is counted by code from the
database, with no AI, and is noted as *last read* on the card. Yusri never calls Home Assistant.

| Field | Type | What |
|---|---|---|
| `state` | number | The sensor's own value: how many bins go out tonight |
| `date` | date | Today, as the server sees it |
| `bins_tonight` | `{en: [text], de: [text]}` | Bins collected tomorrow, so out tonight, in both languages |
| `bins_tomorrow` | `{en: [text], de: [text]}` | Bins collected the day after, so out tomorrow evening |
| `expiring_3_days` | number | Items expiring within 3 days, medicines included in the count |
| `expiring_items` | list of text | Their names, food only, at most 10 |
| `tasks_today` | object | Per person's name (`family` for everyone): `today`, the titles due today, and `overdue`, a count |
| `next_checkup` | object or null | The first child check-up to book or due: `child`, `name_en`, `name_de`, `status` (`book` or `due`), `from`, `until` |
| `plans_tomorrow` | list | Imported plans for tomorrow: `title`, `source`, `closed` (true for a closed day) |
| `on_list` | number | Open lines on the shopping list |
| `digest` | object | The weekly summary, only when that extra is on |

No prices, medicine names, notes or receipts are ever in it. An example, from the made-up demo household:

```json
{"date": "2026-11-24", "state": 1,
 "bins_tonight": {"en": ["Organic waste"], "de": ["Biotonne"]}, "bins_tomorrow": {"en": [], "de": []},
 "expiring_3_days": 0, "expiring_items": [],
 "tasks_today": {"Jonas": {"today": ["Fahrrad zur Werkstatt"], "overdue": 1},
                 "family": {"today": ["Biotonne rausstellen (Abholung Mi 25.11.)"], "overdue": 0}},
 "next_checkup": {"child": "Mia", "name_en": "Dental check FU1c", "name_de": "Zahnarzt FU1c", "status": "due",
                  "from": "2026-02-08", "until": "2027-02-08"},
 "plans_tomorrow": [], "on_list": 3}
```

### For the iPhone app

The iPhone app is signed in like the page and keeps the same rules. These parts are there for it.

**What kind of home this is** (FN-08). `GET /api/status` (open, so a phone can ask before signing in) and
`GET /api/version` both carry:

| Field | What |
|---|---|
| `home` | Always `server`: a home this code answers lives on a server, never on a phone alone |
| `features` | What this server can do that an older one could not, as words. Today: `receipts.save`, `restore.locked` |

A server older than this sends neither key. The app takes a missing `home` as `server` and a missing `features` as an
empty list, and then keeps its older way. A new feature word is added in `server.FEATURES` in the same change that adds
the feature; `tests/test_installable.py` checks that each word's route is there.

**A backup locked with a password** (FN-10, feature `restore.locked`). `POST /api/restore` also takes the iPhone's
`.yusribox` file, with the form field `password`. Without one the answer is 422 `backup_locked`; `backup_password` means a
wrong password or a damaged file, never which. A later kind of box is `backup_newer`. The format is in
`household/backup_box.py`.

**Why Price check is empty.** When `GET /api/market/check` has nothing to show, `why_empty` says why, for the app to choose its
own words: `no_purchases`, `euro_only` (only euro prices are compared, and this home has none), `no_list`, `no_prices`,
`old_prices` or `no_near`. It is `null` when there is something to show. An unknown value means: nothing to compare yet.

**A draft's lines** carry `each_cents` when the receipt prints the price for one piece or per kilo beside quantity and
price (1,99 for "0,842 kg x 1,99 EUR/kg"). It is for showing only: confirming takes no such field.

**A receipt the phone read itself** (FN-07, feature `receipts.save`). `POST /api/receipts` takes the same fields as
confirming a draft (`store`, `date`, `lines`, and `branch`, `total_cents`, `person_id` if known), plus `uuid`, the
phone's own id for this receipt. It is saved exactly as a confirmed draft is: a purchase per line, stock for each line
in stock, the shopping list ticked off. `currency` may be left out or `null`: the receipt is in the home's currency. Another
currency than the home's is refused: the amounts would be counted as the home's money.

| Answer | When |
|---|---|
| `201 {"id": n, "again": false}` | Saved |
| `200 {"id": n, "again": true}` | A receipt with this `uuid` is already saved: nothing new is saved, so sending again after a lost answer is safe |
| `410 not_found` | A receipt with this `uuid` was deleted for good on another device: it does not come back |
| `403 child_not_allowed` | A child whose parent has not given the scan right |
| `422 other_currency` | The receipt names another currency than the home's |
| `422` | A field fails its check, as for a draft |

Without a `uuid` every request saves a new receipt. The receipt is always saved on the signed-in person's name, whatever
`person_id` says.

**`/api/sync` is not for a server home's phones** (FN-14). `POST /api/sync` and `GET /api/sync/tables` (MS1,
`household/sync.py`) were built for phones that keep their own copy of a home and work beside the server: a phone
sends what it changed and gets back what it has not seen, and the server decides every clash. A home now lives on a
server or on the iPhones, chosen once, so no phone should keep a second copy of a server home: an iPhone in a server
home reads and writes through the same routes as the page. Up to server 1.2.2 the iPhone used `/api/sync` only to save
a receipt it read itself (an empty receipt, then corrected); with `receipts.save` in `features` it uses
`POST /api/receipts` instead. The route stays, with its rules, for those older apps and a possible Android app;
whether to close it later is still to be decided.

### Calendar link for phones

`GET /cal/<token>.ics` is one person's calendar as an iCalendar file (RFC 5545), read by the phone's own calendar app
about once an hour. The token is the only key, so the link is made per person under Calendar → Yusri's calendar on my
phone and can be taken back there. A taken-back link, or a removed person's, answers `404 not_found`.

It holds that person's events and tasks (tasks as whole-day entries with an *Open in Yusri* link), and, as chosen on
the link, the bin days, imported plans and phone alerts. Repeats are `RRULE`s; each entry's alert is a `VALARM`. The
feed is one-way: changes on the phone don't come back. `household/feeds.py` builds it.

<!-- generated: scripts/api_docs.py writes everything below; don't edit it by hand -->

## Every route

274 routes, grouped by feature.

Routes are listed in the order requests are matched. **Who** and **Child** come from `household/pin.py`; routes that act for an admin also check the `by` they are sent. Answers are JSON unless a file is named.

| Feature | Routes |
|---|---|
| [Photo library and screensaver](#photo-library-and-screensaver) | 10 |
| [Core](#core) | 3 |
| [Home](#home) | 1 |
| [People](#people) | 5 |
| [Sign-in and PINs](#sign-in-and-pins) | 13 |
| [Receipts and adding products](#receipts-and-adding-products) | 17 |
| [Stock](#stock) | 9 |
| [Shopping list and deposit](#shopping-list-and-deposit) | 13 |
| [Stock translation](#stock-translation) | 10 |
| [Calendar and tasks](#calendar-and-tasks) | 17 |
| [Calendar links](#calendar-links) | 5 |
| [Importing plans](#importing-plans) | 6 |
| [Routines](#routines) | 26 |
| [Children](#children) | 21 |
| [Bins](#bins) | 7 |
| [Contracts, papers and warranties](#contracts-papers-and-warranties) | 14 |
| [Statistics](#statistics) | 8 |
| [Market data](#market-data) | 13 |
| [Ask Yusri and reminders](#ask-yusri-and-reminders) | 5 |
| [AI model and AI server](#ai-model-and-ai-server) | 19 |
| [Household settings](#household-settings) | 8 |
| [Backups and exports](#backups-and-exports) | 12 |
| [Training data](#training-data) | 4 |
| [Connected features](#connected-features) | 3 |
| [Push notifications](#push-notifications) | 6 |
| [HTTPS](#https) | 3 |
| [Home extras and Home Assistant](#home-extras-and-home-assistant) | 9 |
| [About](#about) | 1 |
| [Home-screen app](#home-screen-app) | 4 |
| [Sync with the phones](#sync-with-the-phones) | 2 |

### Photo library and screensaver

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/photos` | admin | never | Admin-only photo metadata, albums, storage usage and limits. |
| POST | `/api/photos` | admin | never | Upload one photograph, normalize it without metadata, and deduplicate it atomically. |
| GET | `/api/photos/slideshow` | signed in | never | Featured photos in manual order, available only to signed-in adults. |
| PUT | `/api/photos/selection` | admin | never | Feature selected photos or add/remove them from an album in one transaction. |
| DELETE | `/api/photos/selection` | admin | never | Delete selected photographs and their album memberships atomically. |
| PUT | `/api/photos/order` | admin | never | Reorder photos within their existing slots, preserving omitted photos and concurrent additions. |
| GET | `/api/photos/{pid}/image` | signed in | never | Protected JPEG bytes, never cached by the browser or service worker. |
| POST | `/api/photo-albums` | admin | never | Create a photo album without moving or duplicating image bytes. |
| PUT | `/api/photo-albums/{aid}` | admin | never | Rename an album without changing its photos. |
| DELETE | `/api/photo-albums/{aid}` | admin | never | Delete an album while keeping its photographs in the library. |

What they take:

- `POST /api/photos`: body `file` (file) as a form; answers 200.
- `PUT /api/photos/selection`: body [PhotoSelectionIn](#photoselectionin); answers 200.
- `DELETE /api/photos/selection`: body [PhotoOrderIn](#photoorderin); answers 200.
- `PUT /api/photos/order`: body [PhotoOrderIn](#photoorderin); answers 200.
- `GET /api/photos/{pid}/image`: query `thumbnail` (true/false, default `false`); answers 200.
- `POST /api/photo-albums`: body [AlbumIn](#albumin); answers 200.
- `PUT /api/photo-albums/{aid}`: body [AlbumIn](#albumin); answers 200.

### Core

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/version` | signed in | yes | The app's own files and a fingerprint of them. A phone keeps them and opens Yusri from its copy; when the fingerprint changes, it fetches them all again, together, so a page never mixes two versions. Also the kind of home and what this server can do (FN-08). |
| GET | `/api/changes` | signed in | yes | A number that grows with every saved change, so open pages know when to refresh. Asked by every open page, so it is also where a sign-in in a home without PINs is renewed. `ends_in`: the seconds until this sign-in ends by itself, so a page with something unsaved can ask in time. |
| GET | `/api/status` | anyone at home, no sign-in | yes | Whether the AI model is ready, this computer's home address, where receipts are read now, and the kind of home with what this server can do (FN-08). |

### Home

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/home-start` | signed in | yes | Everything Home draws, in one answer: the same routes it used to ask for one by one, each still behind its own permission. A piece a person may not see, or an extra that is off, comes back null. |

What they take:

- `GET /api/home-start`: query `person_id` (number, optional), `child` (true/false, default `false`), `language` (text, default `en`); answers 200.

### People

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/people` | anyone at home, no sign-in | yes | Everyone in the family, without removed profiles. Birth dates only for an admin (or a home with no PIN). |
| POST | `/api/people` | admin | never | Adds a person with a private full name and an app-wide nickname. A birth date creates the child's standard check-up schedule. |
| PUT | `/api/people/{pid}` | admin | never | Renames a person or changes their role. |
| DELETE | `/api/people/{pid}` | admin | never | The profile leaves the sign-in page and every list. What it saved stays. Its open tasks, coming appointments and routines go to the whole family, so nothing is left where nobody sees it. |
| PATCH | `/api/people/{pid}` | signed in | always | A person's own language, from the Look page. A signed-in device changes only its own person (P1). |

What they take:

- `POST /api/people`: body [PersonIn](#personin); answers 201.
- `PUT /api/people/{pid}`: body [PersonEdit](#personedit); answers 200.
- `DELETE /api/people/{pid}`: query `by` (number); answers 200.
- `PATCH /api/people/{pid}`: body [PersonIn](#personin); answers 200.

### Sign-in and PINs

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/session` | anyone at home, no sign-in | yes | Who this device is signed in as, if anyone, and whether choosing a person can need a PIN. |
| POST | `/api/session` | anyone at home, no sign-in | yes | Choosing who you are. A person with a PIN types it once per device; choosing yourself again on a device already signed in as you never asks. After 5 wrong tries everyone waits a minute; for the PIN that was tried each further 5 doubles the wait, up to an hour. |
| DELETE | `/api/session` | anyone at home, no sign-in | yes | Sign out on this device: the next person chooses themselves again, and nothing more is sent to it. |
| POST | `/api/session/elsewhere` | anyone at home, no sign-in | yes | Signs you out on every other device; this one stays signed in and keeps its reminders. |
| POST | `/api/people/{pid}/sign-out` | admin | never | An admin signs a person out on every device (their own sign-in on this device stays). |
| PUT | `/api/people/{pid}/pin` | signed in | never | A grown-up sets or removes their own PIN; an admin may remove anyone's, for a forgotten one. Other devices signed in as that person sign in again and stop their reminders; this one stays signed in, for as long as it was. |
| PUT | `/api/people/{pid}/may` | admin | never | An admin chooses page access for a child or standard adult profile. |
| PUT | `/api/people/{pid}/may-see` | admin | never | An admin chooses whose data this account may see, by tapping the people on its access card. |
| POST | `/api/device/trust` | admin | never | A parent trusts this device: profiles without a PIN, such as the children's, may be chosen on it. |
| DELETE | `/api/device/trust` | admin | never | This device is no longer trusted: children can't be chosen on it any more once anyone has a PIN. |
| PUT | `/api/people/{pid}/look` | signed in | always | A person's sign-in look or routine art color set, chosen by that person or an adult. |
| GET | `/api/people/{pid}/prefs` | signed in | yes | The person's own settings (look, Home cards, tabs, sort orders), the same on every device they sign in on. |
| PUT | `/api/people/{pid}/prefs` | signed in | always | Saves some of the person's own settings; a null value removes one. |

What they take:

- `POST /api/session`: body [SessionIn](#sessionin); answers 200.
- `POST /api/session/elsewhere`: body `body` ([SignOutIn](#signoutin) or null) as a form; answers 200.
- `POST /api/people/{pid}/sign-out`: body [SignOutByIn](#signoutbyin); answers 200.
- `PUT /api/people/{pid}/pin`: body [PinSetIn](#pinsetin); answers 200.
- `PUT /api/people/{pid}/may`: body [MayIn](#mayin); answers 200.
- `PUT /api/people/{pid}/may-see`: body [MaySeeIn](#mayseein); answers 200.
- `POST /api/device/trust`: body [TrustIn](#trustin); answers 200.
- `DELETE /api/device/trust`: query `by` (number); answers 200.
- `PUT /api/people/{pid}/look`: body [LookIn](#lookin); answers 200.
- `PUT /api/people/{pid}/prefs`: body [PrefsIn](#prefsin); answers 200.

### Receipts and adding products

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/scan/status` | signed in | scan ≥ on | The line of AI jobs (Q3): whether the AI is busy, how many wait, how many are ahead of this page's job, and which computer reads. Receipts, booklets, bin calendars and plans all stand in the same line. |
| GET | `/api/scan/result` | signed in | scan ≥ on | Where a scan is: waiting or reading (with how many jobs are ahead), done with its draft, failed, or unknown. |
| POST | `/api/scan` | signed in | scan ≥ on | Photo in, draft out. The photo isn't written anywhere and is gone when this returns. The reading goes on even if the phone drops the connection (its screen went off): it has its own database connection and saves the draft, which the page then fetches from /api/scan/result. |
| POST | `/api/scan/translate` | signed in | scan ≥ on | One receipt line's name in the other language, while a person checks the receipt and types in one of its two boxes: a saved name first, else the AI. Nothing is stored here: the box only suggests until the receipt is saved. |
| GET | `/api/drafts` | signed in | yes | Receipts read but not yet confirmed. A child sees them only when a parent lets them scan (they hold prices). |
| DELETE | `/api/drafts/{did}` | signed in | scan ≥ on | Throws away a receipt read but not confirmed. |
| POST | `/api/drafts/{did}/confirm` | signed in | scan ≥ on | The one place a receipt becomes data: a purchase row per line and a stock event per stocked line. |
| POST | `/api/receipts` | signed in | scan ≥ on | A receipt the phone read itself, saved in one step like a confirmed draft (FN-07). Sent again with the same `uuid`, it saves nothing new and answers the first receipt's id with `again: true`. A currency that isn't the home's answers 422 `other_currency`: its amounts would be saved as the home's money. |
| GET | `/api/stores` | signed in | never | Each store and address from saved receipts, most used first, so the review screen can offer them. |
| GET | `/api/receipts` | signed in | never | Saved receipts, newest first. |
| GET | `/api/receipts/{rid}` | signed in | never | One saved receipt with its lines. |
| GET | `/api/purchases` | signed in | never | Everything bought, newest first: receipt lines and stock with no receipt, with the expiry date in force. The newest 2,000 lines; with `offset` all the lines after so many. What they add up to is in `/api/purchases/totals`. |
| GET | `/api/purchases/totals` | signed in | never | How many purchases there are and what they cost, and every month, store, category and person among them, for a list that shows only the newest. |
| PUT | `/api/additions/{aid}` | signed in | never | As with a receipt: the old row stays, marked as replaced, and the corrected one keeps its original date. |
| DELETE | `/api/additions/{aid}` | signed in | never | Takes back a product added by hand. |
| PUT | `/api/receipts/{rid}` | signed in | never | History isn't rewritten: the saved receipt is marked as replaced, its stock is reversed, and the corrected one is saved in its place. All of it happens, or none of it. |
| DELETE | `/api/receipts/{rid}` | signed in | never | For a receipt scanned twice or by mistake. Nothing is erased: it leaves every total and its stock is reversed. |

What they take:

- `GET /api/scan/status`: query `job` (text, optional); answers 200.
- `GET /api/scan/result`: query `job` (text); answers 200.
- `POST /api/scan`: body `file` (file), `person_id` (number or null), `language` (text or null) as a form; answers 200.
- `POST /api/scan/translate`: body [LineTranslateIn](#linetranslatein); answers 200.
- `POST /api/drafts/{did}/confirm`: body [ConfirmIn](#confirmin); answers 201.
- `POST /api/receipts`: body [ReceiptIn](#receiptin); answers 201.
- `GET /api/purchases`: query `offset` (number, default `0`); answers 200.
- `PUT /api/additions/{aid}`: body [AdditionIn](#additionin); answers 200.
- `DELETE /api/additions/{aid}`: query `person_id` (number, optional); answers 200.
- `PUT /api/receipts/{rid}`: body [ConfirmIn](#confirmin); answers 200.
- `DELETE /api/receipts/{rid}`: query `person_id` (number, optional); answers 200.

### Stock

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| POST | `/api/barcode/read` | signed in | stock ≥ change | A photo of a barcode in, its number out. The photo isn't stored. |
| GET | `/api/lookup` | signed in | stock ≥ see | What we already know about a product, a price estimate if there's no price, and its prices in imported market lists. |
| GET | `/api/products/similar` | signed in | products ≥ see | Saved products with nearly this name, so a new one isn't a second copy of an old one. |
| POST | `/api/additions` | signed in | stock ≥ change | Stock with no receipt. A missing price stays missing, or gets a labelled estimate. |
| GET | `/api/stock` | signed in | stock ≥ see | Everything in stock, with amounts, expiry dates and categories. |
| GET | `/api/products` | signed in | products ≥ see | Every product, including what's used up, so its details can be corrected. |
| POST | `/api/stock/{pid}` | signed in | stock ≥ change | Used, thrown away or corrected: always a new event, never an edit, so consumption can be charted. |
| PATCH | `/api/stock/{pid}` | signed in | stock ≥ change | Past receipts and events stay as they are: a changed amount is a new event, and a changed date sits beside the lot. |
| GET | `/api/quality` | admin | never | The health of the pipeline: how well the model does, and what in the data needs a look. |

What they take:

- `POST /api/barcode/read`: body `file` (file) as a form; answers 200.
- `GET /api/lookup`: query `barcode` (text, optional), `name` (text, optional), `category` (text, default `other`), `quantity` (number, default `1`), `pack_amount` (number, optional), `pack_unit` (text, optional); answers 200.
- `GET /api/products/similar`: query `name` (text, optional); answers 200.
- `POST /api/additions`: body [AdditionIn](#additionin); answers 201.
- `POST /api/stock/{pid}`: body [ChangeIn](#changein); answers 201.
- `PATCH /api/stock/{pid}`: body [StockEdit](#stockedit); answers 200.

### Shopping list and deposit

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/shopping` | signed in | shopping ≥ see | The shopping list. |
| POST | `/api/shopping` | signed in | shopping ≥ add | Adds a product or a typed line to the shopping list. |
| POST | `/api/shopping/generate` | signed in | shopping ≥ all | The one button. Instant, with no AI: the calculation adds what's needed until the next trip. |
| POST | `/api/products/{pid}/buying` | signed in | products ≥ change | The answer to "will you need this again?". Always keep puts it on the list straight away, if it's needed. |
| PATCH | `/api/shopping/{sid}` | signed in | shopping ≥ tick | Ticks a list line or changes its amount, name or note. |
| DELETE | `/api/shopping/{sid}` | signed in | shopping ≥ all | Off the list for now. An Always keep product comes back the next time the list is made, if it's still needed. |
| POST | `/api/shopping/{sid}/restore` | signed in | shopping ≥ all | A line taken off by mistake comes back as it was. If the same thing was added again meanwhile, the two become one. |
| POST | `/api/shopping/{sid}/never` | signed in | shopping ≥ all | "I won't need this again": it leaves the list and isn't suggested any more, until someone says otherwise. |
| POST | `/api/shopping/to-stock` | signed in | shopping ≥ all | No receipt: ticked items go into stock, with a labelled estimate where one is possible. A medicine needs its expiry date, so it stays ticked for someone to add properly. |
| GET | `/api/settings/deposit` | signed in | never | The bottle-deposit words and whether deposit counts as spending. |
| PUT | `/api/settings/deposit` | admin | never | Changes the bottle-deposit settings. |
| GET | `/api/settings/shopping` | signed in | shopping ≥ see | How the shopping list is made: days ahead, buffer and method. |
| PUT | `/api/settings/shopping` | admin | never | Changes how the shopping list is made. |

What they take:

- `POST /api/shopping`: body [ShoppingIn](#shoppingin); answers 201.
- `POST /api/shopping/generate`: body `body` ([ToStock](#tostock) or null) as a form; answers 201.
- `POST /api/products/{pid}/buying`: body [BuyingIn](#buyingin); answers 200.
- `PATCH /api/shopping/{sid}`: body [ShoppingChange](#shoppingchange); answers 200.
- `POST /api/shopping/to-stock`: body [ToStock](#tostock); answers 200.
- `PUT /api/settings/deposit`: body [DepositIn](#depositin); answers 200.
- `PUT /api/settings/shopping`: body [ShoppingDay](#shoppingday); answers 200.

### Stock translation

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/names` | signed in | yes | Every product name in English and German, to show each page in the reader's language. |
| PUT | `/api/names/printed` | signed in | names ≥ change | Correct a receipt text on Stock translation: the lines keep what was read, the page shows the correction, and either spelling matches the product. |
| GET | `/api/names/links` | signed in | names ≥ see | For the Stock translation page: whether each name is used, the products it reaches and how they were printed on receipts. |
| POST | `/api/names/{nid}/suggest` | signed in | names ≥ change | A suggestion for one name, asked for with its translate button. First a near twin among the saved names ("Zwieblen" beside "Zwiebeln"), else the AI. Turned-down suggestions are sent back each time and avoided; nothing is stored, so a person can ask again as often as they like. Nothing changes until they take one. |
| POST | `/api/names/fill` | signed in | names ≥ change | The page calls this after saving, so saving is never held up by the AI. |
| PUT | `/api/names/{nid}` | signed in | names ≥ change | Corrects a product's English or German name. |
| DELETE | `/api/names/{nid}` | signed in | names ≥ change | Only the translation goes. A name still in use is translated again the next time names are filled in. |
| POST | `/api/categories/suggest` | signed in | names ≥ change | A suggestion for one family-made category, asked for with its translate button. Same as for a product name: turned-down wordings are sent back each time and avoided, and nothing changes until a person takes one. |
| POST | `/api/categories/fill` | signed in | names ≥ change | Fills in the categories nothing has translated yet. The page calls this after saving, as for names. |
| PUT | `/api/categories` | signed in | names ≥ change | Corrects what a family-made category reads in English or German. The stored word stays as it is. |

What they take:

- `PUT /api/names/printed`: body [TextFixIn](#textfixin); answers 200.
- `POST /api/names/{nid}/suggest`: body [SuggestIn](#suggestin); answers 200.
- `PUT /api/names/{nid}`: body [NameIn](#namein); answers 200.
- `POST /api/categories/suggest`: body [CategorySuggestIn](#categorysuggestin); answers 200.
- `PUT /api/categories`: body [CategoryNameIn](#categorynamein); answers 200.

### Calendar and tasks

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/next-up` | signed in | calendar ≥ see | The next permitted timed event in the household timezone, with owners; signed-in calendar readers only. |
| GET | `/api/agenda` | signed in | calendar ≥ see | Events, tasks and ticks between two dates (at most 62 days), for everyone or one person, plus overdue and undated tasks. A repeating task's later dates carry `later`. |
| GET | `/api/agenda/search` | signed in | calendar ≥ see | Events and tasks whose title, place, note or person holds every typed word, from any date. A family member's name also finds what is for the whole family. |
| POST | `/api/events` | signed in | calendar ≥ add | Adds an event: a title and a date, with optional times, place, repeat, people, priority and phone alert. |
| PUT | `/api/events/{eid}` | signed in | calendar ≥ all | Changes an event; for a repeating one, every date of the series. |
| DELETE | `/api/events/{eid}` | signed in | calendar ≥ all | Removes an event, with every date of its series. |
| POST | `/api/tasks` | signed in | calendar ≥ add | Adds a task, with or without a due date. A repeating task needs one. |
| PUT | `/api/tasks/{tid}` | signed in | calendar ≥ all | Changes an open task. |
| GET | `/api/tasks/{tid}` | signed in | calendar ≥ see | One task, for the Open in Yusri link in a phone's calendar entry (D2): it opens to be ticked off with one tap. |
| POST | `/api/tasks/{tid}/done` | signed in | calendar ≥ tick | Ticks a task done. A repeating task moves to its next date. |
| POST | `/api/tasks/{tid}/undo` | signed in | calendar ≥ tick | Takes back the last tick of a task, ticked by mistake: it is open again on the day it was due. |
| DELETE | `/api/tasks/{tid}` | signed in | calendar ≥ all | Removes a task, and a repeating task's whole series. |
| POST | `/api/tasks/{tid}/booked` | signed in | calendar ≥ tick | Yusri can't phone the dentist. Once a person has booked, the task becomes the appointment. |
| GET | `/api/calendar.ics` | admin | never | The whole calendar as an .ics file to download. |
| POST | `/api/calendar/import` | signed in | never | The one-step import of a calendar file, kept for a page opened before the update. The page now sends every calendar file through Import a plan (routes/imports.py), where each entry is seen before it is saved. |
| GET | `/api/today` | signed in | yes | The first screen: what's on today and tomorrow, and what's overdue. |
| GET | `/api/home` | signed in | yes | Home's cards for today, counted by code: the next bin collection after today, and what is running out. |

What they take:

- `GET /api/next-up`: query `person_id` (number, optional); answers 200.
- `GET /api/agenda`: query `first` (text), `last` (text), `person_id` (number, optional), `source_id` (number, optional); answers 200.
- `GET /api/agenda/search`: query `q` (text, optional), `person_id` (number, optional); answers 200.
- `POST /api/events`: body [EventIn](#eventin); answers 201.
- `PUT /api/events/{eid}`: body [EventIn](#eventin); answers 200.
- `POST /api/tasks`: body [TaskIn](#taskin); answers 201.
- `PUT /api/tasks/{tid}`: body [TaskIn](#taskin); answers 200.
- `POST /api/tasks/{tid}/done`: body [DoneIn](#donein); answers 200.
- `POST /api/tasks/{tid}/undo`: body [DoneIn](#donein); answers 200.
- `POST /api/tasks/{tid}/booked`: body [BookedIn](#bookedin); answers 201.
- `POST /api/calendar/import`: body `file` (file), `person_id` (number or null) as a form; answers 200.
- `GET /api/today`: query `person_id` (number, optional); answers 200.

### Calendar links

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/feeds` | signed in | calendar ≥ see | The calendar links made for the phones. |
| POST | `/api/feeds` | signed in | calendar ≥ see | Makes a calendar link for one person's phone. The link and its QR code come back only here. |
| DELETE | `/api/feeds/{fid}` | signed in | calendar ≥ see | Stops a calendar link at once. |
| POST | `/api/feeds/{fid}/renew` | signed in | calendar ≥ see | Issues a fresh link for a person who needs one again - a second phone, or a lost link. The old one stops working at once, and the new link and its QR code come back only here. |
| GET | `/cal/{token}.ics` | anyone at home | yes | What the phone's calendar app reads, every hour or so. A link taken back answers 404. |

What they take:

- `POST /api/feeds`: body [FeedIn](#feedin); answers 201.
- `DELETE /api/feeds/{fid}`: query `by` (number); answers 200.
- `POST /api/feeds/{fid}/renew`: query `by` (number); answers 200.

### Importing plans

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/imports/sources` | signed in | calendar ≥ see | Plans imported before, with their people, to import again. |
| POST | `/api/imports/read` | signed in | never | Rows from the file or files, each with its preset choice, marked new, changed or same against the last import from the same source, and what the file no longer has. Entries that ended more than a month ago are left out, or more than a year ago with `past=year`. Nothing is saved here. |
| POST | `/api/imports/pages` | signed in | never | How many pages a PDF or photo has, and which have text, so the page can read them one by one and show "page 2 of 4". Nothing is kept. |
| POST | `/api/imports/page` | signed in | never | One page as rows. A page with text: code finds the dates and the AI turns the page into rows, each checked by code; without the AI, one row per date. A scanned page or a photo: the AI reads it, flagged as a photo. The year of a date without one comes from the whole document. |
| POST | `/api/imports/review` | signed in | never | The rows the page read from a document, rebuilt and checked, for the same review as a table or calendar. |
| POST | `/api/imports/save` | signed in | never | Everything the person chose, or nothing: one transaction. Each row becomes what was chosen for the person chosen, a changed row replaces what its earlier version became, and removed rows take their entries along. |

What they take:

- `POST /api/imports/read`: body `file` (file), `source` (text), `past` (text) as a form; answers 200.
- `POST /api/imports/pages`: body `file` (file) as a form; answers 200.
- `POST /api/imports/page`: body `file` (file), `page` (number), `ai` (true/false) as a form; answers 200.
- `POST /api/imports/review`: body [ImportReviewIn](#importreviewin); answers 200.
- `POST /api/imports/save`: body [ImportSaveIn](#importsavein); answers 201.

### Routines

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/export/routines.json` | admin | never | Every routine and its ticks as a JSON file to keep or restore. |
| GET | `/api/export/routines.csv` | admin | never | The routines' ticks as a CSV file, one row per time and day. |
| POST | `/api/import/routines` | signed in | never | Restores a saved file into this app. It only adds, so a wrong file can't remove anything. |
| GET | `/api/routines/family` | signed in | routines ≥ see | Family routines: kept once with their picture, ready to add to anyone. |
| POST | `/api/routines/family` | signed in | routines ≥ all | Adds a family routine. Its picture is sent next, on its own. |
| POST | `/api/routines/family/{fid}/icon` | signed in | routines ≥ all | The family routine's PNG, kept once for everyone who has the routine. |
| GET | `/api/routines/family/{fid}/icon` | signed in | routines ≥ see | Serves a family routine's picture. |
| PATCH | `/api/routines/family/{fid}` | signed in | routines ≥ all | Changes a family routine's name and stars for everyone who has it; their days, times and order stay. |
| DELETE | `/api/routines/family/{fid}` | signed in | routines ≥ all | Takes it off the family list. Routines already added from it keep their name, stars and picture. |
| GET | `/api/routines` | signed in | routines ≥ see | Each routine with its progress for one month. |
| GET | `/api/routines/today` | signed in | yes | Today's routines with the status of each time. |
| GET | `/api/routines/on/{day}` | signed in | routines ≥ see | What's planned for one date, with the status of each time. |
| POST | `/api/routines` | signed in | routines ≥ all | Adds a routine: a name, weekdays, times and an optional start and end. |
| POST | `/api/routines/order` | signed in | routines ≥ all | Saves the order of one person's routines, the same on every device and on Home. |
| PUT | `/api/routines/{rid}` | signed in | routines ≥ all | Changes a routine. What was ticked stays. |
| POST | `/api/routines/{rid}/icon` | signed in | routines ≥ all | Add or replace a small PNG for a custom routine; packaged everyday artwork cannot be changed. |
| DELETE | `/api/routines/{rid}/icon` | signed in | routines ≥ all | Remove a custom routine image and return it to its text or built-in illustration. |
| GET | `/api/routines/{rid}/icon` | signed in | routines ≥ see | Serve one custom routine PNG to people allowed to see that routine. |
| DELETE | `/api/routines/{rid}` | signed in | routines ≥ all | It stops being planned. What was ticked stays in the record. |
| PUT | `/api/routines/{rid}/days/{day}` | signed in | routines ≥ tick | A person's word that it happened. A day that hasn't come yet can't be ticked. |
| GET | `/api/stars` | signed in | routines ≥ see | Each child's stars and next reward; a child gets only their own card. |
| GET | `/api/stars/{pid}` | signed in | routines ≥ see | One child's stars, rewards (each with whether it's reached) and what earned and spent them. |
| POST | `/api/stars/{pid}/rewards` | signed in | never | A reward for a child, set by a grown-up. |
| PATCH | `/api/rewards/{wid}` | signed in | never | Changes a reward's name, stars or celebration. Rewards already given keep their name and stars in the history. |
| DELETE | `/api/rewards/{wid}` | signed in | never | A reward no longer offered. What it was given for stays in the history. |
| POST | `/api/rewards/{wid}/redeem` | signed in | never | A grown-up's word that the reward was given: its stars come off. Refused without enough stars. |

What they take:

- `POST /api/import/routines`: body `file` (file) as a form; answers 200.
- `POST /api/routines/family`: body [FamilyRoutineIn](#familyroutinein); answers 201.
- `POST /api/routines/family/{fid}/icon`: body `file` (file) as a form; answers 200.
- `PATCH /api/routines/family/{fid}`: body [FamilyRoutineEditIn](#familyroutineeditin); answers 200.
- `GET /api/routines`: query `month` (text, optional), `person_id` (number, optional); answers 200.
- `GET /api/routines/today`: query `person_id` (number, optional); answers 200.
- `GET /api/routines/on/{day}`: query `person_id` (number, optional); answers 200.
- `POST /api/routines`: body [RoutineIn](#routinein); answers 201.
- `POST /api/routines/order`: body [RoutineOrderIn](#routineorderin); answers 200.
- `PUT /api/routines/{rid}`: body [RoutineIn](#routinein); answers 200.
- `POST /api/routines/{rid}/icon`: body `file` (file) as a form; answers 200.
- `PUT /api/routines/{rid}/days/{day}`: body [RoutineDay](#routineday); answers 200.
- `POST /api/stars/{pid}/rewards`: body [RewardIn](#rewardin); answers 201.
- `PATCH /api/rewards/{wid}`: body [RewardEditIn](#rewardeditin); answers 200.
- `POST /api/rewards/{wid}/redeem`: query `person_id` (number, optional); answers 201.

### Children

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/kids` | signed in | never | Each child with what is to book or due, what was missed and the next line. |
| POST | `/api/kids` | signed in | never | Adds a child by name and birth date. The lists chosen are filled in from the home country's schedule (household/checkups/), and stay empty in a country Yusri has no schedule for. |
| GET | `/api/kids/{pid}` | signed in | never | One child with every check-up, dentist and vaccination line and its status. |
| PUT | `/api/kids/{pid}` | signed in | never | A new birth date moves every line counted from it, and their reminders. Kinds not there yet are added. |
| GET | `/api/kids/{pid}/erase` | admin | never | What Delete child completely would remove, counted for the confirm screen. Admin only (pin.ADMIN). |
| POST | `/api/kids/{pid}/erase` | admin | never | The child and everything theirs alone, for good (household/erase.py). The admin types the child's name. |
| DELETE | `/api/kids/{pid}` | signed in | never | The person stays; only the child's list goes, with its open reminders. What was done stays in the log. |
| POST | `/api/kids/{pid}/items` | signed in | never | Adds a line to a child's list: a check-up, dentist check, vaccination or own activity. |
| PUT | `/api/kids/items/{iid}` | signed in | never | Changes a line on a child's list. |
| DELETE | `/api/kids/items/{iid}` | signed in | never | Removes a line from a child's list. |
| POST | `/api/kids/items/{iid}/done` | signed in | never | Saves or corrects a line's done date; a repeating line opens again. |
| GET | `/api/kids/read/result` | signed in | never | Where a booklet reading is: reading (with how many jobs are ahead), done with the page, failed, or gone. A done page is handed out once and then forgotten. |
| POST | `/api/kids/read` | signed in | never | A booklet page in, what it says out: the child, the birth date, windows, done check-ups and vaccinations. The photo isn't written anywhere and is gone when the reading ends. Nothing is saved here. The reading goes on if the phone drops the connection; the page then fetches it from /api/kids/read/result. |
| POST | `/api/kids/{pid}/match` | signed in | never | What a read page would change for this child. Only proposals: a person confirms each one. |
| POST | `/api/kids/items/{iid}/skip` | signed in | never | Sets a line as not planned (it stays, with a note, and has no reminder), or plans it again. |
| POST | `/api/kids/items/{iid}/erase` | signed in | never | Deletes a removed line for good, with its done dates. Only a line already removed: one on the list is removed first, so nothing goes by one tap. |
| POST | `/api/kids/items/{iid}/restore` | signed in | never | Brings a removed line back to its child's list, with its dates, and its reminder if it's still to book. |
| POST | `/api/kids/{pid}/restore` | signed in | never | Brings a standard line back to a child's list, for a date read from a booklet: a removed line returns, a line of a list not chosen is added. |
| POST | `/api/kids/items/{iid}/window` | signed in | never | The doctor's own dates for a line, such as those printed on the booklet's label. |
| GET | `/api/settings/kids` | signed in | never | How many days before a check-up's window the reminder comes, and whether Yusri has a check-up schedule for the home's country (without one a child's lists start empty). |
| PUT | `/api/settings/kids` | signed in | never | Changes how many days before a check-up's window the reminder comes. |

What they take:

- `GET /api/kids`: query `language` (text, default `de`); answers 200.
- `POST /api/kids`: body [ChildIn](#childin); answers 201.
- `GET /api/kids/{pid}`: query `language` (text, default `de`); answers 200.
- `PUT /api/kids/{pid}`: body [ChildIn](#childin); answers 200.
- `POST /api/kids/{pid}/erase`: body [EraseIn](#erasein); answers 200.
- `POST /api/kids/{pid}/items`: body [ChildCheckIn](#childcheckin); answers 201.
- `PUT /api/kids/items/{iid}`: body [ChildCheckIn](#childcheckin); answers 200.
- `DELETE /api/kids/items/{iid}`: query `language` (text, default `de`); answers 200.
- `POST /api/kids/items/{iid}/done`: query `language` (text, default `de`); body [ChildDoneIn](#childdonein); answers 200.
- `GET /api/kids/read/result`: query `job` (text); answers 200.
- `POST /api/kids/read`: body `file` (file) as a form; answers 200.
- `POST /api/kids/{pid}/match`: body [PageIn](#pagein); answers 200.
- `POST /api/kids/items/{iid}/skip`: query `language` (text, default `de`); body [SkipIn](#skipin); answers 200.
- `POST /api/kids/items/{iid}/restore`: query `language` (text, default `de`); answers 200.
- `POST /api/kids/{pid}/restore`: query `language` (text, default `de`); body [RestoreIn](#restorein); answers 200.
- `POST /api/kids/items/{iid}/window`: query `language` (text, default `de`); body [WindowIn](#windowin); answers 200.
- `PUT /api/settings/kids`: query `language` (text, default `de`); body `body` (object) as a form; answers 200.

### Bins

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/waste` | signed in | bins ≥ see | The bin settings and the collection dates to come (all=true: past ones too). |
| PUT | `/api/settings/waste` | signed in | bins ≥ change | The bin settings and the collection dates to come. |
| POST | `/api/waste/read` | signed in | bins ≥ change | A calendar in, one row per bin and day out. A PDF drawn like ALBA's is read by code, exactly; a photo, or a PDF code can't follow, by the local model. Nothing is saved here, and the file isn't kept. |
| POST | `/api/waste/check` | signed in | bins ≥ change | The model looks over a calendar PDF code has read, one month at a time. It only adds notes: code's rows stay ticked, a day only the model saw is offered unticked. |
| POST | `/api/waste/pickups` | signed in | bins ≥ change | Saves collection dates, typed or read from a bin calendar. |
| PUT | `/api/waste/pickups/{pid}` | signed in | bins ≥ change | A moved day leaves its old reminder, unless another bin still needs it. |
| DELETE | `/api/waste/pickups/{pid}` | signed in | bins ≥ change | Removes one collection date and its reminder. |

What they take:

- `GET /api/waste`: query `all` (true/false, default `false`); answers 200.
- `PUT /api/settings/waste`: query `language` (text, default `de`); body [WasteSettingsIn](#wastesettingsin); answers 200.
- `POST /api/waste/read`: body `file` (file) as a form; answers 200.
- `POST /api/waste/check`: body `file` (file) as a form; answers 200.
- `POST /api/waste/pickups`: body [PickupsIn](#pickupsin); answers 201.
- `PUT /api/waste/pickups/{pid}`: query `language` (text, default `de`); body [PickupIn](#pickupin); answers 200.
- `DELETE /api/waste/pickups/{pid}`: query `language` (text, default `de`); answers 200.

### Contracts, papers and warranties

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/contracts` | signed in | never | Every contract, paper and warranty, with the last day to cancel worked out by code, and the totals. |
| GET | `/api/contracts/coming` | signed in | never | Home's card: last days to cancel within 30 days, and papers and warranties coming up. |
| GET | `/api/contracts/costs` | signed in | never | What contracts cost in a period, for Statistics: their own group, never part of receipt spending. |
| GET | `/api/contracts/year/{year}` | signed in | never | What each contract cost in one year, for the family's own papers. Sums only, no tax estimate. |
| GET | `/api/export/contracts.csv` | admin | never | Contracts, papers and warranties as a CSV file; with a year, what each contract cost in that year. |
| GET | `/api/contracts/{cid}` | signed in | never | One contract, paper or warranty, with its price history. |
| POST | `/api/contracts` | signed in | never | Adds a contract, paper or warranty. A contract's first price counts from its start (or today). |
| PUT | `/api/contracts/{cid}` | signed in | never | Changes what was typed. A changed price here corrects the price now in force; Price keeps a history instead. |
| POST | `/api/contracts/{cid}/prices` | signed in | never | A new price from a date (C3). Totals and Statistics use each price from its own date. |
| PUT | `/api/contracts/{cid}/cancelled` | signed in | never | Records what the family did to cancel (C4). On its end date the contract ends by itself and leaves the totals. |
| DELETE | `/api/contracts/{cid}/cancelled` | signed in | never | Takes a cancellation back: the contract runs again. |
| POST | `/api/contracts/{cid}/ended` | signed in | never | It has ended: it leaves the totals and Home. Its costs until today stay in Statistics. |
| DELETE | `/api/contracts/{cid}` | signed in | never | Removes it from every list, the totals and Statistics. |
| POST | `/api/contracts/read` | signed in | never | A contract page in, the fields it states out (C2). The file is read in memory and not kept. Code keeps a field only when its value stands in the page's text; a person checks everything before saving. |

What they take:

- `GET /api/contracts/costs`: query `first` (text), `last` (text); answers 200.
- `GET /api/export/contracts.csv`: query `year` (number, optional); answers 200.
- `POST /api/contracts`: body [ContractIn](#contractin); answers 201.
- `PUT /api/contracts/{cid}`: body [ContractIn](#contractin); answers 200.
- `POST /api/contracts/{cid}/prices`: body [ContractPriceIn](#contractpricein); answers 201.
- `PUT /api/contracts/{cid}/cancelled`: body [ContractCancelIn](#contractcancelin); answers 200.
- `POST /api/contracts/read`: body `file` (file) as a form; answers 200.

### Statistics

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/insights` | signed in | never | What stands out (ML7): price jumps, likely duplicate receipts and products often thrown away, by code. |
| POST | `/api/insights/dismiss` | signed in | never | Hides one 'what stands out' note. |
| GET | `/api/insights/shelf-life` | signed in | never | How long each product usually keeps, from its past best-before dates, for prefilling an expiry date. |
| GET | `/api/stats` | signed in | never | Statistics for a period: spending, use, waste, routines and tasks, counted by code, narrowed by the filter. |
| GET | `/api/analytics` | signed in | never | One flexible question: any measure, by any group, for any days, with any filters. No AI. |
| GET | `/api/analytics.csv` | admin | never | The statistics as a CSV file. |
| GET | `/api/stats/price/{product_id}` | signed in | never | One product's price over time, per kg, litre or piece where the pack is known. |
| GET | `/api/categories` | signed in | yes | The family's own product categories, each in English and German, to show every list in the reader's language. |

What they take:

- `POST /api/insights/dismiss`: body [DismissIn](#dismissin); answers 200.
- `GET /api/stats`: query `months` (number, default `0`), `first` (text, optional), `last` (text, optional), `store` (text, optional), `category` (text, optional), `person` (text, optional); answers 200.
- `GET /api/analytics`: query `last` (text), `first` (text, optional), `measure` (text, default `spent`), `by` (text, default `category`), `store` (text, optional), `category` (text, optional), `person` (text, optional); answers 200.
- `GET /api/analytics.csv`: query `last` (text), `first` (text, optional), `measure` (text, default `spent`), `by` (text, default `category`), `store` (text, optional), `category` (text, optional), `person` (text, optional); answers 200.

### Market data

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/market` | signed in | never | Market data the family imported: files, counts and matches. |
| POST | `/api/market/preview` | signed in | never | Reads a file and says what an import would do. Saves nothing but the sent file itself, until it's imported. |
| POST | `/api/market/import` | admin | never | Imports a market data file the family brought, as planned in the preview. |
| POST | `/api/market/imports/{import_id}/undo` | admin | never | Takes back one market data import: the newest exactly, an older one by removing what only it brought. Market data only. |
| GET | `/api/market/entries` | signed in | never | Stored market entries: a search by name, brand or barcode, and one filter. |
| GET | `/api/market/entry` | signed in | never | One market entry, with its prices. |
| PUT | `/api/market/entry` | admin | never | An admin corrects a market entry by hand. What they typed stays: no import changes it. |
| GET | `/api/market/compare` | signed in | never | Compares a product's price with the imported market prices: the price check, with the family's full price history. |
| GET | `/api/market/scan` | signed in | never | Scan to confirm: which entry of the price list a scanned barcode is. Saves nothing; the answer goes to /api/market/matches. |
| GET | `/api/market/check` | signed in | never | Price check: every bought product the market data knows, grouped and ranked by what could be saved a year. |
| PUT | `/api/market/pack/{product_id}` | signed in | never | A grown-up says what one pack of a bought product holds. It's kept on the product, so Price check can compare the purchases that had no size; the receipts themselves stay as they are. `key`: the size was taken over from that market entry after "same" and goes again when that answer does. |
| POST | `/api/market/matches` | signed in | never | A person's own answer: this market entry is our product, or it isn't. Kept for good. With the `barcode` that was scanned to confirm it, the two are identical; a barcode that isn't the entry's answers 422 `barcode_differs`. |
| DELETE | `/api/market/matches` | signed in | never | Takes such an answer back, so Price check asks again. A pack size taken over with it goes too, unless somebody has changed it since; `pack` says so for an app that did not name the entry when it took the size over. |

What they take:

- `POST /api/market/preview`: body `file` (file), `source` (text), `name` (text), `options` (text), `modified` (text) as a form; answers 200.
- `POST /api/market/import`: body [MarketImportIn](#marketimportin); answers 201.
- `GET /api/market/entries`: query `q` (text, optional), `show` (text, default `all`); answers 200.
- `GET /api/market/entry`: query `key` (text); answers 200.
- `PUT /api/market/entry`: body [MarketEntryEdit](#marketentryedit); answers 200.
- `GET /api/market/compare`: query `product_id` (number); answers 200.
- `GET /api/market/scan`: query `product_id` (number), `barcode` (text); answers 200.
- `PUT /api/market/pack/{product_id}`: body [PackSizeIn](#packsizein); answers 200.
- `POST /api/market/matches`: body [MarketMatchIn](#marketmatchin); answers 201.
- `DELETE /api/market/matches`: query `product_id` (number), `key` (text), `pack` (true/false, default `false`); answers 200.

### Ask Yusri and reminders

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| POST | `/api/ask` | signed in | ask ≥ on | Ask Yusri: a typed request is answered from the family's data, or turned into a form to confirm. The AI only reads and classifies. |
| POST | `/api/ask/line` | signed in | ask ≥ on | Whether the line to call the emergency number belongs to a question, at once and without the AI: the page shows it when the answer takes long. The sentence comes in the body, never in an address, and is neither kept nor logged. |
| POST | `/api/ask/confirm` | signed in | ask ≥ on | Goes through the same checks as the screens, so a request can't do what a screen can't. |
| GET | `/api/reminders` | signed in | yes | The reminders under Needs attention on Home: expiring products and others. |
| POST | `/api/reminders` | signed in | never | Acts on a reminder: used, thrown away, later or dismissed. |

What they take:

- `POST /api/ask`: body [AskIn](#askin); answers 200.
- `POST /api/ask/line`: body [AskIn](#askin); answers 200.
- `POST /api/ask/confirm`: body [AskConfirmIn](#askconfirmin); answers 201.
- `POST /api/reminders`: body [ReminderIn](#reminderin); answers 201.

### AI model and AI server

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/models` | admin | never | The AI models on this computer and in the catalogue, with memory, speed and the one that suits it. |
| PUT | `/api/models/settings` | admin | never | The memory kept free for the rest of the computer, and how long a model stays loaded after its last answer. |
| POST | `/api/models/install` | admin | never | Downloads an AI model through Ollama. |
| POST | `/api/models/use` | admin | never | Chooses the AI model Yusri uses. |
| POST | `/api/models/free` | admin | never | Unloads the AI model from memory now. |
| DELETE | `/api/models/{model_id:path}` | admin | never | Deletes an AI model from this computer. |
| POST | `/api/models/test` | admin | never | A short self-test on made-up receipts (AI3): lines right and seconds per receipt, here or on the AI server. Never the family's photos. Kept per model and computer; a family scan waits only for one receipt. |
| GET | `/api/models/test` | admin | never | How far a model's self-test on made-up receipts has come, and its result. |
| GET | `/api/reading` | admin | never | What the AI is reading right now, if anything. |
| PUT | `/api/reading` | admin | never | An admin keeps the preparing steps the benchmark showed help (ML5), and reading a doubtful receipt twice. |
| GET | `/api/learn` | admin | never | Yusri's own small models (ML1, ML2): whether each is on, and how they did on the family's own history (the newest 20% of receipt lines, learned from the rest) against today's matching. |
| PUT | `/api/learn` | admin | never | Switches the small models learned from the family's data on or off. |
| GET | `/api/ai-place` | admin | never | Where the AI runs: this computer or another computer in the home. |
| PUT | `/api/ai-place` | admin | never | This computer, or the AI server (saved only once it answers). |
| GET | `/api/ai-server/steps` | admin | never | How to make another computer an AI server: one line that fetches the setup script from Yusri, with this computer's address filled in, and the steps by hand. Yusri never installs anything on another computer (AI4). |
| GET | `/api/ai-server/script.sh` | anyone at home, no sign-in | yes | The setup script for an AI server on macOS or Linux, filled in for this home. |
| GET | `/api/ai-server/script.ps1` | anyone at home, no sign-in | yes | The setup script for an AI server on Windows, filled in for this home. |
| POST | `/api/ai-server/find` | admin | never | Find AI servers: one short knock on Ollama's port at every address in this computer's home network, only when an admin taps it. Only home addresses are tried; nothing is sent but the knock. The answer says which network was searched and whether that was the whole of it, because a home network can be wider than Yusri can knock on and "nothing answered" would otherwise be a claim about addresses nobody looked at. |
| POST | `/api/ai-place/check` | admin | never | The Check button: reachability, Ollama version, models, images, and a 10-second speed test. With an address, it also saves it once it answers. |

What they take:

- `GET /api/models`: query `where` (text, default `here`); answers 200.
- `PUT /api/models/settings`: body [ModelSettingsIn](#modelsettingsin); answers 200.
- `POST /api/models/install`: body [ModelIn](#modelin); answers 200.
- `POST /api/models/use`: body [ModelIn](#modelin); answers 200.
- `POST /api/models/free`: body [ModelIn](#modelin); answers 200.
- `DELETE /api/models/{model_id:path}`: query `force` (true/false, default `false`), `where` (text, default `here`); answers 200.
- `POST /api/models/test`: body [ModelIn](#modelin); answers 202.
- `PUT /api/reading`: body [ReadingIn](#readingin); answers 200.
- `PUT /api/learn`: body [LearnIn](#learnin); answers 200.
- `PUT /api/ai-place`: body [PlaceIn](#placein); answers 200.
- `GET /api/ai-server/steps`: query `system` (text), `language` (text, default `en`); answers 200.
- `POST /api/ai-server/find`: body [ByIn](#byin); answers 200.
- `POST /api/ai-place/check`: body `body` ([PlaceCheckIn](#placecheckin) or null) as a form; answers 200.

### Household settings

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/settings/board-color` | signed in | never | The signed-in household's shared-entry board color. |
| PUT | `/api/settings/board-color` | signed in | never | Sets a distinct color for shared Everyone entries; admins only. |
| GET | `/api/settings/currency` | anyone at home, no sign-in | yes | The home's currency. |
| PUT | `/api/settings/country` | admin | never | Sets the home's country and second language while the home is new. The country sets the currency, the language receipts are read in and so the main language (another country: English); the second language is the one names are translated into, and can be any other shipped language. From the first person on, both are fixed: a country that keeps the main language (Germany, Austria, Switzerland) is still fine. |
| PUT | `/api/settings/currency` | admin | never | Sets the home's currency. |
| PUT | `/api/settings/week-start` | admin | never | Sets the first day of the week. |
| GET | `/api/settings/warning-days` | signed in | never | How many days before expiry a product turns amber. |
| PUT | `/api/settings/warning-days` | admin | never | Changes how many days before expiry a product turns amber. |

What they take:

- `PUT /api/settings/board-color`: body [BoardColorIn](#boardcolorin); answers 200.
- `PUT /api/settings/country`: body [CountryIn](#countryin); answers 200.
- `PUT /api/settings/currency`: body [CurrencyIn](#currencyin); answers 200.
- `PUT /api/settings/week-start`: body [WeekStartIn](#weekstartin); answers 200.
- `PUT /api/settings/warning-days`: body `body` (object) as a form; answers 200.

### Backups and exports

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/export/purchases.csv` | admin | never | Every purchase as a CSV file. |
| POST | `/api/backup` | admin | never | Makes a backup of the whole database now. On a full disk it answers 507 `disk_full` and leaves nothing behind. |
| GET | `/api/backup/info` | admin | never | When the last backup was made and where copies go. |
| GET | `/api/storage` | admin | never | How much room Yusri takes, part by part, where each part is, and the disk's free space. |
| POST | `/api/backup/clean` | admin | never | Keeps the newest backup and the newest copy before an update, and deletes the older ones. |
| PUT | `/api/settings/backup-keep` | admin | never | How many backups to keep. Lowering it removes the oldest beyond it at once. |
| PUT | `/api/backup/copy-folder` | admin | never | Sets a folder, such as a USB stick, that gets a copy of every backup. |
| GET | `/api/data/counts` | admin | never | What this home holds, to compare an old and a new computer after a move (proof/compare_db.py). |
| POST | `/api/move/out` | admin | never | The backup for moving. This computer is marked as the old one first, so on its next start it says the family moved instead of carrying on as a second live copy. The mark is cleared on the new computer when it restores. |
| POST | `/api/move/stay` | admin | never | An admin chose to keep using this computer after all (FN-12): it becomes a live home again, beside the new one, and the page warns first that the two then drift apart. |
| POST | `/api/restore` | anyone at home, no sign-in | yes | Start a new home from a backup: only while this home is empty, so nothing the family typed here is lost. The file is checked, brought up to this version, and becomes this computer's data. A backup the iPhone locked needs its password: `backup_locked` without one, `backup_password` when it doesn't open the file. |
| GET | `/api/backup` | admin | never | Downloads the latest backup file. |

What they take:

- `POST /api/backup/clean`: body [ByIn](#byin); answers 200.
- `PUT /api/settings/backup-keep`: body [KeepIn](#keepin); answers 200.
- `PUT /api/backup/copy-folder`: body [CopyFolderIn](#copyfolderin); answers 200.
- `POST /api/move/out`: body [ByIn](#byin); answers 200.
- `POST /api/move/stay`: body [ByIn](#byin); answers 200.
- `POST /api/restore`: body `file` (file), `password` (text) as a form; answers 200.

### Training data

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/training` | admin | never | Whether training data is collected, whether receipt photos are kept, and how much there is so far. |
| PUT | `/api/training` | admin | never | Switches collecting training data, and keeping receipt photos for it, on or off. |
| POST | `/api/training/delete` | admin | never | Deletes every ✓ / ✗ and every kept receipt photo with its answer file. The questions themselves stay. |
| POST | `/api/ask/check` | signed in | never | ✓ or ✗ under one of your own answers, kept for training. Never for a child, and only while collecting is on. |

What they take:

- `GET /api/training`: query `by` (number); answers 200.
- `PUT /api/training`: body [TrainingIn](#trainingin); answers 200.
- `POST /api/training/delete`: body [ByIn](#byin); answers 200.
- `POST /api/ask/check`: body [AskCheckIn](#askcheckin); answers 200.

### Connected features

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/online` | admin | never | The connected features (the only ones that use the internet) and whether each is on. |
| PUT | `/api/online/{key}` | admin | never | Only an admin switches an extra on or off. Off undoes what it set up: Tailscale as the HTTPS way, the phones' push subscriptions. |
| POST | `/api/online/check` | admin | never | One TCP handshake with a push service, only when an admin taps Check the internet. Nothing is sent. |

What they take:

- `PUT /api/online/{key}`: body [OnlineIn](#onlinein); answers 200.
- `POST /api/online/check`: body [CheckIn](#checkin); answers 200.

### Push notifications

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/push` | signed in | never | `this_phone`: whether Yusri still knows the phone asking. A phone keeps its own subscription after the extra was switched off (which forgets every phone), so the page must not trust the phone's word alone. |
| PUT | `/api/push/kinds` | signed in | never | What sends this device a push. At least one: to stop them all, the phone uses Stop on this device. |
| PUT | `/api/push/mode` | admin | never | An admin chooses: messages with no content, or the reminder text encrypted for the phone. |
| POST | `/api/push/subscribe` | signed in | always | This phone, for this person. Only a push service's address is taken. |
| POST | `/api/push/unsubscribe` | signed in | always | Stops push notifications on this device. |
| POST | `/api/push/test` | signed in | never | One message to this device now, so the family sees it works (and what it looks like). |

What they take:

- `GET /api/push`: query `person_id` (number, optional), `endpoint` (text, optional); answers 200.
- `PUT /api/push/kinds`: body [Kinds](#kinds); answers 200.
- `PUT /api/push/mode`: body [PushMode](#pushmode); answers 200.
- `POST /api/push/subscribe`: body [Subscribe](#subscribe); answers 201.
- `POST /api/push/unsubscribe`: body [Phone](#phone); answers 200.
- `POST /api/push/test`: body [Phone](#phone); answers 200.

### HTTPS

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/https` | admin | never | Whether HTTPS is on, and the addresses phones can open. |
| PUT | `/api/https` | admin | never | An admin switches Secure at home on or off: Caddy, local, no internet. Anywhere follows Remote access. |
| GET | `/api/https/root.crt` | anyone at home, no sign-in | yes | Caddy's root certificate, for a phone to trust once. Public by nature: it proves nothing and opens nothing. |

What they take:

- `PUT /api/https`: body [HttpsIn](#httpsin); answers 200.

### Home extras and Home Assistant

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/extras` | admin | never | Every extra and whether it's on. The Home Assistant token only for an admin. |
| PUT | `/api/extras/{key}` | admin | never | Switches one home extra on or off. |
| POST | `/api/extras/ha/token` | admin | never | A new token: the old one stops working at once. |
| GET | `/api/ha/summary` | anyone at home, no sign-in | yes | For Home Assistant's RESTful sensor. Off → 404, a wrong token → 401. Yusri never calls HA. |
| GET | `/api/use-first` | signed in | stock ≥ see | What to use first: food expiring within 3 days, picked by code. |
| POST | `/api/use-first/ideas` | signed in | never | Two dishes from the AI for those items. Nothing is saved; a number the items don't hold stops the answer. |
| GET | `/api/cheapest` | signed in | never | Which shop would have been cheapest for the usual basket, counted by code. |
| GET | `/api/digest` | signed in | never | The Sunday digest. Home shows it on Sundays; it can be read any day. |
| GET | `/api/kids-view` | signed in | yes | A child's Home when the kids' view is on: routines as stickers with a streak, nothing about money or medicine. |

What they take:

- `GET /api/extras`: query `by` (number, optional); answers 200.
- `PUT /api/extras/{key}`: body [ExtraIn](#extrain); answers 200.
- `POST /api/extras/ha/token`: body [ByIn](#byin); answers 200.
- `GET /api/use-first`: query `language` (text, default `en`); answers 200.
- `POST /api/use-first/ideas`: body [IdeasIn](#ideasin); answers 200.
- `GET /api/cheapest`: query `language` (text, default `en`); answers 200.
- `GET /api/kids-view`: query `person_id` (number); answers 200.

### About

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/about` | signed in | yes | What this is, and how much room it takes on this computer, part by part (household/storage.py). The folder on the computer and how much the family has saved up are an admin's to see: Ask Yusri has refused them to everybody else since it was written (household/ask.py storage_query - "paths on the computer belong to whoever looks after it"), and this route, which takes no `by` and asked nobody, was the door that did not. The keys are left out rather than emptied, so the page draws no blank row where they would have been. |

### Home-screen app

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/icons/{size}.png` | anyone at home | yes | The app icon in one size, in the default colour, for the home screen. |
| GET | `/icons/{theme}/{size}.png` | anyone at home | yes | The app icon in one size and colour: a phone adding Yusri to its home screen takes the colour picked on it. |
| GET | `/manifest/{theme}.webmanifest` | anyone at home | yes | The install file (household/web/manifest.webmanifest) with the icons and bar in one colour. |
| POST | `/share` | anyone at home | yes | Share → Yusri lands here only when the service worker didn't take it (plain HTTP, or not installed): the file is never read or kept, and the page says sharing needs the installed app. |

### Sync with the phones

| Method | Path | Who | Child | What it does |
|---|---|---|---|---|
| GET | `/api/sync/tables` | signed in | always | Which tables sync, and the one sentence that says how a clash is settled. |
| POST | `/api/sync` | signed in | always | Takes a phone's changes, refusing each one somebody else got to first, and answers with what that phone has not seen. |

What they take:

- `POST /api/sync`: body [SyncIn](#syncin); answers 200.

## Request bodies

Every field, its type and limits. A field with a default may be left out.

### AdditionIn

Stock with no receipt: from a barcode, or typed in. Price is optional, because the receipt may be lost.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `name` | text | yes | at most 200 long |
| `quantity` | number | yes | > 0, ≤ 100000 |
| `category` | text | yes |  |
| `brand` | text or null | no | at most 80 long |
| `barcode` | text or null | no | matches `^\d{8,14}$` |
| `unit` | text or null | no | at most 20 long |
| `pack_amount` | number or null | no | > 0, ≤ 100000 |
| `pack_unit` | text or null | no | matches `^(g\|kg\|ml\|cl\|l\|piece)$` |
| `expires_on` | text or null | no |  |
| `produced_on` | text or null | no |  |
| `note` | text or null | no | at most 500 long |
| `person_id` | number or null | no |  |
| `price_cents` | number or null | no | ≥ 0, ≤ 10000000 |
| `other_name` | text or null | no | at most 200 long |
| `language` | text | no, default `en` | matches `^(en\|de\|fr\|es\|ar)$` |

### AlbumIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `name` | text | yes | at least 1 long, at most 80 long |

### AskCheckIn

✓ or ✗ under an answer, when collecting training data is on: right, or what the person meant instead (none: not sure).

| Field | Type | Needed | Limits |
|---|---|---|---|
| `request_id` | number | yes |  |
| `person_id` | number | yes |  |
| `right` | true/false | yes |  |
| `meant` | text or null | no | at most 40 long |

### AskConfirmIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `request_id` | number or null | no |  |
| `action` | text | yes | matches `^(add_stock\|use_stock\|add_shopping\|add_task\|add_event\|set_note)$` |
| `data` | object | yes |  |
| `person_id` | number or null | no |  |

### AskIn

topic: a page's "ask Yusri" link names its help topic, so the written help comes back with no model.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `text` | text | yes | at most 300 long |
| `language` | text | no, default `en` | matches `^(en\|de\|fr\|es\|ar)$` |
| `person_id` | number or null | no |  |
| `topic` | text or null | no | matches `^(photos\|imports\|kids\|waste\|contracts\|names\|routines\|receipts\|stock\|shopping\|calendar\|medicines\|reminders\|statistics\|market\|ask\|settings\|backup\|online\|extras\|inside\|finetune\|ai\|setup\|general)$` |
| `ask_id` | text or null | no | matches `^[\w-]{8,64}$` |
| `client` | text or null | no | at most 20 long |
| `follows` | text or null | no | matches `^[\w-]{8,64}$` |

### BoardColorIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |
| `board_color` | text | yes | matches `^(rose\|sage\|apricot\|honey\|cranberry\|plum\|pearl\|bronze\|moss\|coral\|pink\|sand\|mint\|teal\|sky\|denim\|lavender)$` |

### BookedIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `person_id` | number or null | no |  |
| `starts_on` | text | yes |  |
| `start_time` | text or null | no | matches `^([01]\d\|2[0-3]):[0-5]\d$` |
| `location` | text or null | no | at most 200 long |

### BuyingIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `person_id` | number or null | no |  |
| `buying` | text | yes | matches `^(regular\|one_off)$` |

### ByIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |

### CategoryNameIn

A correction to one family-made category. `name` is the stored word, which never changes: products and receipt lines point at it. Only the two sides a person reads are set here.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `name` | text | yes | at least 1 long, at most 40 long |
| `en` | text | yes | at least 1 long, at most 40 long |
| `de` | text | yes | at least 1 long, at most 40 long |

### CategorySuggestIn

Like SuggestIn, for the category whose stored word is `name`.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `en` | text or null | no | at most 40 long |
| `de` | text or null | no | at most 40 long |
| `avoid` | list of text | no, default `[]` | at most 50 long |
| `again` | true/false | no, default `false` |  |
| `name` | text | yes | at least 1 long, at most 40 long |

### ChangeIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `person_id` | number or null | no |  |
| `change` | number | yes | ≥ -100000, ≤ 100000 |
| `reason` | text | yes | matches `^(used\|thrown\|corrected)$` |

### CheckIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |

### ChildCheckIn

One line. It needs a name and either an age window or dates. The same text is kept in both languages unless the other one is given.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `kind` | text | no, default `own` | matches `^(u\|dental\|vaccine\|own)$` |
| `name` | text | yes | at most 200 long |
| `other_name` | text or null | no | at most 200 long |
| `language` | text | no, default `de` | matches `^(en\|de\|fr\|es\|ar)$` |
| `from_age` | text or null | no | matches `^\d{1,3}[dwmy]$` |
| `until_age` | text or null | no | matches `^\d{1,3}[dwmy]$` |
| `from_on` | text or null | no |  |
| `until_on` | text or null | no |  |
| `every_months` | number or null | no | ≥ 1, ≤ 120 |
| `remind_days` | number or null | no | ≥ 0, ≤ 730 |
| `note` | text or null | no | at most 500 long |

### ChildDoneIn

replace: correct the saved date rather than add another time.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `done_on` | text or null | no |  |
| `person_id` | number or null | no |  |
| `replace` | true/false | no, default `false` |  |

### ChildIn

A child: a saved person, or a new name, with a birth date. The standard lines come for the kinds chosen.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `person_id` | number or null | no |  |
| `name` | text or null | no | at most 40 long |
| `nickname` | text or null | no | at least 1 long, at most 8 long |
| `born_on` | text | yes |  |
| `kinds` | list of text | no | at most 3 long |
| `language` | text | no, default `de` | matches `^(en\|de\|fr\|es\|ar)$` |

### ConfirmIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `person_id` | number or null | no |  |
| `store` | text | yes | at most 120 long |
| `branch` | text or null | no | at most 200 long |
| `currency` | text | no, default `EUR` | matches `^[A-Z]{3}$` |
| `date` | text | yes |  |
| `total_cents` | number or null | no |  |
| `lines` | list of [LineIn](#linein) | yes | at least 1 long, at most 300 long |

### ContractCancelIn

What the family did to cancel (C4): when, optionally how, the end date the provider gave, and whether the provider confirmed it. Yusri writes nothing and suggests no way to cancel.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `cancelled_on` | text | yes |  |
| `cancelled_how` | text or null | no | matches `^(phone\|email\|post\|online\|in_person)$` |
| `ends_on` | text or null | no |  |
| `confirmed` | true/false | no, default `false` |  |

### ContractIn

A contract, a paper or a warranty, as the family typed it or confirmed it from a scan (C1, C6, C7). Only a name is needed; the rest stays empty until the family adds it. Nothing here is checked against any legal rule.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `kind` | text | no, default `contract` | matches `^(contract\|paper\|warranty)$` |
| `category` | text | no, default `other` | matches `^[a-z_]{2,20}$` |
| `name` | text | yes | at most 120 long |
| `provider` | text or null | no | at most 120 long |
| `person_id` | number or null | no |  |
| `price_cents` | number or null | no | ≥ 0, ≤ 100000000 |
| `every_months` | number | no, default `1` |  |
| `starts_on` | text or null | no |  |
| `term_ends_on` | text or null | no |  |
| `renews_months` | number | no, default `0` | ≥ 0, ≤ 60 |
| `notice_count` | number or null | no | ≥ 0, ≤ 999 |
| `notice_unit` | text or null | no | matches `^(days\|weeks\|months)$` |
| `cancel_by` | text or null | no |  |
| `number` | text or null | no | at most 80 long |
| `note` | text or null | no | at most 500 long |
| `expires_on` | text or null | no |  |
| `remind_months` | number or null | no | ≥ 0, ≤ 24 |
| `purchase_id` | number or null | no |  |
| `created_by` | number or null | no |  |

### ContractPriceIn

A new price and the day it starts (C3). The old prices stay in the history.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `price_cents` | number | yes | ≥ 0, ≤ 100000000 |
| `from_on` | text | yes |  |

### CopyFolderIn

The second folder for backups: a USB drive, another disk, a synced folder. Empty turns it off.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |
| `folder` | text | yes | at most 500 long |

### CountryIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `code` | text | yes |  |
| `currency` | text or null | no |  |
| `second_language` | text or null | no |  |

### CurrencyIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `code` | text | yes |  |

### DepositIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `words` | list of Annotated | yes | at most 20 long |
| `count` | true/false | no, default `false` |  |

### DismissIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `key` | text | yes | at least 3 long, at most 120 long |
| `person_id` | number or null | no |  |

### DoneIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `person_id` | number or null | no |  |

### EraseIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |
| `name` | text | yes | at most 40 long |

### EventIn

An event needs a title and a date. No person means the whole family.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `created_by` | number or null | no |  |
| `title` | text | yes | at most 200 long |
| `starts_on` | text | yes |  |
| `start_time` | text or null | no | matches `^([01]\d\|2[0-3]):[0-5]\d$` |
| `end_time` | text or null | no | matches `^([01]\d\|2[0-3]):[0-5]\d$` |
| `person_id` | number or null | no |  |
| `person_ids` | list of number or null | no | at most 20 long |
| `location` | text or null | no | at most 200 long |
| `note` | text or null | no | at most 500 long |
| `repeat` | text | no, default `none` | matches `^(none\|daily\|weekly\|monthly\|yearly)$` |
| `until` | text or null | no |  |
| `priority` | text | no, default `normal` | matches `^(high\|normal\|low)$` |
| `alert` | text or null | no | matches `^(none\|-?\d{1,5})$` |

### ExtraIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |
| `on` | true/false | yes |  |

### FamilyRoutineEditIn

A new name and stars for a family routine. Its picture is changed on its own, like when it was made.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `name` | text | yes | at most 120 long |
| `stars` | number | yes | ≥ 0, ≤ 10 |

### FamilyRoutineIn

A family routine: a name and stars, kept once and added to anyone. Its picture is sent on its own.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `name` | text | yes | at most 120 long |
| `stars` | number | no, default `0` | ≥ 0, ≤ 10 |

### FeedIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `person_id` | number | yes |  |
| `by` | number | yes |  |
| `bins` | true/false | no, default `true` |  |
| `plans` | true/false | no, default `true` |  |
| `alerts` | true/false | no, default `true` |  |

### HttpsIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |
| `mode` | text | yes |  |

### IdeasIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `language` | text | no, default `en` | matches `^(en\|de\|fr\|es\|ar)$` |

### ImportReviewIn

Rows the page read page by page from a document (F3), sent back for the review.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `source` | text | no | at most 80 long |
| `rows` | list of object | no, default `[]` | at most 2000 long |
| `info` | object | no, default `{}` |  |

### ImportRowIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `title` | text | yes | at most 200 long |
| `starts_on` | text or null | no |  |
| `ends_on` | text or null | no |  |
| `start_time` | text or null | no |  |
| `end_time` | text or null | no |  |
| `place` | text or null | no | at most 200 long |
| `note` | text or null | no | at most 500 long |
| `kind` | text | no, default `event` | matches `^(closed\|appointment\|event\|bring\|deadline\|repeat\|other)$` |
| `choice` | text | yes | matches `^(event\|task\|reminder\|routine\|both\|skip)$` |
| `lead` | number | no, default `1` | ≥ 0, ≤ 90 |
| `person_id` | number or null | no |  |
| `person_ids` | list of number or null | no | at most 20 long |
| `row_hash` | text | yes | at most 64 long |
| `uid` | text or null | no | at most 200 long |
| `repeat` | text | no, default `none` |  |
| `until` | text or null | no |  |
| `was` | number or null | no |  |

### ImportSaveIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `source` | text | yes | at least 1 long, at most 80 long |
| `person_id` | number or null | no |  |
| `person_ids` | list of number or null | no | at most 20 long |
| `by` | number or null | no |  |
| `language` | text | no, default `en` | matches `^(en\|de\|fr\|es\|ar)$` |
| `rows` | list of [ImportRowIn](#importrowin) | no, default `[]` | at most 2000 long |
| `remove` | list of number | no, default `[]` | at most 2000 long |
| `presets` | object | no, default `{}` |  |

### KeepIn

How many backups to keep (one of backups.KEEP_CHOICES).

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |
| `keep` | number | yes |  |

### Kinds

| Field | Type | Needed | Limits |
|---|---|---|---|
| `endpoint` | text | yes | at most 1000 long |
| `kinds` | list of text | yes | at least 1 long, at most 4 long |

### LearnIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |
| `matcher` | true/false | no, default `false` |  |
| `categories` | true/false | no, default `false` |  |

### LineIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `name` | text | yes | at most 200 long |
| `quantity` | number | yes | > 0, ≤ 100000 |
| `category` | text | yes |  |
| `brand` | text or null | no | at most 80 long |
| `barcode` | text or null | no | matches `^\d{8,14}$` |
| `unit` | text or null | no | at most 20 long |
| `pack_amount` | number or null | no | > 0, ≤ 100000 |
| `pack_unit` | text or null | no | matches `^(g\|kg\|ml\|cl\|l\|piece)$` |
| `expires_on` | text or null | no |  |
| `produced_on` | text or null | no |  |
| `note` | text or null | no | at most 500 long |
| `raw_name` | text or null | no | at most 200 long |
| `read_as` | text or null | no | at most 200 long |
| `purchase_id` | number or null | no |  |
| `price_cents` | number | yes | ≥ -10000000, ≤ 10000000 |
| `price_terms` | text | no, default `normal` | matches `^(normal\|member\|coupon\|discount)$` |
| `discount_cents` | number | no, default `0` | ≥ 0, ≤ 10000000 |
| `in_stock` | true/false | no, default `true` |  |
| `other_name` | text or null | no | at most 200 long |

### LineTranslateIn

A receipt line's name as it stands in one box, and the language the other box wants.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `name` | text | yes | at most 200 long |
| `to` | 'en' / 'de' | yes |  |

### LookIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |
| `icon` | text or null | no | at most 8 long |
| `theme` | text or null | no | at most 12 long |
| `board_color` | text or null | no | at most 12 long |
| `routine_icon_set` | 'neutral' / 'pink' / 'blue' or null | no |  |

### LotDate

| Field | Type | Needed | Limits |
|---|---|---|---|
| `event_id` | number | yes |  |
| `expires_on` | text or null | no |  |

### MarketEntryEdit

An admin's own correction of one market entry (#15). Only what was sent changes; what changed is kept as typed. `release` lets files change the entry again.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |
| `key` | text | yes | at least 2 long, at most 400 long |
| `name` | text or null | no | at most 120 long |
| `brand` | text or null | no | at most 80 long |
| `pack` | text or null | no | at most 40 long |
| `category` | text or null | no | at most 80 long |
| `release` | true/false | no, default `false` |  |

### MarketImportIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `source` | text | yes | matches `^(upload\|folder)$` |
| `name` | text | yes | at least 1 long, at most 200 long |
| `options` | [MarketOptions](#marketoptions) | no |  |
| `person_id` | number or null | no |  |

### MarketMatchIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `product_id` | number | yes |  |
| `key` | text | yes | at least 2 long, at most 400 long |
| `same` | true/false | yes |  |
| `person_id` | number or null | no |  |
| `barcode` | text or null | no | at most 40 long |

### MarketOptions

How to read one market file: which column is which field, which fields to take, what a row must have.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `mapping` | object | no |  |
| `fields` | list of text or null | no |  |
| `require` | list of text | no |  |
| `data_date` | text or null | no |  |
| `market` | text or null | no | at most 60 long |
| `include_unusual` | true/false | no, default `false` |  |
| `skip_no_price` | true/false | no, default `false` |  |
| `sheet` | text or null | no | at most 200 long |
| `name_language` | text or null | no | matches `^(de\|en)$` |
| `app_language` | text or null | no | matches `^(en\|de\|fr\|es\|ar)$` |

### MayIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |
| `may` | object | yes | at most 12 long |

### MaySeeIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |
| `people` | list of number | yes | at most 64 long |

### ModelIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `id` | text | yes | at most 80 long, matches `^[\w.:/-]+$` |
| `where` | text | no, default `here` | matches `^(here\|other)$` |

### ModelSettingsIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `reserve_gb` | number or null | no | ≥ 0.5, ≤ 32 |
| `keep_alive` | number or null | no |  |

### NameIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `en` | text | yes | at least 1 long, at most 200 long |
| `de` | text | yes | at least 1 long, at most 200 long |

### OnlineIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |
| `on` | true/false | yes |  |

### PackSizeIn

What one pack of a bought product holds, typed by a grown-up on Price check: 500 ml, 1 kg, 6 pieces.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `person_id` | number or null | no |  |
| `pack_amount` | number | yes | > 0, ≤ 100000 |
| `pack_unit` | text | yes | matches `^(g\|kg\|ml\|cl\|l\|piece)$` |
| `key` | text or null | no | at least 2 long, at most 400 long |

### PageIn

A page as `POST /api/kids/read` gave it, maybe corrected. Dates must be real.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `child` | text or null | no | at most 40 long |
| `born_on` | text or null | no |  |
| `windows` | object | no |  |
| `done` | object | no |  |
| `shots` | list of [ShotIn](#shotin) | no | at most 60 long |

### PersonEdit

An admin's change to a person's private full name or app-wide nickname. `by` is the admin doing it.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |
| `name` | text or null | no | at most 40 long |
| `nickname` | text or null | no | at least 1 long, at most 8 long |
| `language` | text or null | no | matches `^(en\|de\|fr\|es\|ar)$` |
| `role` | text or null | no | matches `^(admin\|member)$` |

### PersonIn

A person's private full name, short app-wide nickname and optional child birth date.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `name` | text | yes | at least 1 long, at most 40 long |
| `nickname` | text or null | no | at least 1 long, at most 8 long |
| `born_on` | text or null | no |  |
| `language` | text | no, default `en` | matches `^(en\|de\|fr\|es\|ar)$` |

### Phone

| Field | Type | Needed | Limits |
|---|---|---|---|
| `endpoint` | text | yes | at most 1000 long |
| `person_id` | number or null | no |  |

### PhotoOrderIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `ids` | list of number | yes | at least 1 long, at most 1000 long |

### PhotoSelectionIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `ids` | list of number | yes | at least 1 long, at most 1000 long |
| `featured` | true/false or null | no |  |
| `album_id` | number or null | no |  |
| `remove_album` | true/false | no, default `false` |  |

### PickupIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `day` | text | yes |  |
| `bin` | text | yes | matches `^[a-z0-9_-]{1,24}$` |

### PickupsIn

Checked rows from a calendar, or one typed in. replace: this calendar takes over the coming days it covers.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `rows` | list of [PickupIn](#pickupin) | yes | at most 1000 long |
| `source` | text | no, default `hand` | matches `^(pdf\|photo\|hand)$` |
| `replace` | true/false | no, default `false` |  |
| `language` | text | no, default `de` | matches `^(en\|de\|fr\|es\|ar)$` |

### PinSetIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |
| `pin` | text or null | no | at most 8 long |
| `current` | text or null | no | at most 8 long |
| `endpoint` | text or null | no | at most 1000 long |

### PlaceCheckIn

Check: with an address, an admin tries it and it is saved once it answers. Without, the saved one is checked.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number or null | no |  |
| `other` | text or null | no | at most 300 long |

### PlaceIn

Where the AI runs. `by` is the admin choosing it: photos then cross the home network.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |
| `where` | text | yes | matches `^(here\|other)$` |
| `other` | text or null | no | at most 300 long |

### PrefsIn

Settings that belong to a person rather than a device (household/routes/pin.py `PREF_NAMES`); null removes one.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `values` | object | yes | at most 100 long |

### PushMode

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |
| `mode` | text | yes |  |

### ReadingIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |
| `steps` | list of text | no, default `[]` | at most 8 long |
| `reread` | true/false | no, default `false` |  |
| `bigger` | text or null | no | at most 80 long, matches `^[\w.:/-]*$` |

### ReceiptIn

A receipt the phone read itself, saved in one step (FN-07). `uuid` is the phone's own name for it: sending the same one again saves nothing new, so a phone that lost the answer can simply send again. The currency may be left out: like a confirmed draft, the receipt is saved in the home's currency. Another one is refused.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `person_id` | number or null | no |  |
| `store` | text | yes | at most 120 long |
| `branch` | text or null | no | at most 200 long |
| `currency` | text or null | no | matches `^[A-Z]{3}$` |
| `date` | text | yes |  |
| `total_cents` | number or null | no |  |
| `lines` | list of [LineIn](#linein) | yes | at least 1 long, at most 300 long |
| `uuid` | text or null | no | matches `^[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$` |

### ReminderIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `person_id` | number or null | no |  |
| `product_id` | number | yes |  |
| `expires_on` | text | yes |  |
| `action` | text | yes | matches `^(snooze\|dismiss)$` |
| `days` | number | no, default `3` | ≥ 1, ≤ 365 |

### RestoreIn

A standard line's code, as /match offered it.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `code` | text | yes | matches `^[A-Z0-9]{2,5}$` |

### RewardEditIn

Changing a reward a parent set: any of its name, stars and celebration. What was already given stays as it was.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `name` | text or null | no | at most 80 long |
| `stars` | number or null | no | ≥ 1, ≤ 1000 |
| `effect` | 'stars' / 'fireworks' / 'balloons' / 'confetti' / 'hearts' / 'snow' / 'bubbles' / 'petals' / 'sparkles' or null | no |  |

### RewardIn

A reward a parent sets for a child: what it is and how many stars it takes.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `effect` | 'stars' / 'fireworks' / 'balloons' / 'confetti' / 'hearts' / 'snow' / 'bubbles' / 'petals' / 'sparkles' | no, default `stars` |  |
| `name` | text | yes | at most 80 long |
| `stars` | number | yes | ≥ 1, ≤ 1000 |
| `created_by` | number or null | no |  |

### RoutineDay

| Field | Type | Needed | Limits |
|---|---|---|---|
| `person_id` | number or null | no |  |
| `done` | true/false | yes |  |
| `slot` | text | no | at most 60 long |

### RoutineIn

What's done regularly: a name and at least one weekday. The rest is optional.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `created_by` | number or null | no |  |
| `name` | text | yes | at most 120 long |
| `person_id` | number or null | no |  |
| `days` | list of number | yes | at least 1 long, at most 7 long |
| `slots` | list of [RoutineSlot](#routineslot) | no, default `[]` | at most 12 long |
| `weeks` | text | no, default `all` | matches `^(all\|other\|[1-5](,[1-5]){0,4})$` |
| `start_time` | text or null | no | matches `^([01]\d\|2[0-3]):[0-5]\d$` |
| `duration_minutes` | number or null | no | > 0, ≤ 1440 |
| `starts_on` | text or null | no |  |
| `ends_on` | text or null | no |  |
| `note` | text or null | no | at most 500 long |
| `stars` | number | no, default `0` | ≥ 0, ≤ 10 |
| `family_routine_id` | number or null | no |  |

### RoutineOrderIn

One person's routines, in the order they should be listed everywhere.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `person_id` | number | yes |  |
| `ids` | list of number | yes | at most 500 long |

### RoutineSlot

| Field | Type | Needed | Limits |
|---|---|---|---|
| `name` | text | yes | at most 60 long |
| `time` | text or null | no | matches `^([01]\d\|2[0-3]):[0-5]\d$` |

### SessionIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `person_id` | number | yes |  |
| `pin` | text or null | no | at most 8 long |
| `stay` | true/false | no, default `true` |  |
| `endpoint` | text or null | no | at most 1000 long |

### ShoppingChange

| Field | Type | Needed | Limits |
|---|---|---|---|
| `ticked` | true/false or null | no |  |
| `op` | text or null | no | matches `^[\w-]{8,64}$` |
| `quantity` | number or null | no | > 0, ≤ 100000 |
| `name` | text or null | no | at most 200 long |
| `unit` | text or null | no | at most 20 long |
| `note` | text or null | no | at most 500 long |
| `market` | text or null | no | at most 60 long |

### ShoppingDay

The family's shopping days (0 is Monday), one or several. `day` is how a single day was sent before.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `day` | number or null | no | ≥ 0, ≤ 6 |
| `days` | list of number or null | no | at least 1 long, at most 7 long |
| `buffer_days` | number | no, default `1.5` | ≥ 0, ≤ 14 |
| `method` | text | no, default `reserve` | matches `^(reserve\|sure)$` |

### ShoppingIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `person_id` | number or null | no |  |
| `name` | text | yes | at most 200 long |
| `quantity` | number | no, default `1` | > 0, ≤ 100000 |
| `unit` | text or null | no | at most 20 long |
| `note` | text or null | no | at most 500 long |

### ShotIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `done_on` | text | yes |  |
| `series` | list of text | yes | at most 8 long |
| `names` | list of text | no | at most 6 long |
| `check` | 'reads_differ' / 'same_sticker' or null | no |  |
| `other_on` | text or null | no |  |

### SignOutByIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `endpoint` | text or null | no | at most 1000 long |
| `by` | number | yes |  |

### SignOutIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `endpoint` | text or null | no | at most 1000 long |

### SkipIn

skip: not planned, with an optional short reason; false plans the line again.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `skip` | true/false | yes |  |
| `note` | text or null | no | at most 200 long |

### StockEdit

Only what was sent changes. The name comes in the person's language, as they saw it.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `person_id` | number or null | no |  |
| `language` | text | no, default `en` | matches `^(en\|de\|fr\|es\|ar)$` |
| `name` | text or null | no | at most 200 long |
| `other_name` | text or null | no | at most 200 long |
| `category` | text or null | no | at most 40 long |
| `unit` | text or null | no | at most 20 long |
| `note` | text or null | no | at most 500 long |
| `quantity` | number or null | no | ≥ 0, ≤ 100000 |
| `buying` | text or null | no | matches `^(regular\|one_off)$` |
| `reorder_at` | number or null | no | ≥ 0, ≤ 100000 |
| `brand` | text or null | no | at most 80 long |
| `barcode` | text or null | no | matches `^(\d{8,14})?$` |
| `pack_amount` | number or null | no | > 0, ≤ 100000 |
| `pack_unit` | text or null | no | matches `^(g\|kg\|ml\|cl\|l\|piece)?$` |
| `lots` | list of [LotDate](#lotdate) | no, default `[]` | at most 300 long |

### Subscribe

| Field | Type | Needed | Limits |
|---|---|---|---|
| `person_id` | number | yes |  |
| `endpoint` | text | yes | at most 1000 long |
| `p256dh` | text | yes | at most 200 long |
| `auth` | text | yes | at most 100 long |
| `kinds` | list of text or null | no | at least 1 long, at most 4 long |

### SuggestIn

The name as it stands in the boxes now, typed but unsaved included; suggestions turned down, as "English|German"; and again, after the first ask, for another wording.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `en` | text or null | no | at most 200 long |
| `de` | text or null | no | at most 200 long |
| `avoid` | list of text | no, default `[]` | at most 50 long |
| `again` | true/false | no, default `false` |  |

### SyncIn

One sync from one phone: which phone, how far it had got, and what it changed since.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `device` | text | yes | at least 1 long, at most 64 long |
| `since` | number | no, default `0` | ≥ 0 |
| `ops` | list of [SyncOp](#syncop) | no | at most 500 long |

### SyncOp

One change a phone made: which table, which row, what kind, and what the phone last saw of it.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `table` | text | yes | at most 40 long |
| `uuid` | text | yes | at least 8 long, at most 64 long |
| `kind` | text | yes | matches `^(insert\|update\|delete)$` |
| `base` | text or null | no |  |
| `row` | object or null | no |  |

### TaskIn

A task needs a title. A date is optional: "book the dentist" may not have one yet.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `created_by` | number or null | no |  |
| `title` | text | yes | at most 200 long |
| `person_id` | number or null | no |  |
| `person_ids` | list of number or null | no | at most 20 long |
| `due_on` | text or null | no |  |
| `start_time` | text or null | no | matches `^([01]\d\|2[0-3]):[0-5]\d$` |
| `note` | text or null | no | at most 500 long |
| `repeat` | text | no, default `none` | matches `^(none\|daily\|weekly\|monthly\|yearly)$` |
| `priority` | text | no, default `normal` | matches `^(high\|normal\|low)$` |
| `alert` | text or null | no | matches `^(none\|-?\d{1,5})$` |

### TextFixIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `old` | text | yes | at least 1 long, at most 200 long |
| `new` | text | yes | at least 1 long, at most 200 long |

### ToStock

| Field | Type | Needed | Limits |
|---|---|---|---|
| `person_id` | number or null | no |  |

### TrainingIn

Collecting training data on or off, and whether receipt photos are kept (only while collecting is on).

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |
| `on` | true/false | yes |  |
| `photos` | true/false | no, default `false` |  |

### TrustIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `by` | number | yes |  |

### WasteBinIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `key` | text | yes | matches `^[a-z0-9_-]{1,24}$` |
| `name_de` | text | yes | at least 1 long, at most 40 long |
| `name_en` | text | yes | at least 1 long, at most 40 long |
| `color` | text | yes | matches `^#[0-9a-fA-F]{6}$` |
| `on` | true/false | no, default `true` |  |

### WasteSettingsIn

Which company's colours, the bins (each with its colour and whether it reminds), who puts them out and when phones ring.

| Field | Type | Needed | Limits |
|---|---|---|---|
| `provider` | text | yes | matches `^(alba\|other)$` |
| `person_id` | number or null | no |  |
| `person_ids` | list of number | no | at most 20 long |
| `alert` | text or null | no | matches `^(none\|-?\d{1,5})$` |
| `bins` | list of [WasteBinIn](#wastebinin) | yes | at least 1 long, at most 12 long |

### WeekStartIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `day` | number | yes | ≥ 0, ≤ 6 |

### WindowIn

| Field | Type | Needed | Limits |
|---|---|---|---|
| `from_on` | text | yes |  |
| `until_on` | text | yes |  |

## Error codes

A refused request answers `{"detail": "<code>"}` with an HTTP status. A form whose own check fails answers 422 with a list, whose first `msg` is `Value error, <code>`. The page shows the words below.

| Code | Status | What a person reads |
|---|---|---|
| `admin_only` | 403 | Only an admin can do that. |
| `already_changed` | 409 | This receipt was already changed. Open it again from History. |
| `already_listed` | 409 | This line is already on the list. |
| `bad_category` | 422 | That kind doesn't fit. |
| `bad_choice` | 422 | That choice isn't available. |
| `bad_country` | 422 | That country isn't one Yusri knows. |
| `bad_currency` | 422 | That currency isn't one Yusri knows. |
| `bad_date` | 422 | That date isn't right. Please check it. |
| `bad_dates` | 422 | The end date is before the start date. |
| `bad_day` | 422 | That day isn't right. Please check it. |
| `bad_days` | 422 | That number of days isn't possible here. |
| `bad_file` | 422 | This isn't a Yusri routines file. |
| `bad_icon` | 422 | Please choose one of the icons shown. |
| `bad_kind` | 422 | Unknown list. |
| `bad_language` | 422 | Yusri has no words in that language yet. |
| `bad_level` | 422 | Please choose one of the levels shown. |
| `bad_mode` | 422 | Please choose one of the choices shown. |
| `bad_period` | 422 | That period isn't right. Please check it. |
| `bad_person` | 422 | That person isn't in this home any more. Open the page again. |
| `bad_pin` | 422 | A PIN is 4 to 8 digits. |
| `bad_pref` | 422 | That setting can't be saved to your profile. |
| `bad_range` | 422 | That range isn't right: the first date must come first. |
| `bad_rhythm` | 422 | Choose how often you pay. |
| `bad_system` | 422 | Please choose Mac, Windows or Linux. |
| `bad_theme` | 422 | Please choose one of the looks shown. |
| `bad_token` | 401 | This link no longer works. Make a new one in Yusri. |
| `bad_zip` | 422 | That .zip can't be opened. |
| `barcode_differs` | 422 | That barcode belongs to another entry. |
| `barcode_taken` | 409 | Another product already has this barcode. |
| `board_color_taken` | 409 | This color is already assigned. Choose another color. |
| `category_too_long` | 422 | That category name is too long. Please shorten it. |
| `child_admin` | 422 | A child can't be an admin. |
| `child_not_allowed` | 403 | A parent hasn't allowed this. They can change it under More, Settings, People. |
| `child_pin` | 422 | Children have no PIN: a parent decides what they may do. |
| `currency_fixed` | 409 | The currency can't change once prices are saved. |
| `deposit_not_stock` | 422 | A bottle deposit can't go in stock. Choose another category. |
| `disk_full` | 507 | The disk of the computer Yusri runs on is full. Nothing was written. Free some space there, then try again. |
| `empty_name` | 422 | Type a name first. |
| `end_before_start` | 422 | The end is before the start. |
| `ends_before` | 422 | The end can't be before the day you cancelled. |
| `erase_name` | 422 | The name doesn't match. Type the child's name exactly as it is shown. |
| `extra_off` | 404 | This extra is switched off. An admin can switch it on under More, Settings, Home extras. |
| `family_routine_exists` | 409 | A family routine with this name already exists. |
| `folder_missing` | 422 | That folder doesn't exist on this computer. |
| `folder_not_absolute` | 422 | Write the whole path, starting with / (or C:\\ on Windows). |
| `future_day` | 422 | That day hasn't come yet. |
| `home_not_empty` | 409 | This home already has people, so a backup can't replace it here. |
| `keep_choice` | 422 | Choose 3, 5, 10, 20 or 30. |
| `kid_taken` | 409 | This name is already a child or a parent here. Type the child's own name. |
| `language_fixed` | 409 | The main and second language are fixed once the home is created. To start over, open More, Settings, Country and currency and tap ⓘ beside the second language. |
| `last_admin` | 409 | There must be one admin. Make someone else an admin first. |
| `length_needed` | 411 | The upload didn't say how big it is. Try again from the app. |
| `market_no_file` | 404 | The file is no longer there. Choose it again. |
| `medicine_needs_expiry` | 422 | A medicine needs an expiry date. |
| `medicine_not_listed` | 422 | Medicines aren't put on the list. |
| `member_not_allowed` | 403 | This profile does not have permission for that action. |
| `member_permission_admin` | 422 | Admins have full access. |
| `missing_field` | 422 | Please fill in every required field. |
| `model_in_use` | 409 | That model is in use. |
| `model_unavailable` | 503 | The AI model isn't available right now. |
| `moved_away` | 409 | The family moved to another computer, so this copy can only be read. Open Yusri on the new computer to make changes. |
| `name_taken` | 409 | Another product already has this name. |
| `needs_expiry` | 422 | Add the expiry date. |
| `needs_when` | 422 | Give an age or a date. |
| `nickname_length` | 422 | Enter a nickname from 1 to 8 characters. |
| `nickname_taken` | 409 | That nickname is already used. Choose another one. |
| `no_backup` | 404 | There is no backup to use yet. |
| `no_barcode` | 422 | No barcode found. Get closer, use more light, or type the number. |
| `no_certificate` | 404 | There is no certificate yet. Switch on HTTPS first under More, Settings, Where your data lives. |
| `no_date_column` | 422 | No date column found. The first row needs a header such as Date or Datum. |
| `no_dates` | 422 | No collection dates found. Try a sharper photo. |
| `no_entries` | 422 | No entries with a date were found in the file. |
| `no_entries_old` | 422 | Every entry in the file ended more than a month ago, so there's nothing to import. |
| `no_other_computer` | 409 | No AI server is chosen. |
| `no_such_page` | 422 | That page isn't in the file. |
| `no_vision` | 409 | That model can't read images. |
| `not_a_backup` | 422 | That file isn't a Yusri backup. |
| `not_a_push_service` | 422 | That isn't a push service this device could use. |
| `not_enough_stars` | 409, 422 | Not enough stars for this reward yet. |
| `not_found` | 404, 410 | It isn't there any more. Maybe someone changed it on another phone: reload the page. |
| `not_home` | 422 | Only an address in your home is accepted, such as 192.168.1.20 or a name ending in .local, so nothing can be sent to the internet by mistake. |
| `not_installed` | 409 | Install that model first. |
| `not_loaded` | 409 | It isn't in memory. |
| `not_theirs` | 422 | These routines don't all belong to this person. Reload and try again. |
| `not_translated` | 503 | The AI copied the name instead of translating it. Type the translation yourself. |
| `not_understood` | 503 | Sorry, I didn't understand that. Try saying it more simply. |
| `not_you` | 403 | This device is signed in as someone else. Sign out first. |
| `not_yourself` | 409 | You can't remove your own profile. |
| `nothing_found` | 422 | No purchases were found. Try a sharper photo. |
| `nothing_left` | 422 | None of that is left in stock. |
| `nothing_to_check` | 422 | This answer can't be checked. |
| `one_language` | 409 | This home has one language, so nothing is translated. |
| `online_extra_off` | 409 | This needs a connected feature that an admin hasn't switched on. |
| `other` | 503 | Something went wrong. Please try again. |
| `other_currency` | 422 | This receipt is in another currency than your home's, so it wasn't saved. |
| `other_origin` | 403 | This request came from another website and was blocked. |
| `own_pin_only` | 403 | Only the person can choose their own PIN. |
| `parent_required` | 409 | Add an adult profile before adding a child. |
| `pdf_only` | 422 | The AI check needs the PDF. |
| `person_taken` | 409 | Someone in the family already has this name. Tap it above, or choose another name. |
| `photo_album_name` | 422 | Enter an album name. |
| `photo_changed` | 409 | These photos or this album changed. Reopen the photo library and try again. |
| `photo_invalid` | 422 | Choose a readable JPEG, PNG, WebP or HEIC photo up to 60 megapixels. |
| `photo_limit` | 413 | The photo library or album limit is reached. Delete some items first. |
| `photo_too_large` | 413 | Each photo must be 25 MB or smaller. |
| `pin_needed` | 401 | This person has a PIN: type it to sign in. |
| `pref_too_large` | 413 | Too many settings to save. Reset a few and try again. |
| `push_failed` | 502 | The push service didn't take the message. Try again later. |
| `push_gone` | 410 | This device no longer takes notifications from Yusri. Tap Notify me on this device again. |
| `push_no_internet` | 502 | This computer can't reach the internet, so nothing was sent. Everything else works. |
| `repeat_needs_date` | 422 | A repeating task needs a due date to count from. |
| `request_changed` | 409 | This question changed during a retry. Send it again as a new question. |
| `required` | 422 | Please fill in the fields that are needed. |
| `routine_icon_invalid` | 422 | This PNG could not be used. Choose another PNG picture. |
| `routine_icon_locked` | 409 | Pictures of Yusri's routines cannot be changed. |
| `routine_icon_storage_limit` | 413 | Custom routine images have reached the 16 MB storage limit. Remove an image before adding another. |
| `routine_icon_too_large` | 413 | The PNG must be 10 MB or smaller. |
| `same_bin_twice` | 422 | Two bins have the same name. |
| `same_slot_twice` | 422 | The same time appears twice. Please choose different times. |
| `test_running` | 409 | A test is already running. Wait for it to finish. |
| `text_taken` | 409 | That text already belongs to another product |
| `too_big` | 409 | That model is too big for this computer. |
| `too_large` | 413, 422 | That file is too large. |
| `too_many_files` | 413 | Choose at most 20 files at once, or put them in a .zip. |
| `too_many_pages` | 422 | That PDF has more than 40 pages. Bring the pages with dates. |
| `training_off` | 404 | Training data isn't collected any more. |
| `unknown_bin` | 422 | Choose a bin for every ticked row. |
| `unknown_file` | 422 | Yusri reads CSV, TSV, .ics, .zip, PDF files and photos. |
| `unknown_host` | 400 | This address isn't known to Yusri. Open the address shown under More, Settings, Where your data lives. |
| `unknown_person` | 422 | That person no longer exists. |
| `unknown_purchase` | 422 | That receipt line no longer exists. |
| `unknown_time` | 422 | That time isn't part of this routine. |
| `unreadable_file` | 422 | That file couldn't be read. |
| `unreadable_image` | 422 | That file couldn't be read. Try another photo. |
| `until_before_start` | 422 | 'Until' is before the first date. |
| `untrusted_device` | 403 | A parent must trust this device first, under More, Settings, People. |
| `who_needed` | 401 | Please choose who you are first. |
| `wrong_pin` | 403 | That PIN isn't right. |
