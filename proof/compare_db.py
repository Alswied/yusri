# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""After moving Yusri to another computer: does the new one hold the same home as the backup? (I3)

    .venv/bin/python proof/compare_db.py backup.db http://192.168.1.20:8080    a backup and the running app
    .venv/bin/python proof/compare_db.py old.db new.db                         two database files

Compares people, products, receipts, tasks, routine ticks, children's lines and bin dates. Prints one line each and
exits with 1 when any differ. Only counts are read: no names, nothing private, nothing written.
"""

import pathlib
import sys

import httpx

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from household import moving  # noqa: E402


def counts(where: str) -> dict:
    if where.startswith(("http://", "https://")):
        return httpx.get(f"{where.rstrip('/')}/api/data/counts", timeout=10).json()
    return moving.counts_of(pathlib.Path(where))


def compare(a: dict, b: dict) -> list[tuple[str, int | None, int | None, bool]]:
    return [(name, a.get(name), b.get(name), a.get(name) == b.get(name)) for name, _ in moving.COUNTS]


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    rows = compare(counts(argv[0]), counts(argv[1]))
    for name, x, y, same in rows:
        print(f"{name:16} {x!s:>8} {y!s:>8}  {'same' if same else 'DIFFERENT'}")
    return 0 if all(same for *_, same in rows) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
