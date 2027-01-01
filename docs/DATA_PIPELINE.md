# Data pipeline

> For developers. How a photo of a receipt becomes clean, permanent data that statistics can trust. [Back to the README](../README.md) · [Architecture](ARCHITECTURE.md)

## Contents

- **Workflow:** [The workflow](#the-workflow) · [Reading steps](#reading-steps) · [Correcting a saved receipt](#correcting-a-saved-receipt) · [Stock with no receipt](#stock-with-no-receipt) · [Required fields](#required-fields) · [Typed requests](#typed-requests) · [Names in two languages](#names-in-two-languages)
- **Storage:** [Rules](#rules) · [Layers](#layers) · [What's stored for each purchase](#whats-stored-for-each-purchase) · [Stock events](#stock-events) · [Currency](#currency) · [Privacy and storage](#privacy-and-storage) · [What goes where: the AI server](#what-goes-where-the-ai-server) · [Backup and restore](#backup-and-restore)
- **Features:** [Changing a stock item](#changing-a-stock-item) · [Purchases screen and corrections](#purchases-screen-and-corrections) · [Calendar and tasks](#calendar-and-tasks) · [Routines](#routines) · [Routines file](#routines-file) · [Children](#children) · [Bin collection](#bin-collection) · [Reminders](#reminders) · [Shopping plan](#shopping-plan) · [Statistics](#statistics) · [Market data](#market-data)
- **Maintaining:** [Quality](#quality) · [Changing the pipeline](#changing-the-pipeline) · [Known limits](#known-limits)

## Workflow

### The workflow

```mermaid
flowchart TD
  A["1 Capture: phone photo or PDF"] --> A2["Prepare, only the steps an admin switched on: crop, straighten, contrast, strips"]
  A2 --> B["2 Read: the model copies lines, in memory only"]
  B --> C["3 Clean: code converts prices, dates, pack sizes; removes summary lines"]
  C --> D["4 Sort: learned categories first, the model suggests the rest"]
  D --> E["5 Check: adds up? seen before? known product?"]
  E -- "doesn't add up" --> E2["Coupons, a sharper read, read again, a bigger model: kept only if it then adds up"]
  E2 --> F
  E -- "adds up" --> F[("Draft, plus the raw record")]
  F --> F2["Suggestions: similar products, the learned matcher with its reason"]
  F2 --> G{"6 Review by a person"}
  G -- Discard --> H["Draft removed, raw record marked discarded"]
  G -- Save --> I["7 Store in one transaction"]
  I --> J[("Receipts, purchases, stock events")]
  J --> K["8 Views for statistics"]
  L["Used, thrown away, corrected"] --> J
  N["Barcode photo or typed item, no receipt"] --> O["Look up the product, estimate a missing price"]
  O --> P["Person checks and adds"]
  P --> Q[("Additions, stock events")]
  Q --> K
  K --> M["Charts, reports, CSV"]
```

| Stage | Who | What happens | If it fails |
|---|---|---|---|
| 1 Capture | Phone | The browser shrinks the photo and sends it. The original stays on the phone for review. | Too large or unreadable: a clear message, nothing stored |
| 2 Read | AI | Copies store, branch, date, total and lines as printed | Model off: the rest of the app still works |
| 3 Clean | Code | Text becomes exact values | A value that can't be converted is dropped from the line list, and the totals check shows the gap |
| 4 Sort | AI | Suggests one category per product | Everything stays "other", and people choose |
| 5 Check | Code | Lines against total, repeat receipt, known product names | A warning on the review screen. It never blocks |
| 6 Review | Person | Corrects anything, adds expiry, production date, brand, barcode, pack size, price terms and notes | Unconfirmed drafts wait, and can be reopened on any device |
| 7 Store | Code | All rows or none, in one transaction | Rolled back, and the draft stays |
| 8 Views | Code | Stable views over the history | Numbers always come from SQL, never from the AI |

### Reading steps

**What is never an article (R1 to R4).** `receipts.draft_from` drops totals, payment and the till's own lines (`SUMMARY_LINE`: ZU BEZAHLEN, Girocard, Trans-Nr, TSE and the like, the same words as the iPhone's reader) and rows of the tax table (`tax_row`: a tax letter with a rate and nothing but the till's own words after it, or a rate and three amounts where net and tax make the gross; "E 45% Gouda 2,19" is an article, so "A: 78 22,82 1,60 24,42", a misread 7%, is still a tax row). A total with one letter misread ("ZU BEZAMLEN") is known too (`almost_total`). When no total can be read, the tax table's gross amounts are the total. A weighed article printed as its name alone with the amount only on the weight line below is joined into one line; a weight line before its article goes to the article that costs exactly weight times price per kilo. Then `settle_total` holds the lines against the total, once per receipt (a long one read in strips after joining them), with `total_lines`, the same rule as the iPhone's: lines that already add up are left alone; if they don't, and exactly one choice of the fewest lines dropped for their words makes the sum right, those go back as articles (`put_back`: TOTALREINIGER, CARD HOLDER), never one costing the total or made of nothing but till words and numbers (`says_more`: "MwSt", "Netto 7%"); a line costing exactly the total is left out if the rest adds up without it, and named in the draft (`left_out`), which the review screen shows; if every other line costs nothing or the total too, the first is the article and the others are left out and named; otherwise it stays, marked (`doubt.total`). When only one article was read, it gets the total, and the price that was read goes along as `doubt.one_article`, so an article nobody read is not hidden. A line whose receipt prints the price for one or per kilo carries it as `each_cents`; the check screen shows it while quantity, unit and price are as read and it fits within a cent, and it is never saved. `tests/test_receipt_shapes.py` holds the made-up receipts A to D.

**Preparing the photo (ML5).** `household/prep.py`, switched per step by an admin (`settings.reading`), all off by default: `crop` (Otsu's threshold, the bright paper's bounding box, unchanged if it fills 92% already), `deskew` (the angle within ±8° whose row profile varies most, turned only from 0.5°), `contrast` (autocontrast, 1% cut), `strips` (a receipt taller than 2.6× its width read in overlapping pieces, 15% overlap; lines repeated at a seam kept once, the total from the bottom). `reread`: when the lines still don't add up after the coupon search, the receipt is read once more from another preparation, and `prep.doubtful` marks on each line only the fields the two readings saw differently (`doubt`), or a line read only once.

**A model's self-test (AI3).** `POST /api/models/test` reads the 5 made-up receipts in `selftest.SEEDS` (from `household/synth.py`, never the family's photos) with the chosen model, here or on the AI server, through the app's own `Reader.read` with the family's preparing steps. A line is right when its price before any coupon matches to the cent and its name nearly matches (ratio 0.6); coupons aren't counted. The result (lines right, totals right, median seconds, ok when at least half the lines are right) goes to `model_tests` with the place and `selftest.VERSION`, and every result is kept. `selftest.suggestion` names a model only when it beats the one in use on the same version: more lines right and at most 1.5× slower, or as many right and at least 20% (5 s) faster. The test shares the reader's lock per receipt, so a family scan waits for one test receipt at most.

**The sharper read.** When the lines don't add up after the coupon search, the receipt is read once more by the same model from a sharper picture, 2400 px on its long side instead of 1600 (`SHARP_SIDE`), on by default and not for strips. Small lines and lines close together come apart there: on a Bizim receipt the first look joined "F-Lebensmittel 0,20" to the line above and skipped "aabrot 8,00", and the sharper one read all 10 lines. Its lines replace the first reading's only if they add up to the first reading's total to the cent, and never as a single line that was only given the total (`only_by_total`, the same for the cascade below); the shop, date and address stay. The draft carries `sharper: true` when they did. A receipt that adds up at once never gets it, so it costs time only on receipts that don't.

**The cascade (ML6).** With `bigger` set in `settings.reading`, a receipt that still doesn't add up after all of the above is read again, alone, by that model (on the AI server when one is chosen, else here; the memory guard still applies). Its reading, sorted and coupon-checked the same way, replaces the first only if it adds up. The draft carries `cascade` {model, why: `sum`, kept, first} or `failed` when the bigger model didn't answer, and the review shows it. Every other receipt never reaches it.

The AI reads one job at a time (the Reader's lock). Every AI job, receipts, booklets, bin calendars and plan pages, joins one line in `with_ai` under the ticket its page sends (`x-yusri-job`), and leaves it when it ends, failed or not. `GET /api/scan/status?job=<ticket>` answers `busy`, `waiting`, `ahead` (jobs before this one; 0 while it reads) and `reading` (which computer), and the page shows Reading… or Waiting for another job….

```mermaid
flowchart LR
  A["Photo"] --> B["Read lines, counts, address"]
  B --> C["Sort into categories"]
  C --> D{"Adds up to the total?"}
  D -- no --> E["Read coupons and money back for empties. Keep only if it then adds up"]
  D -- yes --> F["One more look: barcodes, and the digit after each price"]
  E --> F
  F --> H["Keep barcodes that pass the check digit, if at least half the lines have one"]
  H --> I["If every count is 1, use the digits when most say 1"]
  I --> G["Draft for a person to check"]
```

| Field | Rule |
|---|---|
| `quantity` | The number before X, or a number printed right after the price, as on Woolworth receipts. A letter after a price is a tax code. A count on its own line, such as "2 x 0,39" above the article (Netto) or "4 Stk x 0,49" below it (Bizim), is asked for in the second look, and joined by code if the first look copied it as a line. Code gives it to the article, or its neighbour, whose total is exactly count × price of one. A count inside the name, such as "(2St *1,20 €/St)", "5 x 0,80" or "5 Stk à 0,30 €", is used when it adds up the same way, and is taken out of `name` either way (`COUNT_TEXT`), so the name is the product alone; `raw_name` keeps the printed line. A pack size such as 6x1,5L or 10 Stück stays in the name. A weighed article's weight, such as 1,272 kg x 1,29 EUR/kg under the name (Netto, Bizim) or beside it, becomes `quantity` with `unit` kg, wherever the model put it: in the name, as a line of its own (joined to the article above, or below), as a fractional `quantity` with the price per kg in another field, or, when the first look dropped it, from the second look, which asks for weight and price per kilo too. Code keeps it only when weight × price per kg is the line's price, give or take a cent of rounding, and takes it out of `name` and out of the pack size. A count never replaces a weight A count that doesn't divide the line's total, such as 2 for 3,99, belongs to another line and becomes 1 |
| `price_cents` | The total for the line, so one item costs price ÷ quantity. A price with three decimals, such as Price / L 1.969, is a price per litre or kilo and not a line |
| `date` | 2026-11-07, 07.11.2026, 7.11.26, 07.November.2026 or Nov 7 in German or English, and 11/7/2026, which is read month first as on English receipts |
| `pack_amount`, `pack_unit` | The size of one item, not the number of items |
| Coupons | Not products. Each comes off its lines, shared by price so the total stays exact: by name, then by the price of one, or else every line except deposits. Money back for empties (Leergut) is never taken for a coupon. `price_cents` is what was paid, `discount_cents` what the coupon took off, and `price_terms` is `coupon` |
| Barcodes | EAN-8 or EAN-13 with a valid check digit, kept only if at least half the article lines have one, because a stray number can pass the check by chance. A known barcode fills in the product |
| Bottle deposit | A line whose text holds a deposit word from Settings (Pfand, Leergut, Deposit by default), with one letter changed or one more, gets the category `deposit` and `in_stock` false. It's never stock, never a coupon, never offered as a saved product and never listed. A person can change the category. Code is in `household/deposit.py` |
| Product name | A name seen before on a receipt maps to the same product. A nearly same name, after dropping case, accents, sizes and words like "lose" or "bio", is only offered as "Already saved", as are saved products whose name holds the typed text, and joins the product when a person taps it. Code is in `household/similar.py` |

### Correcting a saved receipt

Confirmed data is permanent, so a mistake is fixed by adding records, never by editing old ones.

```mermaid
flowchart LR
  A["Saved receipt"] --> B{"Correct or delete?"}
  B -- Correct --> C["New receipt saved"]
  C --> D["Original marked as replaced"]
  B -- Delete --> E["Original marked as deleted"]
  D --> F["Its stock reversed by new events"]
  E --> F
  F --> G["Every view leaves it out"]
```

| Rule | Detail |
|---|---|
| Nothing is erased | `purchases` rows stay. `receipts` gains `voided_at`, `void_reason`, `replaces` and `replaced_by` |
| All or nothing | One transaction, so a failure changes nothing |
| Reversal | Each stocked line gets a `corrected` event that cancels its `bought` event, carrying the same `purchase_id`. Expiry tracking skips both |
| Typos | If a product appears on no other receipt and the new name is free, it's renamed, so its use history stays with it |
| Really another product | What was already used moves to the right product with `corrected` events |
| Used more than remains | A `corrected` event brings stock back to zero, so it's never negative |
| Reminders and last prices | Follow the corrected version automatically |
| Repeat check | A deleted receipt no longer counts as already saved |
| Measuring | `/api/quality` counts `corrected_after_saving`, as mistakes found after review |

### Stock with no receipt

For a lost receipt, stock is added from a photo of the product's barcode, or typed in. The photo is read in memory and dropped. It's stored in `additions`, kept apart from `purchases`, because its price isn't proof of what was paid.

| Price | Stored as | Counts as spending? |
|---|---|---|
| Someone typed it | `price_cents` | Only in `v_monthly_spending_with_estimates`, shown as "entered" |
| Same product bought before | `estimated_cents`, basis `same_product` | No. Shown separately as an estimate |
| Two or more similar products | `estimated_cents`, basis `similar_products` | No. Shown separately as an estimate |
| Nothing to go on | Nothing | No. Counted as "items with no price" |

"Similar" means the same category and a shared word of four or more letters in the name, compared per kilo, litre or piece when the pack size is known, using the median. The estimate is saved when the item is added, so old figures don't change as new prices arrive. `v_monthly_spending` and `v_price_history` hold receipt data only.

### Required fields

| Where | Required | Optional |
|---|---|---|
| Receipt | Store, date | Branch, total |
| Receipt line | Name, quantity, price, category | Everything else |
| Stock with no receipt | Name, quantity, category | Price and everything else |
| Any medicine kept in stock | Also an expiry date | |

The screen marks gaps in red and blocks saving. The server checks again, so nothing incomplete gets in from any route.

### Typed requests

The Ask box follows the same rule as receipts: the AI classifies and copies, and code does everything exact. `household/ask.py` runs each request alone, with no memory of the last one.

```mermaid
flowchart TD
  A["Typed request"] --> B{"Dose question?"}
  B -- yes --> R["Fixed reply"]
  B -- no --> C["1 AI picks the action"]
  C --> D["2 AI fills that action's short form"]
  D --> E["3 Code reads dates, times, periods, people and stores"]
  E --> F["4 Code corrects known mix-ups and drops words nobody said"]
  F --> N{"Name in the typed words?"}
  N -- no --> P["AI picks again, typed words only"]
  P --> S
  N -- yes --> S{"Several items?"}
  S -- yes --> T["AI lists the items, typed words only. Each continues on its own"]
  T --> G
  S -- no --> G{"Question or change?"}
  G -- question --> H["Answer built from stored data"]
  G -- change --> I["Form for a person to check"]
  I -- Confirm --> J["Same checks and tables as the screens"]
  C -- off topic --> R
```

| What can go wrong | What happens |
|---|---|
| Model off or unreachable | The app says so. Every screen still works |
| The model's reply runs on | Cut off at 150 tokens. The action is kept and a person fills in the rest |
| Product not in stock | Yusri says so, and never guesses |
| Several products match | Yusri offers a choice |
| A date in the request | Counts as expiry only beside words like "best before" |

`requests` keeps `text`, `model`, `prompt_version`, `form`, `proposed`, `seconds` and `outcome`: `answered`, `proposed`, `confirmed`, `changed`, `refused` or `failed`. `changed` means someone edited the form before confirming, so it marks a misunderstanding. Group by `model` and `prompt_version` to compare. Raise `ask.PROMPT_VERSION` when a prompt changes.

Questions code always answers itself, whatever the AI picked:

| Question | Code's rule | Answer |
|---|---|---|
| Bin collection | Bin words (Müll, Tonne, Abfuhr, bin, ALBA) with a when-word (wann, welche, nächste, diese Woche, wer), not a change such as buying bin bags. Without a when-word, such as "what's the difference between …", it's chat | `waste_query`: the asked days, or the next collections, for the bins named by name or colour, and who puts them out when asked |
| Children's check-ups | Check-up, U-number, vaccination or dentist words with a when-word (wann, fällig, nächste, buchen, erledigt), and no medical or dose words. Otherwise, such as "how old are our children?", it's chat with the family's data | `kids_query`: due, to book and next lines from the Children page, for the child and kind named. A name with no list is said so, never answered with another child's |
| Routines and tasks together | Routine words with task or appointment words | `calendar_query` |
| A page's ⓘ, Ask Yusri | `POST /api/ask` with `topic`: the written help on that topic, with no model |
| What Yusri can do | "was kannst du", "what can you do", features, Funktionen | Every feature, one line each: the first line of each help topic in `ask.FEATURE_TOPICS`. A test checks every help topic but the overview and installing is listed |
| An emergency | Words for swallowing something that is no food, poisoning, an overdose, not breathing, unconscious, choking, in five languages (`household/emergency.py`). Before everything else | Fixed text: call the emergency number or a poison centre now. No AI. For ten minutes every further sentence gets the call again, without the AI, except an entry for the list or the calendar (its form, with the line above) and what is surely about something else |
| Yusri itself | Words for the server being connected, connecting, no server, moving to the iPhone, changing the model, the AI server, the text box, a slow page, the weather, in five languages (`household/yusri_questions.py`), and **no other word at all**: one word the topic's list doesn't hold (a name, a car, a contract, a number, a weekday unless it is about the weather) lets the sentence through to the AI. Tried before the AI is called. `client: ios` in the question names the iPhone app's buttons instead of the page's (`household/app_guide.py`) | `yusri_query`: fixed text in the reader's language, with the server's address and start time and the AI server's last check. `proof/ask_fixed.json` is the fixed list of questions |

`calendar_query` for up to 14 days shows appointments, tasks and bin collections per day. For one day it adds each routine due with its state; for several days, each routine once with its planned and done days. Chat and advice answer in German with du.

Beyond the fixed actions, three more paths exist:

| Action | Answer comes from | Safeguard |
|---|---|---|
| `app_help` | Written text in `household/help.py` and `ask_languages.py`, in five languages; the AI may word a short answer from the matching paragraphs, which stand under it | The AI only picks the topic, and keywords in the question override it. A sentence about somebody's health is refused; one that names a medicine gets the written guide, with no word from the AI |
| `advise` | The AI, given `Answers.facts()`: a summary built by code from every page of the app | A number that isn't in the summary, the help text or the question stops the answer. Medical words refuse it |
| `chat` | The AI, given the same summary, told to answer household questions only from it and to say when something isn't saved, and its own knowledge for the rest, with no internet | Labelled as possibly wrong. Medical words refuse it |

**Every page is in the summary.** `ask.FACT_PAGES` lists the app's pages, and each has a `facts_<page>` part in `Answers`: calendar (appointments for 14 days, open tasks with person and overdue), routines (this month and today), children (due, next, last done), bin collection (next collections, reminder bins), stock, shopping list, spending, saved products and the latest receipts, plus the family and today's date. A test compares `FACT_PAGES` with the page's own list, so a new page fails the tests until it tells the AI about itself.

### Names in two languages

Each person has a language, and the data stays one record. The `names` table maps a name to `en` and `de`, with `source` (`model` or `person`), `model` and `updated_at`. It's the only place translations live.

```mermaid
flowchart TD
  A["Name saved: typed, printed or scanned"] --> B["Stored word for word in products or shopping_items"]
  B --> C["Page calls /api/names/fill after saving"]
  C --> D["AI gives both languages, 15 names at a time"]
  D --> E["Code keeps the original on its own side and stores the row"]
  E --> F["Each screen shows the person's language"]
  G["Person corrects a row"] --> H["source = person, never overwritten"]
  H --> F
```

- **The checking screen** shows each name in the receipt's language (`details.COUNTRIES`), whatever the reader's, with the other language in `other_name`, taken by code from saved names only, so reading never waits for the AI. The page fills the rest, and follows each edit, through `POST /api/scan/translate` (a saved name first, else the AI; nothing stored). On confirm, `other_name` is saved on the name row as a person's (`server.set_other_name`), so it never goes to the AI. `raw_name` keeps the printed words. A home in another country (`other`) keeps its receipts as printed, in one box, as before.
- **Finding:** `find_product`, Ask and the shopping list match a name in either language, so "milk" finds `Milch` and adding `Wasser` raises the quantity of `water`.
- **What it doesn't touch:** receipts, purchases, stock events and statistics keep their stored names. A wrong translation changes display and matching only. The match can join two products, so a person checks the form.
- **If the AI is off:** names show as stored, and the next page load tries again.
- **Checking names:** `GET /api/names` marks `same` (identical in both languages), which the page lists first. `POST /api/names/{id}/suggest` answers one name, as it stands in the page's boxes (`en`, `de`, unsaved typing included): first `names.lookalike`, the closest other saved name with a real translation at a similarity above 0.8, else the AI (`Reader.suggest_name`). The body's `avoid` lists suggestions the person turned down, as "English|German"; they're named to the model and never returned. `again` marks a repeat tap; with it, or with `avoid`, the model answers at temperature 0.7 so the next one can differ, and the twin is skipped. `names.differs` and `names.cut_short` drop changes of spaces, dots or capitals only, shortened names, lost numbers and guesses at receipt short forms in capitals; then the answer is the name itself with `fine: true`, shown as Fits as it is. Nothing is stored: taking one goes through the normal correction, which merges it with an identical row.
- **Both names written:** they're stored as `person` and never go to the AI, so brand names stay as written.
- **Correcting:** `names.change` also updates `products.name` and open list items when the old spelling is the stored name, and drops an identical leftover row, so a row and its product can't drift apart.
- **Removing:** deleting a row takes only the translation. A name still in use is translated again.
- **CSV:** the export adds `name_en` and `name_de`.

## Storage

### Rules

1. **A person confirms before anything counts.** Model output is a suggestion.
2. **The AI copies, classifies and advises; code calculates.** Prices, dates, pack sizes and every statistic come from code. The AI's written advice uses a summary from code, and an answer with a number not in that summary isn't shown.
3. **History is append-only.** Database triggers refuse any change or deletion of `purchases`, `additions` and `stock_events`. Stock is the sum of its events.
9. **A price is never invented.** A guess is stored as an estimate, with its basis, and stays out of real spending.
4. **Photos are never stored,** unless an admin opts in to Training data's receipt photos (HH-AI-22). See [Privacy and storage](#privacy-and-storage).
5. **Raw and confirmed data stay separate,** so model accuracy can always be measured.
6. **Every structure change is a numbered migration.** It runs once, in order, and keeps existing data.
7. **Fixed formats:** money in whole cents plus a currency, dates as `YYYY-MM-DD` with no time, event times in UTC.
8. **Saving is all-or-nothing, and happens once.** Confirming a draft twice can't create two receipts. Every request that writes more than once runs in one transaction (`db.tx`): removing a person, a child's lines and their reminder tasks, bin days and their tasks, market imports and undo, restoring routines, name corrections, the shopping list, receipts and stock. If any step fails or is refused, nothing of it is saved.

### Layers

| Layer | Tables | Holds | Lifetime |
|---|---|---|---|
| Raw | `extractions` | Exactly what the model returned, model name, prompt version, time taken, photo fingerprint, and how much people changed | Kept |
| Working | `drafts`, `shopping_items`, `suggestion_skips` | Suggestions waiting for a person, and the shopping list | Drafts until saved or discarded; list rows are kept |
| Confirmed | `receipts`, `purchases`, `stock_events` | The truth | Permanent |
| Unproven | `additions` | Stock with no receipt, with its price source | Permanent |
| Plans | `events`, `tasks`, `task_completions`, `task_undos` | The family calendar, what got done, and ticks taken back | Kept; completions are permanent, an undo is a row of its own |
| Requests | `requests` | Each typed request, the model's form, the time taken and the outcome | Kept on this computer |
| Reference | `products`, `aliases`, `people`, `categories`, `settings`, `reminder_actions` | What products are called, who's who, and the chosen model | Kept, and updated by confirmations |
| Analytics | `v_purchases`, `v_spending`, `v_stock_events`, `v_monthly_spending`, `v_monthly_consumption`, `v_price_history`, `v_additions`, `v_monthly_spending_with_estimates`, `v_task_completions` | What statistics read | Rebuilt from the layers above |

Charts must read the views, not the tables, so the tables can change without breaking them.

### What's stored for each purchase

| Field | Where | Why | Source |
|---|---|---|---|
| Product name | `products.name`, `purchases.raw_name` | Identify the product, and keep the receipt's wording | Model, then person |
| Brand | `purchases.brand`, `products.brand` | Compare like with like | Person, then remembered |
| Barcode | `purchases.barcode`, `products.barcode` | Tell similar products apart; the strongest match | Photo of the product, typed, or printed on the receipt |
| Pack size | `purchases.pack_amount`, `pack_unit` | Fair comparison across sizes | Code from the name, or person |
| Price paid, currency | `purchases.price_cents`, `receipts.currency` | Price differences and savings | Model, converted by code. Currency is EUR unless changed |
| Purchase date, no time | `receipts.purchased_on` | Separate old prices from new | Model, converted by code |
| Store | `receipts.store` | Identify the chain | Model, then person. Typing offers stores from saved receipts (`GET /api/stores`) |
| Branch or address | `receipts.branch` | Compare by location | Model, then person. A tapped saved store fills in its address too |
| Price terms | `purchases.price_terms` | Separate normal, member, coupon and discount prices | Code from wording, or person |
| Category | `purchases.category` | Spending and consumption by type. Own names are listed in `categories` | Model suggestion, then person |
| Quantity, unit | `purchases.quantity`, `unit` | Consumption | Model, then person |
| Expiry and production dates | `purchases.expires_on`, `produced_on` | Reminders, waste | Person |
| Note | `purchases.note` | Anything else | Person |

The price per kg, litre or piece is calculated in `v_price_history` as `cents_per_base_unit`.

### Stock events

| Reason | Change | Meaning |
|---|---|---|
| `bought` | Positive | Added when a receipt is saved |
| `used` | Negative | Consumed |
| `thrown` | Negative | Wasted or disposed of |
| `corrected` | Either | A count was wrong |

Discounts and lines marked "Keep in stock: no" count as spending but create no stock. Use is taken from the earliest expiry first.

### Currency

A home has one currency: `settings` key `currency`, default EUR. `receipts.currency` is always set from it; a receipt a phone sends in another currency is refused (`422 other_currency`). It can change only until the first receipt or priced addition, because later changes would relabel stored cents. Foreign receipts are not converted.

### Country

`settings` key `country` (`details.COUNTRIES`, or `other`) sets the currency and how receipts are read: `server.receipt_country` gives the reader the receipts' language and whether dates are written day first, so `07/11/2026` becomes `2026-11-07` in Germany or Britain and `2026-07-11` in the USA. The language goes into the sorting prompt (`receipts.sort_prompt`; the German one is unchanged and measured). After reading, names are translated when the receipt's language differs from the reader's, and shown in the reader's language; the raw line keeps what was printed. With no `country` saved a home reads as before: Germany for EUR, `other` otherwise (read as printed, names translated for English readers).

The country also decides which children's check-up schedule is filled in. A schedule is data, one file per country in
`household/checkups/<code>.json` (the lines per list, the age windows, the printed-code pattern and the booklet aliases),
and `kids.pack(country)` is the only gate: code never names a country. Germany is the only file so far. A country with no
file gets no schedule at all, because one country's dates would be wrong for another. A child keeps the country their
lines came from in `people.checks_country`, so a family that moves on keeps reading its own booklet.

### Privacy and storage

- **Photos:** the server holds a photo, of a receipt or a child's booklet page, in memory while reading it, then drops it. A booklet page leaves no fingerprint and no raw output, only the dates a person saves. It's never written to the database, disk or backups. PDFs and iPhone photos are converted in memory too, on every system. For a receipt or a booklet only a PDF's first page is read; a plan's PDF (Import a plan) is read page by page, in memory too.
- **Training data (ML8, opt-in, off by default):** with *Keep receipt photos for training* on, a scanned receipt photo waits in memory (`training.Held`, at most 10 photos or 100 MB, forgotten on discard or restart) and is written to `data/training/receipts/<receipt id>.<jpg|png|heic|webp>` only when the receipt is confirmed, beside `<receipt id>.json` built from the confirmed form (store, branch, date, total in euros, items with printed name, price, quantity, barcode). A correction moves both to the new receipt id; a deleted receipt deletes them. Never for a PDF, a discarded scan or a child. The folder sits outside the database, so backups, the move-out file and CSV exports never hold a photo. Ask's ✓ / ✗ live on `requests.checked` (`right` / `wrong`), `meant` (the action chosen after ✗, or empty for *Not sure*) and `checked_at`, only on a grown-up's own rows; Delete everything collected clears those columns and the photos, keeping the questions and receipts.
- **Fingerprint:** a SHA-256 hash of each photo spots repeats. The photo can't be rebuilt from it.
- **Trade-off:** with no stored photo, an old receipt can't be re-read by a better model, and a wrong entry can only be checked against the paper. The raw model output stays as text.
- **Everything stays on this computer** unless someone downloads a backup or CSV, a phone reads its calendar link on the home network (F4), or an admin chooses another computer for the AI (below), or links Home Assistant on the home network (H1: it reads a short summary with a token; no prices, medicine names or notes), or switches on a connected feature (P4: Tailscale access, Web Push), each listed under More → Settings → Connected features with what it sends.
- **Offline shopping list (P3):** over HTTPS, the phone's service worker keeps its last copy of `/api/shopping` and the few answers the list needs to open (`KEEP` in `web/sw.js`), only on that phone. A tick made without a connection waits in the phone's storage with a random id and is sent later; `done_ops` keeps each id so a tick sent twice counts once. Files shared to Yusri stay in the phone's cache until the page takes them as a receipt or a plan.
- **Web Push (P3, a connected feature):** each phone's subscription (`push_subscriptions`: the push service's address, the phone's public keys and `kinds`, what sends it a push), this home's VAPID key pair in `settings` (`webpush`), and which reminders went out (`push_sent`, kept 3 days). With *No content* a message carries nothing; with *With reminder text* the title is encrypted for that phone (RFC 8291) before it leaves. Switching the extra off deletes every subscription.
- **Calendar links (F4):** only the SHA-256 of each link's token, in `calendar_feeds` (migration 68). A backup therefore
  carries no working calendar link. The copy `db.create` saves before it migrates is from before that change and still
  holds the old links in plain text; it is a file in `data/backups`, kept on this computer, and is the one place they remain.
- **Sign-in and personal PINs (P1):** each signed-in device as the SHA-256 of its token in `sessions`, with an end date 30 days on (12 hours without Stay signed in; a new PIN keeps the end it had, and in a home without PINs an open page renews it once a day); the token itself only lives in the device's HttpOnly cookie. A personal PIN is an scrypt hash with its salt on `people.pin`, and what a child may change a list on `people.may`. Backups carry all of it, so a restored home keeps its PINs. It guards against curious guests and children on the home Wi-Fi, not attackers: plain HTTP can be read on the network.

### What goes where: the AI server

By default every AI call goes to Ollama on this computer (`127.0.0.1:11434`). An admin may choose an AI server on the
network (`settings` keys `ai_where` = `here` or `other`, `ai_other` = `http://host:port`, `model_other`). Then:

| What | Goes to the AI server | Stays here |
|---|---|---|
| Receipt, booklet and bin-calendar photos | Yes, in the request, unencrypted over the home network | Never written to disk, as before |
| Typed requests and the code-built page summary for advice | Yes | The request and its outcome in `requests` |
| The database, backups, names, prices | No | Yes |
| Check every minute | `/api/version`, `/api/tags`, `/api/show` | The result, in memory |

- Only home addresses are accepted (`hosts.home_url`): private and link-local IPs, `.local` names, router names
  without dots, `HOUSEHOLD_HOSTS` entries, and a name only if every address it resolves to is a home one. The check
  every minute resolves the name again and sends nothing if it now points outside the home.
- The server is saved only once a check of it answers (`try_server`). Its model is `model_other` if a person chose
  one there, else `models.pick_there` from what is installed there; this computer's own model stays the fallback.
- `Reader.send` tries the AI server first (3 s to connect). If it doesn't answer, the call goes to this computer's
  model, the computer counts as away for 60 s (so a receipt's later steps don't each wait), and the answer carries
  `ai: {host, model, fell_back: true}`, which the page shows. A 404 for the model there raises `other_model_missing`:
  never a silent swap. Any other answer from 400 to 499 means the server is there and refused this call (a question
  longer than its context): it does not count as away, and the call is not sent to this computer, which would refuse
  it the same way.
- Every text call asks for the context it needs (`receipts.context_for`, PLAN-D4): 4096 tokens when it fits, as
  every measurement here used, else 8192, the largest. Tokens are estimated at 3 characters each, on the safe side.
  A call with a picture keeps 4096. Ask's facts for an answer it writes are cut to what the prompt, the guide and
  the question leave of the 8192 (`ask.fit_facts`): the longest line is halved at a list item and ends in
  "… (more not listed)", so every page keeps its line.
- `requests.ai_host` and `extractions.ai_host` (migration 26) record `here` or `host:port` for every call, and
  `requests.model` / `extractions.model` the model that actually answered, so accuracy and speed can be compared per
  computer. The reader log names both too.

### Backup and restore

**More → Settings → Data and backup → Make a backup** copies the live database safely to `data/backups/` (`household-<time>.db`). The first request of each day makes an automatic one (`household-<time>-auto.db`), and the last 10 of both are kept (`backups.KEEP_BACKUPS`), or 3, 5, 20 or 30 when an admin chose so (`settings` key `backup_keep`, `PUT /api/settings/backup-keep`, which removes the oldest beyond it at once). `POST /api/backup/clean` (admins, Clean up backups) keeps the newest `household-*` backup and the newest `before-migration-*` copy and deletes the rest; the second folder is never touched. The daily backup is skipped when any backup was made that day, so a clean-up doesn't bring a second one back at once. `household/storage.py` measures the folder for Storage and Ask (`GET /api/storage`): database, backups, copies before updates, other files and the disk's free space, with paths from the running app; in Docker the folder on the computer comes from `HOUSEHOLD_DATA_HOST` or the container's mount table. Before `db.create` applies any migration to a database that has a version, it writes `before-migration-v<old>-to-v<new>-<time>.db`, which rotation never removes. An optional second folder (`settings` key `backup_copy_folder`, set by an admin) gets a copy of each backup, rotated the same way; the outcome or the error (`folder_missing`, `not_allowed`, `copy_failed`) is kept under `backup_copy_status` and shown on Data and backup. A missing folder is never created. To restore, stop the app and replace `data/household.db` with a backup file. A test proves a backup opens with its data intact. Every page keeps its data in that one file, including settings (`settings` rows such as `waste` and `kids`), so a new page needs nothing extra to be backed up. Only the browser's own choices stay outside it: `localStorage` keys `lang`, `theme`, `mode`, `tabs`, `order` and `person`. `data/exports` is rewritten on start.

## Features

### Changing a stock item

`PATCH /api/stock/{id}` serves the Stock tab and the Products screen, which also lists used-up products through `GET /api/products`. It runs in one transaction, so a refused change leaves nothing half saved.

| What changes | Where it goes |
|---|---|
| Amount | A new `corrected` stock event. Added stock takes the latest batch's date |
| Expiry date | `lot_dates`, keyed by the batch's stock event. It overrides the date in `lots_left`, and the purchase stays as it was |
| Name in the stored language | `products.name`. The old translation goes and a new one is requested |
| Name that's a translation | The `names` row only, marked `person` |
| Category, unit, note | `products`. Past purchases keep their category, so statistics don't move |
| Brand, barcode, pack size | `products`. A barcode already on another product is refused. Purchases with their own value keep it. A pack size set here comes first when the product is looked up. Taken away here it means single pieces: the product's number goes into the setting `single_pieces`, and packs on receipts no longer answer for it (`household/packs.py`) |

A price can't change here. It belongs to a receipt, so it changes through **Correct this receipt**. Statistics' "medicines expiring" list still reads purchase dates.

### Purchases screen and corrections

`GET /api/purchases` joins `v_purchases` and `v_additions`, newest first, with the expiry date in force from `lot_dates`: the newest 2,000 lines, or with `offset` all the ones after so many. `GET /api/purchases/totals` counts and adds up every line. The page searches and filters itself, draws 300 at a time, and asks for the older lines only when a search, a filter, an older period or *Show more* needs them. No cell is edited directly.

| Line | Where a change goes |
|---|---|
| From a receipt | `PUT /api/receipts/{id}`: the receipt is voided and a corrected one saved |
| With no receipt | `PUT /api/additions/{id}`: a new row keeps the original date, the old one goes in `additions_voided` with `replaced_by`, and its stock event is reversed |

`additions` stays append-only, and `v_additions` leaves out voided rows, so statistics follow the current version. What was already used stays used, and stock stops at zero if a correction goes below what was used. Deleting records `deleted` in the same table and reverses the stock.

### Calendar and tasks

The Home Next up card uses GET /api/next-up. The route requires a signed-in session, applies pin.own and the existing calendar visibility rules, and sets Cache-Control: no-store. household/schedule.py applies the household timezone, recurring-date clamping and DST round-trip checks. It returns only the selected event and active owner names; all-day events are excluded. This calculation performs no writes and makes no model or internet request.


Plans change, so `events` and `tasks` can be edited, and removing one only marks it. Each time a task is done, an append-only row goes into `task_completions`, which feeds "tasks done per person" through `v_task_completions`. Undo on a task ticked by mistake adds a row to `task_undos` for its last completion (migration 38), opens the task again on that completion's due date, and the view leaves undone completions out. `agenda` lists completions under `done` on the day they were due, or for an undated task the local day it was ticked.

```mermaid
flowchart LR
  A["Task: book the dentist"] --> B["A person books it"]
  B --> C["Booked: add date and time"]
  C --> D["Appointment on the calendar"]
  C --> E["Task completed"]
```

| Rule | Detail |
|---|---|
| Repeats | Daily, weekly, monthly or yearly. Worked out when shown, so one row covers every date. The 31st falls on the last day of shorter months |
| Editing a repeat | Changes every date in the series |
| Repeating tasks | When done, the task moves to its next date after today |
| Filter by person | `db.for_person`: that person's plans, the whole family's, and, for a parent, those of every child with a Children list (people with `born_on`), so both parents see the same. A child sees their own and the family's. The same rule serves Home, the calendar filter, routines and Ask |
| Live screens | Each request that writes to the database bumps a counter. `GET /api/changes` returns it with a start id, every phone asks every 10 seconds and when it comes back into view, and Home, Calendar, Routines and Children redraw in place on a change. Not while a box has focus, a dialog is open or Ask's answer is showing. Children's reminders are only rewritten on a real change and keep their language, so reading doesn't count as a change |
| Times | Local time, stored as `HH:MM`, with no timezone |
| Calendar files | `.ics` export, and import through Import a plan (below), as plain files. Importing the same file twice marks every row already saved. The one-step `POST /api/calendar/import` stays for a page opened before the update: it skips UIDs already saved |

#### Calendar on the phones (F4)

`calendar_feeds` (migration 29, hashed by 68) holds one row per link: person, the SHA-256 of the token, whether bins, imported plans and alerts go in, who made it, when it was last read, and `revoked_at`. The token itself is kept nowhere, the same way sessions and trusted devices are kept, because a backup is a plain copy of the whole database: it is shown once when the link is made and an admin issues a fresh one for whoever needs it again. `feeds.build` makes the `.ics` fresh on each read:

| Part | Rule |
|---|---|
| Who sees what | `db.for_person` of the link's person, the same rule as the Calendar filter. A child's link has no events or tasks when their Calendar level is hidden, and no bin days when Bins is hidden (`pin.levels`) |
| Entries | Events from a year back (and repeats still running) with RRULE; open tasks with a due date as all-day "To do:" entries; bin days of the chosen bins from a week back, one entry per day, if bins are on and the link is for one of the people who put them out (or nobody is chosen), ringing at the bin settings' Phone alert. Imported events and tasks are left out if plans are off; bin reminder tasks if bins are off |
| Times | Floating local times, as Yusri keeps them; all-day entries with an exclusive DTEND. `UNTIL` matches DTSTART's kind |
| Alerts | VALARM DISPLAY from `feeds.trigger`: an entry's own `alert` first (migration 38: minutes before the start, a whole day starting at midnight, so `-480` is 08:00 that morning; `none` for silence), else the link's: `-PT1H` for a time, `-PT6H` (18:00 the evening before) for a whole day. Only the phone rings them |
| Refresh | `REFRESH-INTERVAL` and `X-PUBLISHED-TTL` of an hour |
| Access | The token is the key (the phone's calendar can't send a PIN); `/api/feeds*` needs a signed-in person once anyone has a PIN (P1); a child needs Calendar: see, and everyone but an admin lists and makes only their own links. A link taken back answers 404 |

#### Import a plan (F1)

`household/imports.py` reads a file the family brings into rows of one shape (`row()`): title, `starts_on`, `ends_on`, times, place, note, the line it came from (`source_text`), a `kind` and `flags` (`no_date`, `end_before_start`). CSV and TSV columns are found by their header words in English and German; dates such as `14.03.2026`, `14.3.26` or `14.03.` are read by code. `.ics` goes through the calendar reader. The kind comes from words (closed, bring, deadline, appointment, repeat, else event); nothing calls the AI.

```mermaid
flowchart LR
  A["File: CSV, TSV, .ics"] --> B["Rows with source line and kind"]
  B --> C["Compare with the last import of the same source"]
  C --> D["Review: choice and person per row"]
  D -->|Save| E["One transaction: events, tasks, routines"]
  E --> F["imported_rows: what each row became"]
```

| Rule | Detail |
|---|---|
| Tables | `import_sources` (name, unique ignoring case; one person in `person_id`, or several as `for_ids` ",1,2,", migration 41; presets as JSON) and `imported_rows` (source, `row_hash`, UID, title, date, kind, choice, and the event, task and routine it became; `removed_at`) |
| Same, changed, new | Same: the fingerprint (title, dates, times and place) matches a saved row. Changed: the calendar UID matches, or the title matches a saved row whose fingerprint isn't in the file. New: neither. Same rows preset to Skip |
| Gone | Saved rows nothing in the file matched. Ticked ones are undone: their event and routine are marked removed, their open task removed |
| A changed row | Saving it undoes what its earlier version became, then saves the new choice |
| Reminder | A task titled "Arrange care", "Bring" or "Reminder" plus the title, in the saving person's language, due `lead` days before (0 to 90) |
| Several days | An event with an end date becomes a daily repeat until that date |
| Routine | One weekday, the start date's, from the start date until the row's end |
| Checks | Each entry is built through the same request models as a typed one; a failure names the row and saves nothing |
| Routine | Only from a daily (every day) or weekly (the start's weekday) repeat; a monthly or yearly row is refused (`row_N_routine_weekly`). Only daily and weekly repeats get the kind `repeat` |

#### PDFs and photos (F3)

```mermaid
flowchart LR
  A["PDF or photo"] --> B{"Text on the page?"}
  B -->|yes| C["Code: every date, range, weekday, time"]
  C --> D["AI: the page and code's dates → rows"]
  D --> E["Code checks each row's dates against the page"]
  C -->|no AI| F["One row per date, its line as title"]
  B -->|scan or photo| G["AI copies each dated line"]
  G --> H["Code checks the date against that line"]
  E --> I["Review, as for a table or calendar"]
  F --> I
  H --> I
```

| Part | Rule |
|---|---|
| Steps | `POST /api/imports/pages` (how many pages, which have text), `POST /api/imports/page` once per page (the page shows "Reading page 2 of 4"), then `POST /api/imports/review` with every row, which rebuilds each row in the import shape (`imports.clean`) and compares it with the last import of the source. The file is sent with each step and never kept. At most 40 pages and 5 MB |
| Dates by code | Numbers (`14.10.2026`, `14.10.26`, `14.10.`, `2026-10-14`, `14/10/2026`), month names in English and German (`14. Oktober`, `Oct 14th`), ranges with a dash or bis/to (`23.12.–02.01.`, `14.–18.10.`, `23. Dezember bis 2. Januar`), a weekday before a date, calendar weeks (`KW 42`, Monday to Friday) and times (`19:30`, `9.30 Uhr`, `15–18 Uhr`, `17:00 bis 18:30`). A month in figures needs two digits or a dot after it, so `1.5 km` and `9.30` are not dates |
| Year | A printed year wins. `2026/27` (or 2026 and 2027 both printed, or the words school year or KITA year) means August to December 2026 and January to July 2027. One printed year is used for every date without one. Otherwise the next such date from 60 days back. A range whose end is before its start ends the year after |
| AI rows | Fixed schema: title, starts_on, ends_on, times, place, note, kind, line. The page's text (up to 3,500 characters) and code's dates with their lines are given. A row whose start or end isn't among code's days of that page is flagged `not_in_file`; a matching date's `wrong_weekday` carries over; a date no row uses comes from code as `only_code`. All three are preset to Skip. A row on a date where code read a range takes code's end date and is flagged `end_from_code`, shown but not skipped; if the AI's own end was on no line, `not_in_file` stays too |
| Without the AI | When the AI is off, away or fails on a page with text, code's rows are used: the line without its date, weekday, times and joining words is the title |
| Scans and photos | The AI copies each dated line; code reads the date from that line and flags `not_in_file` if it differs. Every row is flagged `photo`. Needs the AI (503 `model_unavailable` otherwise) |

#### Calendar files from phones (F2)

`calendar.from_ics(text, today)` reads what phones and calendar programs write, by code:

| Part | Rule |
|---|---|
| Files | Several in one request (at most 20, 20 MB together), or a `.zip` (at most 100 calendar or table files, 20 MB unpacked, read with a cap whatever the archive claims). An entry with the same UID in two files comes once |
| Time | UTC (`Z`) and `TZID` (IANA names, and Outlook's Windows names for the zones a family here meets) become local time, the zone in `TZ` or else the computer's. An unknown zone is read as local. `tzdata` ships the zone list, so Windows works too |
| End | An all-day `DTEND` is exclusive, so a one-day entry has no end date and a holiday ends on its last day. `DURATION` is read when there is no `DTEND` |
| Skipped | Lines inside `VALARM` and other parts of an event; `STATUS:CANCELLED`; entries with no title or start |
| Repeats kept | `FREQ` daily, weekly, monthly or yearly with `INTERVAL=1`, no `EXDATE` or moved dates, and `BYDAY`/`BYMONTHDAY`/`BYMONTH` only where they say the start's own day. `COUNT` becomes the last date. Weekly on several days becomes one weekly event per day (UID `uid#WE`). A monthly 31st or a yearly 29 February is expanded instead, as the app would move it to a shorter month's end |
| Repeats expanded | Everything else that `expand()` knows (`INTERVAL`, `BYDAY` with ordinals such as `2TU` or `-1FR`, `BYMONTHDAY`, `BYMONTH`, `COUNT`, `UNTIL`, `EXDATE`, `RECURRENCE-ID`) becomes single dates from 30 days back to 366 days ahead, at most 400, each with UID `uid#date` so a second import matches them. A moved date comes as its own entry |
| Unknown rules | `BYSETPOS`, `BYWEEKNO`, `BYYEARDAY`, hourly rules and the like: the first date, flagged `repeat_unread` |
| Calendars | Each row carries its calendar: `X-WR-CALNAME`, else the file name without folders and ending. `info.calendars` lists each with its row count, in file order |
| Past | An entry that ended more than 30 days ago (365 with `past=year`; a repeat by its `until`) is left out and counted (`info.past`). On a later import, earlier rows that are past and no longer repeating are not listed as gone |


`events.priority` and `tasks.priority` are `high`, `normal` or `low`, default `normal`. A booked task passes its priority to the event. The page does the ordering, so the stored rows and Ask Yusri's lists aren't changed by the choice.

### Routines

```mermaid
flowchart LR
  A["routines: the rhythm"] --> C["household/routines.py"]
  B["routine_ticks: one row per ticked time"] --> C
  C --> D["Home checkboxes"]
  C --> E["Month view and Statistics"]
  C --> F["Ask Yusri answers"]
```

| Rule | How it works |
|---|---|
| Who | A child's routine shows for every parent (`db.for_person`) |
| Due | The weekday is chosen, the day is between the start and end dates, and the week fits: `all`, `other` (counted from the first week) or weeks of the month such as `1,3` |
| Times a day | `routines.slots` lists named times as JSON. With none, there's one time under the empty name |
| Done | Only a row with `done = 1`, one per date and time. Unticking keeps the row with `done = 0` |
| Percentage | Done times on planned days, out of planned times so far. Times ticked on unplanned days are counted apart as extra |
| Time spent | Done days, including extra ones, times the duration |
| Planned days in a row | Days with every time done, counted back from today, and today doesn't break it |
| Removing | Sets `removed_at`. Ticks stay |

Editing a routine's days changes how past days are counted too, because the rhythm isn't versioned.

### Routines file

`data/exports/routines.json` is rewritten after each routine change, through a side file so a crash can't leave half a file. It holds every routine, removed ones too, with its plan and ticks, and people by name so it still means the same on another computer. `/api/export/routines.json` downloads it, and `/api/export/routines.csv` gives one row per planned time and extra tick. `/api/import/routines` only adds: a routine with the same name and start date is merged, and for one date and time the newest tick stands. The file is on the same disk as the database, so it protects against a damaged database, not a lost computer, until a copy is kept elsewhere.

### Children

```mermaid
flowchart LR
  P["people.born_on"] --> K["household/kids.py"]
  C["child_checks: one row per line"] --> K
  G["child_check_log: each done date, append-only"] --> K
  B["Booklet photo, in memory only"] --> M["Local model: check, age, date"] --> K
  K --> T["tasks: one reminder per line"]
  K --> V["Children page"]
```

| Rule | How it works |
|---|---|
| Schedule | `kids.SCHEDULE` holds the standard lines with code, English and German name, age window and repeat. Vaccinations are one line per dose: series code and number, such as `6F1` or `MMR2`. Adding a child copies the chosen lists into `child_checks`; a code already there, even removed, isn't added twice |
| Ages | `3d`, `4w`, `6m`, `12y`, counted from `people.born_on`. A month on a shorter month's end lands on its last day. Own lines can use `from_on` and `until_on` dates instead |
| Repeat | `every_months`: done sets `last_done_on`, and the next window opens that many months later with the same length |
| Correcting | `POST /api/kids/items/{id}/done` with `replace: true` changes or empties a saved date: `done_on` on a one-off line, `last_done_on` on a repeating one, without counting another time. A new date is still added to the log |
| State | `done` with a done date, `missed` when the window ended, `due` inside it, `book` once the reminder date passed, otherwise `later`. Worked out on each read, never stored |
| Reminder | One task per line in `child_checks.task_id`, or one per visit for vaccine doses whose windows open the same day, titled with every dose still waiting, due `remind_days` (or the family's `settings.kids.lead_days`, 90) before the window. A past reminder date makes it due today. A reminder still to come moves when dates or lead change. Done closes it, removing removes it, and a task a person closed stays closed |
| Booklet photo | `POST /api/kids/read` sends the photo to the local model once and keeps nothing. The prompt follows the home's country (`kids.booklet_prompt`): Germany has its own, measured on real booklets; any country with no file is read as printed, in its own language and alphabet. The model copies the name, birth date and each dated line: code, printed window, done date, vaccine names and handwritten marks. `kids.parse_page` cleans it: dates such as `24.9.25` or `14-7-26` become ISO and an unreal one is dropped; a printed window stays apart from a done date. With a country file only its own codes count, `UZ2` or `Z2` become `FU1B`, and `kids.VACCINES` maps sticker names to series (Hexyon is `6F`, Priorix-Tetra is `MMR` and `VZ`, a handwritten B is `MB`). Without one the printed label is kept exactly as it stands and becomes the line's name, no alias, brand name, series or closer second read is applied, and the family places each row on the review screen |
| Matching | `POST /api/kids/{id}/match` turns a page into proposals for that child: a window for a line, a done date for a check-up, or a dose. Doses go in date order to the next open dose of their series, and a date already saved for that series isn't offered. A date before the birth or in the future is flagged and unticked, and another name or birth date warns. Only a person's Save the dates writes anything, through the same done and window calls as by hand |
| Removing a child | Clears `born_on`, marks the lines removed and removes open reminders. The person and the log stay |

### Bin collection

```mermaid
flowchart LR
  F["Calendar PDF or photo"] --> R{"PDF drawn with bin pictures?"}
  R -- yes --> C["waste.read_pdf: code, exact"]
  R -- no --> M["Reader.read_waste: local model"]
  C --> V["Review: a person ticks, changes, adds"]
  M --> V
  C -. optional .-> K["AI check: model reads each month picture"] -.-> V
  V --> W["waste_pickups: one row per bin and day"]
  S["settings.waste: company, bins, colours, person"] --> T["waste.sync_tasks"]
  W --> T --> A["tasks: one per day, due the day before"]
```

| Rule | How it works |
|---|---|
| Reading a PDF | `waste.read_pdf` uses pdfium, no model. Month names (full German or English) head the columns, a day number at a column's left starts a row, and each image's centre gives its column and the nearest row. The image's colour is the middle value of its coloured pixels, matched to the nearest bin colour in the settings. Further than 90 from every bin, it's offered as an unknown colour. A printed weekday that doesn't fit the date flags the row. The year is the first `20xx` on the page |
| Reading a photo | `POST /api/waste/read` with an image, or a PDF code can't follow, asks the model for each day and its bins by name or colour, plus the month and year printed on the page. `waste.parse_reading` gives each a real date (a lone day number takes that month) and one of the family's bins, by name stems or by colour word, or marks it unknown |
| AI check | `POST /api/waste/check` cuts a PDF into one picture per month with `waste.month_pictures` and asks the model about each, with the month known from code. `waste.compare` returns where it agrees, what it missed and what only it saw. Nothing changes until a person saves |
| Saving | `POST /api/waste/pickups` adds checked rows not already there. `replace` first removes coming rows between the first and last date of the new calendar. Hand-added rows have source `hand` |
| Reminder | `waste.sync_tasks` keeps one open task per coming day that has a chosen bin, due the day before, titled with the chosen bins in settings order, for `waste.who(settings)` (`person_ids`, or an older single `person_id`; one person is `person_id`, several are `for_ids`, none is the whole family). It runs after every waste change. A day whose bins are all unchosen or removed loses its task, and choosing the bin again brings it back. A task a person ticked stays closed. Titles keep their language and are only written on a real change |
| Changing | `PUT /api/waste/pickups/{id}` moves a row and closes its old reminder unless another bin still needs it. `DELETE` marks it removed |

### Reminders

Reminders are worked out fresh from stock each time, in code, so they need no AI and are never stale. Each lot still on the shelf with an expiry date is checked against its category's warning days. Use is taken from the earliest expiry first, so a reminder stops once that lot has been consumed.

| Category | Warn this many days before |
|---|---|
| Food | 3 |
| Drinks, other | 7 |
| Medicine, hygiene, household | 30 |

While Yusri is closed, a phone hears of tasks and appointments through its calendar link (F4), whose entries carry an *Open in Yusri* link (`/?open=task-<id>`), or, with the Web Push extra, from a minute's check in code (`routes/push.py`): what each phone chose: the day's list once between 7:00 and 21:00, each task's and appointment's own alert (an appointment with a time and none: an hour before), and the bin days at the bin alert (none: 18:00 the evening before), each once per phone.

These can be changed under **More**. `reminder_actions` records snoozes and dismissals. Dismissing a warning lasts until the item expires, and it then comes back. Dismissing an expired item is final.

### Shopping plan

#### Learned from your receipts (ML1, ML2)

The whole learning path, from confirmed data to a model switched on, is in [How Yusri learns](LEARNING.md).

`household/learn/matcher.py` learns from every confirmed, not voided receipt line (printed name, shop, product, category; deposits left out):

| Part | Rule |
|---|---|
| Features | Letters cleaned (case, accents, punctuation), each word's 2, 3 and 4 letter pieces with its edges marked, TF-IDF (smoothed IDF, log term counts), normalised |
| Answer | Cosine similarity to earlier lines sharing a piece; the same shop adds 0.05 to break near ties. The best product's top score must be at least 0.55 and 0.08 ahead of the next product. Its reason counts the sure earlier lines, from the same shop if any |
| Matcher | On a scanned line not already known by its exact printed name: the learned product goes first among the suggestions, with `learned` = product, count, shop. A person taps it |
| Categories | `Reader.sort` asks `know_category` for each name first; names it settles skip the AI, and the call is skipped when all are settled (`draft.sorted` counts both). Deposit words are applied afterwards and win |
| Retraining | The model is rebuilt when the number of purchases, the newest purchase or the voided receipts change: milliseconds for a family's history |
| Switch | `settings.learned` = `{"matcher", "categories"}`, both off by default, set by an admin. `GET /api/learn` shows the time-split test: learned from the older 80% of lines, tested on the newest 20%, right and wrong-while-sure for the matcher, today's matching (the same printed name seen before, else `similar.py`) and the categories |

#### How sure it lasts (ML4)

With **How much to keep: How sure it lasts** (`settings.shopping.method = "sure"`), `household/learn/forecast.py` plans each always-keep product with at least 3 uses in 120 days:

| Step | Rule |
|---|---|
| Pace | Croston's method, SBA variant: the size of a use and the gap between uses are smoothed separately (alpha 0.15), and pace = (1 − alpha/2) × size / gap |
| How sure | 400 replays of the product's own gaps and sizes (seeded by its id, so the same look gives the same answer), starting after what is left of a gap since the last use. Quantity = the 90th percentile of use until the next trip, minus usable stock. "Lasts until" = the day stock runs out in only 1 replay in 10 |
| Line | Reason `sure`, the pace per week and the "lasts until" date, kept on the list line (`shopping_items.pace_per_week`, migration 31) |
| Market | The line's market (`shopping_items.market`), remembered for the product (`products.market`, migration 40); without one, where it was bought most, counted from `purchases` and `receipts.store` each time the list is read |
| Fallback | Fewer uses: the plain reserve for that product |
| Backtest | `household/learn/backtest.py` (and `proof/backtest_shopping.py` on a copy) replays each day with the real uses and throw-aways: both methods buy on shopping days from what was known before, and it counts days a wanted product had run out, items bought and trips. "How sure" is recommended only if it runs out less without buying more than 10% extra |

The plain way stays the default until the backtest on the family's history says otherwise.

The goal is as few trips as possible. `household/shopping.py` works this out in code, with no AI, so the one button is instant and works with the model off.

```mermaid
flowchart LR
  A["Used events, last 4 weeks"] --> B["Pace per day"]
  C["Stock still good on the next trip"] --> D["Days of cover"]
  B --> D
  E["Next shopping day, plus reserve"] --> F["Quantity needed"]
  B --> F
  D --> F
  F --> G["Shopping list, with the reason"]
  H["Person: Always keep, level"] --> F
```

| Step | Rule |
|---|---|
| Pace | Quantity used per day over the last 28 days. Needs at least 3 uses over 7 days, or only the level applies |
| Usable stock | Only what will still be good on the next shopping day |
| Quantity | Pace × (days to next trip + reserve) − usable stock, rounded up |
| Next trip | The next shopping day after today. On the day itself, a week away |
| A person's choice | `products.buying`: only `regular` (Always keep) is listed. `one_off` (Only once) never is. Empty means undecided |
| Level | `products.reorder_at`, 1 by default. Listed when usable stock is at or below it, for what's missing and at least 1 |
| Undecided | Used up in the last 30 days with no choice: asked once on the Shop tab. Thrown-away stock isn't asked about |
| Left out | Medicines, always. An item removed with ✕ comes back the next time the list is made, if it's still needed |
| Making the list | Open suggestions the plan no longer supports become `removed`. Items people added, and ticked items, stay |

For bread used every 2 days, with 1 loaf left, 7 days to the next trip and 1.5 days of reserve: 0.5 × 8.5 − 1 = 3.25, so buy 4.

**This depends on people tapping Used.** Stock nobody marks as used looks like stock that lasts forever.

| List state | Meaning |
|---|---|
| `open` | Still to buy |
| `ticked` | In the basket. Stock doesn't change yet |
| `bought` | Closed by a receipt, or added to stock with no receipt |
| `removed` | Taken off the list |

`shopping_items` is working data and can change, unlike `purchases`. Rows are kept with their outcome, so how many suggestions were bought or removed can be measured.

### Statistics

#### What stands out (ML7)

`household/insights.py`, all code:

| Check | Rule |
|---|---|
| Price jump | Per product and shop, the latest unit price (before discounts) in the last 60 days against at least 5 earlier ones: robust z-score from the median and the median absolute deviation (×1.4826, never under 2% of the median), flagged at \|z\| ≥ 3.5 and a change of 10% or more |
| Duplicate | Two receipts not voided, same shop (any case), same total, at most a day apart, with different photo fingerprints, and not one correcting the other |
| Shelf life | Per product, the median days from buying (receipt date or the addition's day) to best-before, from 3 or more packs (1 to 3,650 days). A scanned line already known by name, with no date and a positive price, gets that many days from the receipt's date and `expiry_guess` |
| Often thrown | In 180 days, thrown at least twice and 30% or more of what was bought, from `stock_events` |

Each finding has a key (`price:<purchase>`, `duplicate:<a>:<b>`, `thrown:<product>:<month>`), so ✕ (`insights_dismissed`) hides that one only; a product thrown away again next month comes back. A finding is new for 14 days after what caused it, and Home's card counts the new ones.

The **Statistics** screen reads the views through two routes, and the page only draws what it's given. The AI plays no part.

```mermaid
flowchart LR
  A["Period and filters in the page"] --> B["/api/analytics: household/analytics.py"]
  A --> C["/api/stats: statistics_for in server.py"]
  B --> D["v_spending joined to purchases"]
  C --> E["The other views"]
  D --> F["Figures, comparison, breakdown, what stands out"]
  E --> G["Prices, use and waste, tasks"]
  F --> H["Same breakdown as CSV: /api/analytics.csv"]
```

`/api/analytics` answers one question: this **measure**, by this **group**, for these days, with these filters.

| Part | Choices | Rule |
|---|---|---|
| Measure | spent, saved, items, receipts | Spent adds `price_cents`, including discounts as negative lines. Saved adds `purchases.discount_cents`. Items counts lines priced above zero, so a discount line isn't an item. Receipts counts distinct receipts |
| Group | category, store, product, month, week, weekday, person | Week means the Monday it starts on. Weekday runs 0 for Monday to 6 for Sunday. Months and weeks list every step, so a gap with nothing bought still shows |
| Filters | store, category, person | Applied to every figure in the report, and bound as parameters |
| Period | `first` and `last` | With no `first`, the period starts at the earliest purchase, so "all time" draws no empty years |

Measures and groups are chosen from the fixed lists in `household/analytics.py`. Anything else is refused with `422`, so a request can't reach the SQL. Spent, saved and items add up across a group's rows to the total, and a test holds that for every pair. Receipts doesn't, because one receipt can sit in several categories.

**The period before** comes from `previous_period`. A period starting on the 1st moves back by its whole months, keeping the same days, so 1 to 7 November meets 1 to 7 October and doesn't compare a week with a month. Any other period moves back by its own length. Rows by category, store and so on carry their earlier value. Rows by month or week don't, because those are already a timeline.

**What stands out** comes from `findings`: a change of 5 % or more, the largest category, the largest store when there's more than one, coupon savings, waste, and a weekly average for periods of 14 days or more. Code works out each one, and the page only words it, so a sentence can't state a number the data doesn't hold.

The trend on Overview groups by week up to 92 days and by month after that. Explore shows 50 lines at most, and the download has them all.

| Figure | Source | Rule |
|---|---|---|
| Spending, savings, items and receipts, by any group | `v_spending`, `purchases` | Current receipts only, including discounts as negative lines. Bottle deposit and money back for empties are left out, unless the family counts them in Settings |
| Price changes | `v_price_history` | Per kg, litre or piece when the pack size is known, otherwise per item. Needs two purchases |
| Used and thrown away | `v_monthly_consumption` | Quantities as people recorded them |
| Value thrown away | `stock_events` | The latest price by purchase date. Items with no price count as nothing. Follows the category filter, and is left out with a store or person filter, because a stock event records neither |
| Tasks done | `v_task_completions` | Per person |
| Medicines expiring | `v_purchases` | Within 90 days, from receipts only |
| Not in these totals | `v_monthly_spending_with_estimates` | Typed prices, estimates and items with no price, kept separate |

Months come from the printed purchase date for spending. Stock events, tasks and items added without a receipt are stored with a UTC time; Statistics and Purchases turn it into the home's own day (`db.home_day`), so something recorded just after midnight on the 1st belongs to the new month. The `month` and `day` columns of the views themselves are still the UTC ones.

"Last price" means the latest by purchase date, not the most recently scanned receipt, so scanning an old receipt late doesn't change it.

### Market data

Product and price lists a person brings as files. Yusri fetches nothing. **No list ships with the app, and nothing is imported by default** (0.1.174 stopped shipping the German product list, so a licence change never waits for an app release; 0.1.238 took the machinery for a shipped list out as well, Hadi's decision of 11 December 2026). There is no `household/basedata`, no `market.BUILT_IN`, no `source=builtin` and no first-start background import: a file reaches Yusri only as a person's upload (`source=upload`) or out of the folder a person puts files in (`source=folder`), and only a tap imports it. `tests/test_market.py::test_nothing_is_imported_by_default_and_no_dataset_ships` fails if any of that comes back, and `test_a_brand_new_home_starts_with_no_market_data` measures a fresh database answering with an empty base. The page shows where to get a list, with a button that copies the address (`navigator.clipboard`, falling back to a prompt, because plain HTTP has no clipboard); the family opens it in its own browser: the address is `DATA` in `household/routes/market.py` — the one place it is written — served as `data_url` in `GET /api/market`. Yusri never fetches it; nothing is added to `online.EXTRAS`, which lists what *Yusri itself* reaches over the internet (`tests/test_online.py` judges Python network calls, not a link a person taps), exactly as About's docs link works. A brought file is read, unpacked with xz up to `UNPACKED_MOST`, previewed, imported and removed as before. The data lives in its own tables and never enters receipts, purchases, spending or price history.

```mermaid
flowchart LR
  F["File: CSV, TSV, JSON, Excel<br>sent from the page, or in data/import"] --> R["read_table: header and rows"]
  R --> C["columns: guessed, then corrected by a person"]
  C --> P["plan: clean each row, count new, updated, unchanged, skipped"]
  P -- "a person taps Import" --> A["apply: one transaction"]
  A --> M[("market_products<br>market_prices")]
  A --> U[("market_undo: what the newest import replaced")]
  M --> X["compare: a product's last paid price beside each market's"]
```

| Table | Holds | Key |
|---|---|---|
| `market_products` | Barcode, name, a plain name for matching, brand, pack size, category, the date of the data | The barcode, or name + brand + pack size when there is none |
| `market_prices` | Price in cents, valid from and until, the date of the data | Item + market + kind (normal or offer) |
| `market_imports` | One row per import: file name, its SHA-256, counts, why rows were skipped, the names' language, when it was undone or removed | |
| `market_undo` | The rows the newest import replaced, as JSON | |
| `market_matches` | A person's answer that a market entry is, or isn't, one of the family's products | Product + market entry |

Rules, all in code in `market.plan`:

- A barcode has one spelling: spaces and leading zeros are dropped, and a wrong check digit means the row is skipped. Thirteen-digit codes starting with 21 to 29 or 02 carry a price or weight and are skipped. Codes starting with 20 and eight-digit codes stay, because discounters print them on their own brands.
- A newer row replaces the stored one, field by field: a blank never erases a value. A row older than the stored one changes nothing. The date is the row's own date column, else the date of the file, never later than today.
- The same item twice in one file: the fuller row is kept, the other counted as a duplicate.
- A price at or below zero is skipped. A price more than 3 times the stored one, or under a third of it, or above 1,000, is skipped unless a person ticks to include it.
- An offer is its own row beside the normal price and is ignored once its end date has passed. Offers that ended more than 8 weeks ago are deleted at the next import.
- An import is all or nothing. The newest one can be taken back exactly (`market.undo`): rows it added are deleted and rows it changed are restored from `market_undo`, except rows that only an import removed since had brought. Any older import can be removed: rows with `first_import_id` and `import_id` both that import (and, for products, `fixed` empty) are deleted; rows a later import changed or a person corrected stay. Either way the import gets `undone_at` and shows as removed. Only market tables change: `products`, `purchases`, `additions` and `stock_events` are never touched (`tests/test_market.py` checks).
- The names' language (`market_imports.name_language`, migration 46): told by an Open Food Facts file (the `product_name_xx` column the names came from), otherwise guessed by code from the words (umlauts and common German or English food words), the app's language when unsure; a person can change it before importing. `by_barcode` gives it to Stock → Add, which puts the name into the box of its language. A name corrected by hand has no known language.
- Price hints (`market.prices_for`): `/api/lookup` returns a barcode's market prices with the list's pack size (newest first, offers that ended left out, at most 6), never for a child. Each is one pack's price.
- A row a later file also has, unchanged or older, is written again unchanged with the later import's `import_id` (recorded in `market_undo` like any write), so removing the earlier import keeps it; the exact undo of the later import gives it back. `market_products.name_import_id` (migration 46) is the import that last brought the name, whose `name_language` the Add form uses.
- A person's own correction (`market.edit`, admins only, #15, migration 43): each field they changed (name, brand, pack size, category) is listed in `market_products.fixed`, with `fixed_by` and `fixed_at`. A later import keeps those fields as typed and still fills the others; undoing an import keeps them too, and an entry the import added stays when a person corrected it since. *Let files change it* empties `fixed`; the values stay until a newer file brings others. The key (barcode, or name + brand + size) never changes, so Same / Not the same answers stay.
- Price check (`household/pricecheck.py`, `GET /api/market/check`, and `check` in `/api/market/compare`): reads `v_purchases` (EUR, price > 0, no deposit) and `v_additions` (typed prices only), and the matched market prices; writes nothing. Typical = median per base unit of the last 3 purchases; best = lowest usable market price; gap × a year's amount ranks; the yearly saving uses normal prices only and is hidden under 2 €. Thresholds are constants at the top of the module and each has a test in `tests/test_pricecheck.py`.
- Which sign-in a push address belongs to (`household/push_devices.py`) is kept in the setting `push_signed_in`: the address and the sign-in as hashes, and when it ends. A setting and no column, for the same reason as below.
- How sure a match is (`household/price_levels.py`) is worked out on each opening, never stored. Only what was scanned to confirm is kept, in the setting `market_scanned`, and which pack size was taken over with *Same*, in `market_packs` (product and entry); it is a setting and no column, so the database version stays and an iPhone app that doesn't know it still takes the backup.
- Near names for Price check (`household/same_name.py`, `market.near`, `market.ask_about`): a product's names in both languages and as receipts printed them, against every entry with a price that still counts. Word by word: sounds written several ways are one (ä/ae, joghurt/yogurt, double letters), an ending or a wrong letter is forgiven, a word the till cut with a dot may stand for a longer one. Different things stay apart: "Apfel" is no "Apfelsaft", 1,5 % is not 3,5 %, zero is not classic, and two names that each have a word of their own never meet. Worked out in one pass per list and product and kept in memory, not on every opening. Answers are in `market_matches`; `market.refused` compares a refused entry by name, brand and size, because a new list may bring it under another key. `proof/bench_pricecheck.py` measures it.
- Comparing: the same barcode is the same item, unless a person said it isn't. An equal plain name is only a suggestion until a person answers. Prices are compared per kg, litre or piece when the last purchase and every market row share that unit, otherwise per pack.

An Excel file (`.xlsx`) is a zip of XML parts and may come from someone else, so it is treated as hostile: the parts' unpacked sizes are checked before anything is unpacked (at most 1 GB together, and no part may unpack to over 200 times its packed size), then openpyxl opens it read-only for the values Excel saved (no formula is worked out, no macro runs, no external link is followed). One sheet is read, the first unless a person picks another; rows stop at Excel's own 1,048,576 and columns at 200. Numbers become text the way the rest of the plan expects: whole numbers without a decimal point (barcodes), prices with two decimals, dates as `YYYY-MM-DD`.

A sent file is kept in `data/import/.uploads` between preview and import and deleted after the import. A file put into `data/import` by hand is never deleted.

## Maintaining

### Quality

The **More** screen and `/api/quality` show:

| Measure | Meaning |
|---|---|
| Line accuracy | Lines saved with no change to price or quantity, out of all lines |
| Reads, saved, discarded | How the pipeline is being used |
| Lines edited, added, removed | Where the model falls short |
| Receipts not adding up, no date, no store | Data to look at |
| Products in Other | Categories to tidy |
| Expiry before production, stock below zero | Impossible values |
| Items with an estimated price, items with no price | How much stock has no proven price |

To compare models or prompts, group `extractions` by `model` and `prompt_version`. Raise `PROMPT_VERSION` whenever the prompt or form changes, then run `proof/app_receipts.py` before and after. Adding a per-line category to the reading step once dropped accuracy from 72/74 to 22/74, and only this check showed it.

### Changing the pipeline

| To | Do this |
|---|---|
| Add a field | Add a new entry to `MIGRATIONS` in `household/db.py`, never editing an old one. Update the request model, UI, affected views and this document. Migration 54 adds a nickname to each person; account display APIs return that nickname and keep the full name for admin account management. Migration 55 makes the analytics views' `person` column the nickname too, so Statistics, Purchases and CSV exports never show a full name. Migration 56 keeps a routine's own picture in `routine_custom_icons` (deleted with the routine). Migration 57 adds `waste_icon_occurrences`, which nothing uses since its importer was taken out again. Migration 58 adds `people.prefs` (a person's own settings as JSON, so they follow them to every device: appearance, Home cards, page bar, sort orders) and `routines.position` (one order per person's routines for the whole family). Migration 59 adds `reward_redemptions.name`, so a reward given keeps the name it had then when a parent renames it later (filled from the reward's name for earlier ones). Migration 60 adds `family_routines` (a routine kept once with its name, stars and picture) and `routines.family_routine_id`: a routine added from it shows the family picture unless it has its own, so a picture shared by several people is stored once. Removing a family routine only sets `removed_at`, so routines using it keep their picture; the routines file exports each routine with the picture it shows. |
| Change the prompt or form | Raise `PROMPT_VERSION`, then re-score with `proof/app_receipts.py` |
| Add a chart | Read a view, or add a view in a new migration |
| Change the AI model | Use the AI model screen. Re-score it with `proof/app_receipts.py` before relying on it, because only two models have been tested |

### Known limits

- **Restoring a deleted receipt** isn't built. The data is still there, but bringing it back would need scanning it again or editing by hand.
- **Matching products** relies on barcode, then exact name, then remembered receipt names, so "Milch 1L" and "Vollmilch 1L" stay separate until a person links them.
- **Pack sizes** are read only when the name states them.
- **Barcodes** are rarely printed on supermarket receipts, so a product's barcode links to it only after someone scans it. There's no online product database: a new barcode needs its name typed once.
- **Quantities** added from a barcode are one pack at a time, and the pack size must be entered once for fair price estimates.
- **Branch** is the printed address as text, not a structured location.
- **Shopping quantities** are in the units people used. Without a pack size, "1" could mean a loaf or a pack.
- **Bought on a different receipt line:** a list item closes only if the receipt line matches the same product, so "Milch" on the list and "H-MILCH 1,5%" on the receipt stay separate until someone links them.
- **Changing one date of a repeating event** isn't possible yet: an edit changes the whole series.
- **Calendar files** carry events only, not tasks. An imported event isn't linked to a person unless one is chosen. Repeats the app can't keep come as single dates for the next year only; import the file again next year for more.
- **Medicines expiring** doesn't yet include medicines added with no receipt.
- **Long receipts** take longer: 30 lines took 34 seconds to read in testing, before the later steps for barcodes and counts.


## Private continuation: permission and integrity corrections

Migration 49 snapshots `routine_ticks.earned_person_id`, `earned_stars` and `earned_name` on a tick's first completion. Existing completed ticks are migrated at their current value, preserving the balance visible immediately before this migration. Edits and reassignment never reprice or transfer those awards; undo excludes them and redo restores the same snapshot. The routines JSON export/import preserves snapshots by person name. Legacy files without snapshots remain readable. Redemptions stay separate from routine ticks. Available stars are the earned total minus redemptions, floored at zero. Undo keeps past redemptions in the ledger.

Complete child erasure deletes rewards and redemptions for that child, removes their award snapshots even on reassigned routines, and clears attribution on other people's rewards/redemptions. This participates in the existing transaction and rollback guarantees. Database backups include all of these fields.

Child plan mutations now enforce the same own/shared visibility as plan reads, and do not accept assignments to other people. Booking retains `for_ids`. Shopping PATCH checks its entire field set before writing. Acting-person attribution for corrected plan/reward paths comes from the signed-in session. Ask retries and recovered scan/booklet results are scoped to the device/session; same-operation changed Ask content is a conflict. Country/currency writes are atomic. See tests/test_permissions_integrity.py.

Child stock/product lists omit price fields; lookup estimates and shopping estimates carry no money for a child. Child additions cannot enter prices or correct/delete historical additions. The shopping view also hides monetary values from an older offline cache and exposes only permitted controls.


## Explicit photo library uploads (HH-PHO-01–06)

Native multi-file picker → sequential multipart uploads → signed-in-admin guard → bounded 25 MiB read → Pillow/pi-heif decode (60 MP limit) → EXIF orientation → RGB resize (2560 px) → fresh JPEG without source metadata plus 320 px thumbnail → SHA-256 deduplication → transactional quota check and SQLite insert.

Migration 50 introduces photos, photo_albums and cascading photo_album_items. They contain household assets with no person FK; removing a profile preserves the household's library. Photos are not stock, receipts, spending, calendar events, AI inputs or training. Existing scan retention remains unchanged. Quotas are 1,000 photos, 512 MiB image/thumbnail bytes and 100 albums. Protected no-store API responses serve media only to signed-in adults. Children and signed-out devices receive no bytes or manifests. Service-worker KEEP excludes all photo endpoints.

Bulk edits validate every ID before any change within BEGIN IMMEDIATE; invalid/duplicate/stale IDs roll back the edit. Subset ordering exchanges only the included photos' existing slots. Album deletion cascades memberships, keeping photos. Photo deletion removes image/thumbnail rows and memberships. Logical usage decreases; physical SQLite free pages and older backups may retain allocated space/content. Whole-database backups/restores and moving backups contain the complete photo library and album relationships, and storage totals count them only within the database. Device-local display preferences are not in server backups.
