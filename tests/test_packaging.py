# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""T-4: Yusri installed somewhere else is still Yusri.

Both of these were real on 9 December 2026, found by building the wheel and installing it into an empty folder:
the wheel held every web file and none of household/routes or household/learn, so the installed copy could not even
import its server; and with nobody setting HOUSEHOLD_DATA the family's database was written inside site-packages,
where upgrading or removing the package takes it away.

The wheel itself is the real proof and is built by hand. These keep the two settings that caused it honest, without
a minute of building in every test run.
"""
import fnmatch
import pathlib
import re
import tomllib

from household.__main__ import default_data

ROOT = pathlib.Path(__file__).resolve().parent.parent


def config() -> dict:
    return tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["setuptools"]


def test_every_part_of_household_is_packaged():
    """A folder with an __init__.py is a part of Yusri. If the build is not told about it, it is simply not there."""
    parts = sorted(".".join(p.parent.relative_to(ROOT).parts)
                   for p in ROOT.glob("household/**/__init__.py"))
    assert "household.routes" in parts and "household.learn" in parts, "the test is looking in the wrong place"
    setup = config()
    patterns = setup.get("packages", {}).get("find", {}).get("include") if isinstance(setup.get("packages"), dict) \
        else setup.get("packages")
    assert patterns, "nothing says which packages to build"
    missing = [p for p in parts if not any(fnmatch.fnmatch(p, pat) for pat in patterns)]
    assert not missing, f"these would be left out of the wheel: {missing}"


def test_web_files_and_bundled_data_are_packaged():
    """The pages, the pictures and the check-up schedules are not code, so they ship only if they are named."""
    data = config()["package-data"]["household"]
    for need in ("web/**/*", "checkups/*.json", "catalog.json"):
        assert need in data, f"{need} is not named, so it would not be in the wheel"


def test_an_installed_copy_keeps_the_family_data_out_of_the_virtual_environment(tmp_path):
    """Measured: it used to land in .../site-packages/data/household.db."""
    installed = tmp_path / "lib" / "python3.12" / "site-packages" / "household"
    installed.mkdir(parents=True)
    where = default_data(installed)
    assert "site-packages" not in where.parts, f"the family's data would sit in the virtual environment: {where}"
    assert tmp_path not in where.parents, "it must not sit inside the installation either"


def test_running_from_the_cloned_folder_is_unchanged():
    """Hanna runs it from the folder he cloned. That must keep pointing at the same data it always did."""
    assert default_data(ROOT / "household") == ROOT / "data"


# The oldest version of each library the whole suite has been run on and passed: 1527 tests on 9 December 2026.
# uv.lock holds a newer set, also run through the whole suite that day, 1525 tests. Both ends are measured, which is
# the point: before this the package asked for pillow>=10 and cryptography>=42 while only 13 and 50 had ever run.
# Lower one of these only after running the whole suite on that version, and change the note above when you do.
TESTED_FLOOR = {"tzdata": "2026.6", "fastapi": "0.162", "uvicorn": "0.54", "httpx": "0.28", "pillow": "13",
                "python-multipart": "0.0.33", "zxing-cpp": "3.1", "pi-heif": "1.4", "pypdfium2": "5.15",
                "psutil": "7.2", "cryptography": "50", "openpyxl": "3.1"}


def asked() -> dict:
    out = {}
    for ask in tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["dependencies"]:
        name = re.split(r"[><=!]", ask, 1)[0].strip().lower()
        low = re.search(r">=\s*([0-9.]+)", ask)
        out[name] = low.group(1) if low else None
    return out


def test_yusri_only_asks_for_versions_it_has_been_run_on():
    """The package must ask for exactly the oldest version that was tested - no lower, which would promise support
    nobody checked, and no higher, which would turn away a version known to work."""
    wrong = [f"{n}: asks {v}, tested floor is {TESTED_FLOOR.get(n)}"
             for n, v in asked().items() if v != TESTED_FLOOR.get(n)]
    assert not wrong, "re-run the whole suite and update TESTED_FLOOR before changing these: " + "; ".join(wrong)


def test_the_lock_is_not_older_than_what_is_asked_for():
    """The lock is what an install reproduces, so it must satisfy the package's own floor."""
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    locked = {p["name"].lower(): p["version"] for p in lock.get("package", [])}

    def number(v):
        return tuple(int(x) for x in re.findall(r"\d+", v))

    behind = [f"{n}: lock has {locked[n]}, below the asked {v}"
              for n, v in asked().items() if n in locked and number(locked[n]) < number(v)]
    assert not behind, "; ".join(behind)


def test_every_dependency_stops_at_the_next_major():
    """A library may break what it promised when its major number changes. tzdata is dated, not versioned, so it is
    the one exception and says so here rather than being quietly skipped."""
    asks = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["dependencies"]
    open_ended = [a for a in asks if "<" not in a and not a.startswith("tzdata")]
    assert not open_ended, f"these could pull in a future major nobody has tested: {open_ended}"
