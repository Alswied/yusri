# How Yusri learns

Yusri learns from the family's own data, on the family's own computers, and only from what a person confirmed. This
page follows that path end to end: which data, where it is kept, how it becomes training rows, where each model
trains, how a result is switched on, what the AI is sent when it reads, and what never leaves the home.

Two kinds of learning are kept apart on purpose:

| Kind | What | Where it trains | Status |
|---|---|---|---|
| Small models of Yusri's own | Product matcher and categories (ML1, ML2), shopping forecasts (ML4), What stands out (ML7, rules rather than training) | On Yusri's computer, in code, in seconds | Built. Off until each beats today's code on the family's history |
| Fine-tuning the reading model | A LoRA adapter for one exact base model (ML8) | On the M1 or another home computer with a graphics chip | Not in the app: done by hand, step by step in [FINE_TUNING.md](FINE_TUNING.md), with `scripts/export_training.py` for the data |

The small models are plain Python in [`household/learn/`](../household/learn/), with no new dependency and no AI.
They are independent of which model reads receipts, so a new model or a new computer loses nothing: they retrain
from the database at the next use.

## 1. Which data is used

Only what a person confirmed:

| Data | Table | Used by |
|---|---|---|
| Saved receipt lines: what the till printed, the shop, the product and category the family saved | `purchases`, `receipts` (not voided) | Matcher and categories (ML1, ML2), What stands out (ML7) |
| Stock movements: bought, used, thrown away | `stock_events` | Shopping forecasts (ML4), often thrown away (ML7) |
| Best-before dates the family typed or confirmed | `purchases.expires_on`, `additions.expires_on` | Shelf life (ML7) |
| Corrections after saving, and the reading's own record | `extractions` | Measuring the reader (the proof test); a later fine-tune (ML8) |
| Typed requests and the form a person confirmed | `requests` | Measuring Ask Yusri; a later request router (ML3) |
| ✓ / ✗ under Ask's answers, when an admin switched on Training data | `requests.checked`, `meant` | Fine-tuning by hand (ML8): `scripts/export_training.py ask --checked` |

Never used by Yusri's own models: photos. A receipt or booklet photo, a PDF or a plan is read in memory and dropped, unless an
admin switched on Training data's receipt photos for fine-tuning by hand (HH-AI-22, [FINE_TUNING.md](FINE_TUNING.md))
([DATA_PIPELINE.md, Privacy and storage](DATA_PIPELINE.md#privacy-and-storage)); only its SHA-256 fingerprint is kept,
to spot a repeat. Made-up receipts from [`proof/synth_receipts.py`](../proof/synth_receipts.py) stand in where pictures
are needed for testing.

## 2. How it is kept, and what is held back

Everything lives in the one SQLite file, `data/household.db`, and moves with every backup. Nothing is copied into a
separate training store. Each test holds back the **newest** part of the family's own history and learns from the
rest, so a model is always judged on data it has not seen, in the order it happened:

```mermaid
flowchart LR
  A["Confirmed receipt lines, oldest first"] --> B["Older 80%: learn"]
  A --> C["Newest 20%: test"]
  B --> D["Learned matcher"]
  D --> E{"Beats today's matching on the newest 20%?"}
  C --> E
  E -->|yes| F["An admin may switch it on"]
  E -->|no| G["Stays off; today's code runs"]
```

| Model | Learns from | Tested on | Done by |
|---|---|---|---|
| Matcher, categories (ML1, ML2) | Older 80% of receipt lines | Newest 20% | `matcher.evaluate`, `GET /api/learn`, [`proof/eval_matcher.py`](../proof/eval_matcher.py) |
| Shopping forecasts (ML4) | Each day, only the days before it | Every day of the last 120, replayed | `backtest.replay`, [`proof/backtest_shopping.py`](../proof/backtest_shopping.py) |

## 3. How data becomes training rows, and what is left out

| Model | A training row | Left out |
|---|---|---|
| Matcher (ML1) | Printed name cleaned (case, accents, punctuation) into 2 to 4 letter pieces, TF-IDF weighted; the shop's first word; the product | Bottle deposit lines; voided receipts; lines with no printed name |
| Categories (ML2) | The same row, with the saved category as the answer | The same |
| Forecasts (ML4) | Per product and day, the amount used; the gaps between uses and their sizes | Bought and corrected events (only uses count), products not marked Always keep, medicine and deposit |
| What stands out (ML7) | Unit prices per product and shop; receipts' shop, date and total; days from buying to best-before; thrown and bought amounts | Voided receipts, coupons' shares |

People's names, notes and other free text are never features. A product's name is used only as the answer the
family itself gave.

## 4. Where each model trains

```mermaid
flowchart TB
  subgraph Yusri["Yusri's computer"]
    DB[("household.db")] --> L["household/learn: matcher, forecasts, backtest"]
    DB --> I["household/insights.py: What stands out"]
  end
  subgraph Server["Optional AI server in the home (AI2)"]
    O["Ollama"]
  end
  Yusri -- "only for reading: one picture or text and its prompt" --> Server
```

- **Small models (ML1, ML2, ML4, ML7)** run on Yusri's computer, in code, in milliseconds to seconds, whenever they're
  needed. The matcher is rebuilt when a receipt was saved, changed or voided (`matcher.model`). Nothing for them goes
  over the network, and the AI server is never involved.
- **A fine-tune (ML8)** would run on the M1 or another home computer with a graphics chip, from an export of
  confirmed corrections over the home network. It is not built yet.

## 5. How a result is switched on, and the fallback

| Model | Switch | Default | Fallback |
|---|---|---|---|
| Matcher (ML1) | `settings.learned.matcher`, an admin on the AI model page | Off | `similar.py` and the exact printed name, as before |
| Categories (ML2) | `settings.learned.categories` | Off | The AI's sorting step for every line |
| Forecasts (ML4) | Shopping → How much to keep | A fixed reserve | The plain pace and reserve; also for a product with too little history |
| What stands out (ML7) | Always on; each finding can be dismissed | On | Nothing is shown with too little data |

A small model has no file to ship: it is rebuilt from the database, so there is no checksum or version to keep in step.
An adapter from ML8 would be different: it fits one exact base model only (train strong, run small), so it would be
trained for the model the reading computer runs, stored with that model's name and a checksum, and switched off when
the model changes.

## 6. What happens when something is read

```mermaid
flowchart LR
  A["Photo, PDF page or typed request"] --> B["Ollama here, or on the AI server"]
  B --> C["Code checks: totals add up, dates found on the page, barcodes' check digits, known words"]
  C --> D["Learned helpers suggest: product, category, best-before"]
  D --> E["A person confirms or changes"]
  E --> F[("Saved, and next time learned from")]
```

- Sent to Ollama, on this computer or the AI server: one picture or one page's text and the prompt, nothing else
  ([DATA_PIPELINE.md, What goes where](DATA_PIPELINE.md#what-goes-where-the-ai-server)).
- A receipt that still doesn't add up can go, alone, to a bigger model the family named (ML6); its reading is kept
  only if it adds up.
- Code checks every answer afterwards, and the learned helpers only add suggestions with their reason ("from 6
  earlier REWE receipts", "it usually keeps 9 days").
- Nothing is saved until a person taps Save (rule 6 in the house rules).

## 7. What never leaves the home, and moving

- The database, photos (never kept, unless kept for training by an admin's choice), people's names and every learned model stay on Yusri's computer. The AI
  server gets only what it reads, on the home network.
- A new computer gets everything from one backup ([user guide, Moving](user/README.md#backups-and-taking-your-home-elsewhere)); the
  small models rebuild from it at first use.
- A new reading model changes nothing for the small models. A fine-tune (ML8) would be trained again for it.

## Measured

Every number for these models is in the proof test: made-up receipts beside real ones (ML0), the matcher and
categories against today's matching (ML1, ML2) and the shopping backtest (ML4). All of them were run on a copy of the
family's history on 11 December 2026. ML0 has real numbers; ML1, ML2 and ML4 ran and **could decide nothing**, because
the family's history is still too short — no product in the test split appears in what was learned from, and the two
shopping methods behave identically over 23 days of stock events. A helper that cannot be shown to win stays off, so
all of them are off. The reason is written out in the proof test, with the figure to watch for each.
