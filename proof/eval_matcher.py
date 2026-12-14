# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The learned product matcher and category guesser (ML1, ML2) against today's matching, on the family's history.

    .venv/bin/python proof/eval_matcher.py /path/to/copy/household.db

Reads only. Learns from the older 80% of confirmed receipt lines and tests on the newest 20%: top answers right, and
wrong while sure. The same test is shown on the AI model page. Record the numbers in the proof test.
"""

import json
import pathlib
import sqlite3
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from household import similar  # noqa: E402
from household.learn import matcher  # noqa: E402


def today_match(raw, store, older):
    seen = {e["raw"].casefold(): e["product_id"] for e in older}
    if raw.casefold() in seen:
        return seen[raw.casefold()]
    names = {e["product_id"]: e["product"] for e in older}
    score, pid = max(((similar.closeness(similar.plain(raw), similar.plain(n)), p) for p, n in names.items()), default=(0, None))
    return pid if score else None


def main() -> None:
    conn = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    started = time.monotonic()
    result = matcher.evaluate(conn, today_match)
    print(json.dumps(result, indent=1))
    print(f"{time.monotonic() - started:.1f}s")


if __name__ == "__main__":
    main()
