# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The suite reads the clock once, so a run that crosses midnight still passes.

Measured on 10 December 2026: `tests/test_pricecheck.py` read `TODAY = date.today()` as it was imported, the app
read the real clock when it answered, and a run that began before midnight and reached that test afterwards
compared a span a day too long - per_year came out 1.362 against an expected 1.369. The suite takes about seven
minutes, so any run started in a day's last seven minutes could fail on nothing but the time of day. Reproduced
on purpose before fixing it, by setting that TODAY a day back, and it failed the same way.

`tests/conftest.py` now replaces `date` in the `datetime` module before anything else is imported, so every
module binds a class whose `today()` returns one reading for the whole run.
"""
from shared import *  # noqa: F403

# After the star import, the name `datetime` is shared.py's datetime CLASS, not the module. The module has to be
# fetched under a name of its own, or `datetime.date` is a method descriptor and every check below reads nonsense.
import datetime as _dt  # noqa: E402

import conftest  # noqa: E402

REAL_DATE = _dt.datetime.__mro__[1]  # the class `date` used to be, before conftest replaced it


def test_every_module_sees_the_same_today():
    """Not just the test's own `date`: the app's modules have their own binding, and that is where it went wrong."""
    from household import pricecheck, routines, shopping
    seen = {m.date.today() for m in (pricecheck, routines, shopping)} | {date.today(), _dt.date.today()}
    assert seen == {conftest._ONE_DAY}, f"the modules do not agree on today: {seen}"


def test_the_clock_cannot_move_during_a_run():
    """What the bug actually was. `today()` ignores the real clock, so no run can straddle a day."""
    assert _dt.date.today() is conftest._ONE_DAY
    assert date.today() == conftest._ONE_DAY


def test_it_is_still_a_real_date_and_still_today():
    """Frozen to the real reading, not to some day in history, so every expectation about today stays true."""
    assert isinstance(conftest._ONE_DAY, REAL_DATE)
    assert abs((conftest._ONE_DAY - _dt.datetime.now().date()).days) <= 1  # the run itself may cross over


def test_the_clock_is_stopped_at_all():
    assert _dt.date is not REAL_DATE, "date was never replaced, so the clock is not stopped at all"


def test_importing_the_app_before_the_clock_is_stopped_fails_the_run():
    """A module imported before conftest keeps the real `date`, so the run reads two clocks and the fault comes
    back unseen. conftest asserts against that as it loads. This drives it for real, in a fresh interpreter -
    an earlier version of this test only looked for the word `_early` in conftest's source, and deleting the
    assertion itself passed every test. Checking the text is not checking the behaviour."""
    import os
    import subprocess
    import sys
    here = pathlib.Path(conftest.__file__).parent
    out = subprocess.run([sys.executable, "-c", "import household.pricecheck; import conftest"],
                         cwd=here, capture_output=True, text=True,
                         env={**os.environ, "PYTHONPATH": str(here.parent)})
    assert out.returncode != 0, "importing the app before conftest was allowed; the guard is gone"
    assert "stopped the clock" in out.stderr, f"it failed, but not on the guard: {out.stderr[-300:]}"
