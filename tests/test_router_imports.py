# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""T-6: every router imports what it uses.

`household/server.py` had 225 public names and `from ..server import *` handed all of them to 18 of the 28 routers,
which used between 1 and 36. Nobody could tell what a router needed, `re` was in scope in eighteen files only
because server.py imports it, and a name moved in server.py broke files that never mentioned it.

Measured once it was undone, on 9 December 2026: **36 imports in server.py were there for nobody**. They existed
only to be handed on, which is why server.py was exempted from the unused-import check - the exemption was hiding
them. The exemption is gone, and these tests keep it that way.
"""
import pathlib
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
ROUTES = ROOT / "household" / "routes"


def routers() -> dict[str, str]:
    return {f.name: f.read_text() for f in sorted(ROUTES.glob("*.py")) if f.name != "__init__.py"}


def test_no_router_takes_every_name_in_server_py():
    using = sorted(n for n, src in routers().items() if "from ..server import *" in src)
    assert not using, (f"{using}: this imports every public name in server.py. Import what it uses instead - take "
                       "the star import out and ruff's F821 names each one, which is more reliable than reading.")


def test_server_py_hands_nothing_on_without_being_asked():
    """It star-imported the request models so the routers would get them. They ask for them themselves now."""
    assert "import *" not in (ROOT / "household" / "server.py").read_text()


def test_an_unused_import_in_server_py_is_an_error_again():
    """The exemption existed because an import that only the routers used looked unused here. Nothing is handed on
    any more, so an unused import is simply unused - and 36 of them were found the moment this was switched back on.
    """
    rules = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["ruff"]["lint"]
    exempt = rules.get("per-file-ignores", {}).get("household/server.py", [])
    assert "F401" not in exempt, "server.py is exempt from the unused-import check again, which is what hid 36 of them"


def test_every_router_is_accounted_for():
    """A router added later must not quietly reintroduce the pattern; this fails if the folder is empty too, which
    would mean the glob above had stopped looking at anything and the tests above were passing on nothing."""
    assert len(routers()) >= 28, f"only {len(routers())} routers found; this test is no longer looking at them"
