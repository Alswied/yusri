<div align="center">

# 🏡 Yusri

**Your family’s local AI helper, at home.**

Photograph a receipt and your stock, spending and shopping list update themselves.<br>
No cloud, no accounts, no subscription. Anything that needs the internet is off until you switch it on.

[![Latest version](https://img.shields.io/github/v/release/Alswied/yusri?label=version&color=brightgreen)](https://github.com/Alswied/yusri/releases/latest)
![Runs on Mac, Linux and Windows](https://img.shields.io/badge/runs_on-Mac_%7C_Linux_%7C_Windows-informational)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)
![AI: local with Ollama](https://img.shields.io/badge/AI-local_with_Ollama-1f6f5c)
![Offline first](https://img.shields.io/badge/offline-first-1f6f5c)
![Languages: English, German, French, Spanish, Arabic](https://img.shields.io/badge/languages-EN_%7C_DE_%7C_FR_%7C_ES_%7C_AR-lightgrey)
![License: AGPL v3](https://img.shields.io/badge/license-AGPL_3.0-green)
[![Website](https://img.shields.io/badge/website-yusri.alswied.de-8b1e3f)](https://yusri.alswied.de/)

[🌐 Website](https://yusri.alswied.de/) · [Quick start](#-quick-start) · [Features](#-features) · [How it works](#-how-it-works) · [Docs](#-documentation) · [💛 Donate](#-donate) · [User guide (Deutsch)](docs/user/README.de.md)

<br>

<a href="https://yusri.alswied.de/"><img src="docs/images/home.jpg" alt="Yusri's Home on a wide screen with a made-up family: the next appointment, receipts, today's agenda and the children's stars. Opens Yusri's website" width="760"></a>

<sub>A made-up household. Tap the picture to visit the website, with a short film and every screen.</sub>

</div>

## ✨ Features

| | Feature | What it does |
|---|---|---|
| 🧾 | **Receipts** | A photo or PDF becomes products, prices and coupons, which you check before they are saved. |
| 📦 | **Stock and shopping** | See what you have and what expires soon. The shopping list builds itself from what you use. |
| 📅 | **Calendar and tasks** | Family events and tasks with people, repeats and search. Phone calendars can subscribe. |
| 🧒 | **Children** | Check-up and vaccination reminders (dates filled in from the birth date for Germany only so far), plus routines and stars. |
| 🗓️ | **Import a plan** | A school, daycare or club plan (PDF, photo, table or calendar file) becomes calendar entries you check first. |
| 🗑️ | **Bins** | Reads your waste company's calendar and reminds you the evening before. |
| 📑 | **Contracts** | What you pay, until when, and the last day to cancel. Papers and warranties too. |
| 📊 | **Spending** | Statistics for any period, and a price check against lists you bring yourself, which asks when a name only nearly matches. |
| 💬 | **Ask Yusri** | Ask about anything saved in the app, or how it works. Nothing changes until you confirm. It gives no medical advice. |
| 🌍 | **Five languages** | English, plus German, French, Spanish or Arabic for the home. |
| 🤖 | **Your own AI** | Any Ollama model, on this computer or a stronger one at home. |
| 📲 | **On your phone** | Opens in the browser; with optional HTTPS it installs like an app. |
| 💾 | **Your data** | One SQLite file, with daily backups and CSV exports. |

Optional extras, all off by default: home extras, photo screensaver, access from outside (Tailscale), notifications and
training data. The [user guide](docs/user/README.md) covers every page, and [Connected features](docs/user/README.md#connected-features)
says what the ones that need the internet send.

## 🚀 Quick start

You need one computer that stays on at home and three free tools: [Ollama](https://ollama.com/download) (runs the AI), [uv](https://docs.astral.sh/uv/getting-started/installation/) (sets up Python) and git (fetches Yusri). On Linux also curl. Phones and tablets need nothing installed.

```bash
git clone https://github.com/Alswied/yusri.git
cd yusri
./start.sh
```

On Windows, run `.\start.bat` instead of `./start.sh`.

A port of your own, when 8080 is taken: `HOUSEHOLD_PORT=8097 ./start.sh`. The AI on another computer: `OLLAMA_URL=http://192.168.1.50:11434 ./start.sh`. Docker, Ollama shared or your own, and every case with its command: [Ready commands](docs/user/README.md#ready-commands-pick-your-way).

The first start installs the app and downloads the AI model that fits the computer's memory, about 3 GB. If Ollama or uv is missing, the script says how to get it. Then open the address it prints, on any device on your home Wi-Fi.

| System | Status |
|---|---|
| 🍎 Mac (Apple chip) | In daily use |
| 🐧 Linux | Works on an 8 GB laptop with a smaller model: about 6 minutes a receipt without a graphics chip (faster with an AI server) |
| 🪟 Windows | First start and all tests pass. Reading real receipts not yet tried |

**One computer is enough;** Docker and an AI server are optional. **Needs:** 5 GB of free disk; 16 GB of memory is best, 8 GB works with a smaller model. See the [install guide](docs/user/README.md#install-yusri) for the details and every step per system.

## 🧠 How it works

```mermaid
flowchart LR
  P["📱 Phone or tablet"] -->|home Wi-Fi| S["Yusri on your computer"]
  S --> O["Ollama: local model"]
  S --> D[("SQLite")]
  O -->|proposes| R["You check and confirm"]
  R --> D
  D --> C["Code does the sums"]
  C --> P
  S -.->|"only if switched on"| X["🌐 Remote access, notifications"]
  A["📲 iPhone app, in the making"] -.->|home Wi-Fi| S
```

The AI reads and understands. Code does the facts:

- **Exact answers come from code.** Money, stock and dates are calculated from the database, and any number in an AI-written idea is checked against your data.
- **You stay in control.** Changes the AI proposes from receipts and requests wait for your confirmation. New product names are translated automatically, and you can correct them.
- **One place for the data, the computer at home.** Phones and browsers show it and keep no second home of their own. An iPhone app is still in the making: it works with the home's server, or on iPhones alone without one.
- **History is kept.** Purchases and stock movements are append-only, and a replaced receipt is voided, not erased.
- **Scanned photos and files are not kept** (receipts, booklets, contracts), unless you switch on keeping receipt photos for training ([Fine-tuning by hand](docs/FINE_TUNING.md)). Pictures you upload yourself, such as screensaver photos, are stored on your computer and in its backups.

Measured with the default model, `qwen3.5:4b`, on an M1 Pro with 16 GB:

| Test | Result |
|---|---|
| Typed requests, English and German | 83 of 84 |
| Planning requests | 12 of 12 |
| Fully right receipts, 20 test receipts | 13 of 20 |
| Product lines on those receipts | 137 of 145 |
| Fully right children's booklet pages, 13 photos | 9 of 13 |
| Impfpass vaccinations (date and vaccines) | 15 of 21 |
| Waste calendar PDF read by code | 95 of 95 collections |
| The same calendar read by the AI, a month at a time | 85 of 95, 3 wrong |
| Time per receipt | Median 39 s, slowest 164 s |
| Typical typed answer | About 2 seconds |

Measured between 6 November and 11 December 2026. How Ask Yusri tells medical questions, emergencies and questions about itself, and the receipt checks, changed later and have not been measured with the real model again. The test sets are small and have been used for fixes, so treat these as a guide. French, Spanish and Arabic have no measured results yet.

## 🔒 Privacy and security

- After installing, Yusri runs with the internet unplugged, and by default nothing is sent anywhere.
- **Connected features** (access from outside, notifications) are the only exceptions. Each is off until an admin switches it on, and says there what leaves the home ([details](docs/user/README.md#connected-features)).
- There is no password: without PINs, anyone on your home network can open Yusri. Optional [personal PINs](docs/user/README.md#personal-pin-and-children-optional) limit it to signed-in devices and keep children within what you allow. Plain HTTP can be read by others on the network unless you switch on HTTPS. **Never open a port to the internet.**
- If you move the AI to another computer at home, photos cross your home network unencrypted: use a network you trust.
- Keep a [backup](docs/user/README.md#backups-and-taking-your-home-elsewhere), and never post real receipts or household data in an issue.

## 📚 Documentation

| Read | For |
|---|---|
| 📖 [User guide](docs/user/README.md) · [Deutsch](docs/user/README.de.md) | Installing and using the app |
| 🛠️ [Developer guide](docs/dev/README.md) | Setup, code layout and rules |
| 🏗️ [Architecture](docs/ARCHITECTURE.md) | The parts and how they connect, in diagrams |
| 🔄 [Data pipeline](docs/DATA_PIPELINE.md) | How data flows, and the rules that protect it |
| 🔌 [API](docs/dev/API.md) | For other programs, such as Home Assistant |
| 🧠 [How Yusri learns](docs/LEARNING.md) | Which data the small models learn from, where they train, and how they're switched on |
| 🎓 [Fine-tuning by hand](docs/FINE_TUNING.md) | Teach the model your family's words and receipts |

## 🛠️ Development

FastAPI, SQLite and a plain web page with no build step.

```bash
uv venv --python 3.12 --allow-existing .venv
uv pip install -e ".[dev]"
uv run --no-sync python -m pytest
```

To look at every page with a made-up household and no AI model, run `uv run --no-sync python proof/demo.py /tmp/yusri-demo 8092` and open `http://localhost:8092`. The picture above comes from it.

Changes to system-specific code also run a real first start on Linux and Windows through [GitHub Actions](.github/workflows/platforms.yml). Before a pull request, run [all the checks](CONTRIBUTING.md#the-checks) and read the [developer guide](docs/dev/README.md).

## 🤝 Contributing

Issues, pull requests, translations and tests on Linux or Windows are welcome. Start with [CONTRIBUTING](CONTRIBUTING.md) (no AI model or account needed to run the tests). Before a pull request is merged you agree to the short [contributor agreement](CLA.md); bug reports and small translation fixes need none. Everyone follows the [Code of Conduct](CODE_OF_CONDUCT.md). Changes are in the [CHANGELOG](CHANGELOG.md).

**Support:** questions and bugs go to [issues](https://github.com/Alswied/yusri/issues/new/choose). Report security problems privately, as [SECURITY](SECURITY.md) explains.

## 💛 Donate

Yusri is free software, and it stays free. If it helps your family and you would like to support the work,
you can [sponsor it on GitHub](https://github.com/sponsors/Alswied?metadata_source=yusri-readme).

A donation is voluntary. It does not unlock features, buy support or give a say over others, and it is usually
not tax-deductible.

## 📄 License

[AGPL-3.0-or-later](LICENSE). Copyright 2026 Abdulhadi Alswied. See [NOTICE](NOTICE) for what Yusri builds on.

Yusri is free software: run it, read it, change it, share it. The one thing the AGPL asks is that if you run a
changed version as a service for other people, those people can get your source too. A family running Yusri at
home owes nothing. The copyright holder licenses the same code separately, under his own terms, for the Yusri
phone apps, so contributions need the short agreement in [CLA.md](CLA.md).
