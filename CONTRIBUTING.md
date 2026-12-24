# Contributing to Yusri Household

Thanks for helping. Code is welcome, and so are bug reports, clearer wording in any of the five languages, docs, tests on
Linux or Windows, and made-up receipts that trip the reader up.

## Where things go

- **Repository:** [github.com/Alswied/yusri](https://github.com/Alswied/yusri)
- Pull requests go to `main` of `Alswied/yusri`, its default branch.
- **Questions and ideas:** open an [issue](https://github.com/Alswied/yusri/issues/new/choose).
- **Security problems:** never in an issue. See [SECURITY](SECURITY.md).

## Small fix or big change?

- **Small fixes** (a typo, a wrong translation, a clear bug with a short fix): open a pull request straight away.
- **Anything bigger** (a new feature, a new dependency, a change to how data is stored, or to how the AI is used):
  open an issue first, so we agree on the idea before you build it.
- New here? Look for issues labelled `good first issue`. Each says what done looks like.

## The workflow

1. Fork the repository and create a branch for one focused change.
2. Set it up and check that the tests pass before you change anything (below).
3. Make the change, with tests and docs.
4. Run the checks again.
5. Open a pull request. The template asks what changed, why, how you tested it and which issue it closes.
6. The maintainer reviews it. Please answer the comments; a pull request is merged as one squashed commit.

## Setting up

You need [uv](https://docs.astral.sh/uv/getting-started/installation/), git and [Node.js](https://nodejs.org/)
(only to check the page's JavaScript). Ollama is needed to use the app, not to run the tests.

```bash
git clone https://github.com/YOUR-NAME/yusri.git
cd yusri
uv venv --python 3.12 .venv
uv pip install -e ".[dev]"
```

On Windows the Python path is `.venv\Scripts\python.exe` instead of `.venv/bin/python`.

## The checks

GitHub runs the same checks on every pull request, and a pull request can only be merged when they pass.
Run them first on your computer:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
for f in household/web/*.js household/web/*/*.js; do node --check "$f"; done
.venv/bin/lint-imports
node --test tests/web/*.test.cjs
```

The tests never need an AI model, an internet connection, an account or a secret: the AI is replaced by a fake.
Keep it that way, and never let a test reach a real Ollama.

To look at every page with a made-up household and no AI model:

```bash
.venv/bin/python proof/demo.py /tmp/yusri-demo 8092
```

Then open `http://localhost:8092`.

## What a pull request needs

- **One focused change.** Two unrelated fixes are two pull requests.
- **Tests.** New behaviour gets a test, and a bug fix gets a test that fails without the fix.
- **Docs in the same pull request.** The [developer guide](docs/dev/README.md#what-to-update) lists which ones.
- **Every language.** Every screen text stands in English, German, French, Spanish and Arabic, short enough for a phone;
  a test fails when one is missing. Write the ones you know and say so, and the maintainer helps with the rest.
- **The changelog**, for anything people will notice: a line under `## [Unreleased]` in [CHANGELOG](CHANGELOG.md).
- **Screenshots only when a screen changed**, made with the made-up household from `proof/demo.py`.
- If you change how receipts are read, measure it on made-up receipts (below), because small prompt changes can
  move results.

## Ground rules

- **Local by default.** No cloud services, outside accounts or tracking. Anything that needs the internet is a
  connected feature: listed in `household/online.py`, off until an admin switches it on.
- **The AI never calculates.** Exact answers come from code, and changes wait for a person to confirm.
- **History is kept.** Purchases and stock movements are never edited or deleted, and old migrations never change.
- **It works on every system.** Don't rely on tools that come with only Mac, Linux or Windows.
- **No private data.** Never commit or post real receipts, names, addresses or household data, in code, tests,
  screenshots or issues.
- **Made-up receipts for the reader.** `proof/synth_receipts.py` draws receipts of German chains with photo
  problems, each with its answer, so anyone can measure the reader without real receipts:
  `.venv/bin/python proof/bench_receipts.py run synth-LABEL --set synth` (this one needs Ollama).

Read the [developer guide](docs/dev/README.md) for the code map, and the [data pipeline](docs/DATA_PIPELINE.md)
before changing anything that touches data.

## Behaviour

Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md).

## Licence and the contributor agreement

The project is published under the [AGPL-3.0-or-later](LICENSE). The same code is also licensed separately, under
the copyright holder's own terms, for the Yusri phone apps, which are paid and not open source.

Because of that second use, a pull request needs the short agreement in [CLA.md](CLA.md): you keep your copyright,
and you let the copyright holder use your contribution under other licences too. On your first pull request a check
named **contributor-agreement** asks you for it and comments to say so; write exactly
`I have read CLA.md and I agree to it.` as a comment on the pull request, and the check turns green within a minute.
Your name goes into [`.github/cla-signatures.json`](.github/cla-signatures.json), so it is asked once, not per pull
request. A `Signed-off-by` line is not enough on its own, and [CLA.md](CLA.md) says why.

Bug reports, clearer wording, tests on Linux or Windows and made-up receipts need no agreement at all.

**Every source file says the licence.** A new `.py`, `.js`, `.cjs`, `.sh`, `.ps1` or `.css` file starts with these
two lines, and nothing in the repository may name a different licence:

```
# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
```

`tests/test_docs.py` checks both halves on every pull request and names any file it finds.
