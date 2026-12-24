# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every fixture in shared.py, for every test file.

It also stops the clock, which has to happen here and before anything else is imported. See `_ONE_DAY`.
"""
# The clock is read ONCE per run, and every `date.today()` after this returns that reading.
#
# Why, measured on 10 December 2026: `tests/test_pricecheck.py` read `TODAY = date.today()` as it was imported,
# while the app read the real clock when it answered a request. A run that started before midnight and reached
# that test after midnight compared a span one day longer than the test had built, and
# `test_purchases_without_a_size_stay_in_the_history_but_out_of_the_figures` failed on per_year, 1.362 against
# 1.369. The suite takes seven minutes, so any run started in the last seven minutes of a day could fail, on
# nothing but the time of day.
#
# It is done by replacing `date` in the `datetime` module itself, before any other import. Every module in Yusri
# and in the tests says `from datetime import date` - 50 of them, and not one uses the `import datetime` form -
# so each of them binds this class when it is imported, which happens after conftest. A fixture would be too
# late: a test file's module-level code runs while pytest collects it, before any fixture.
#
# Freezing to the real reading rather than to some fixed day in history is deliberate: every expectation in the
# suite about what today is stays true, and only the drift during a run is gone. `datetime.now()` is left alone;
# it is used for backup filenames and timestamps, never for counting days.
import datetime as _datetime
import os as _os

_ONE_DAY = _datetime.date.fromisoformat(_os.environ["YUSRI_TEST_DAY"]) if _os.environ.get("YUSRI_TEST_DAY") else _datetime.date.today()


class _StoppedDate(_datetime.date):
    @classmethod
    def today(cls):
        return _ONE_DAY


_real_date = _datetime.datetime.__mro__[1]
_datetime.date = _StoppedDate

import sqlite3  # noqa: E402
import sys  # noqa: E402

# Replacing it in `datetime` only reaches modules imported AFTER this line. That is every one of them today -
# measured, 0 modules of Yusri's or the tests' were already imported here - so this is an assertion rather than a
# repair: if something ever imports `household` or `shared` before conftest, that module keeps the real clock, the
# run reads two clocks again, and the bug comes back silently. Better to stop the run and say so.
_early = sorted(m.__name__ for m in list(sys.modules.values())
                if getattr(m, "date", None) is _real_date and m.__name__.split(".")[0] in {"household", "shared", "tests"})
assert not _early, (f"{_early} was imported before conftest stopped the clock, so it still reads the real one. "
                    "Import it later, or replace `date` in it here too.")

import httpx  # noqa: E402
import pytest

from household import db as _db  # noqa: E402

# One day is read by SQLite itself, not by Python: the migration that starts the stars writes date('now', 'localtime'). A run
# from 23:52 to 00:03 on 23 December 2026 therefore had stars that began "tomorrow", and eight tests of test_stars.py failed.
# So SQLite's date() is told the same day. YUSRI_TEST_DAY=2027-03-01 runs the tests on another day, to prove it.
_plain_sqlite = sqlite3.connect(":memory:", check_same_thread=False)
_real_connect = _db.connect


def _sqlite_date(*args):
    if args == ("now", "localtime"):
        return _ONE_DAY.isoformat()
    return _plain_sqlite.execute(f"SELECT date({','.join('?' * len(args))})", args).fetchone()[0]


def _stopped_connect(path):
    conn = _real_connect(path)
    conn.create_function("date", -1, _sqlite_date, deterministic=True)
    return conn


_db.connect = _stopped_connect

from shared import *  # noqa: F403

_real_send = httpx.HTTPTransport.handle_request


@pytest.fixture(autouse=True)
def no_real_ollama(monkeypatch):
    """No test may reach a real Ollama: a test run once deleted the developer's model through it. Faked calls use
    httpx.MockTransport and pass; a real one to an Ollama port fails the test instead of changing the computer."""
    def guarded(self, request):
        if request.url.port == 11434:
            raise AssertionError(f"a test tried to reach a real Ollama: {request.method} {request.url}")
        return _real_send(self, request)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", guarded)
