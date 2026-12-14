# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""docs/dev/API.md is written from the code by scripts/api_docs.py. This fails when the page is behind the code: run
    .venv/bin/python scripts/api_docs.py
and commit the page."""
import importlib.util
import inspect
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("api_docs", ROOT / "scripts" / "api_docs.py")
api_docs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api_docs)


def test_the_api_page_is_up_to_date():
    assert api_docs.PAGE.read_text() == api_docs.page_with(api_docs.generated()), \
        "docs/dev/API.md is behind the code: run .venv/bin/python scripts/api_docs.py"


def test_every_route_says_what_it_does():
    bare = [f"{sorted(r.methods)} {r.path}" for r in api_docs.app_routes() if not inspect.getdoc(r.endpoint)]
    assert not bare, f"give these routes a one-line docstring: {bare}"


def test_the_who_column_follows_the_rules():
    assert api_docs.who("GET", "/api/ha/summary") == ("anyone at home, no sign-in", "yes")
    assert api_docs.who("POST", "/api/kids/{pid}/erase") == ("admin", "never")
    assert api_docs.who("POST", "/api/tasks/{tid}/done") == ("signed in", "calendar ≥ tick")
    assert api_docs.who("GET", "/api/kids") == ("signed in", "never")


def test_every_error_code_has_words_in_both_languages():
    """A refused request shows a person what went wrong, never the plain "Something went wrong"."""
    de = (ROOT / "household" / "web" / "i18n" / "de.js").read_text()
    codes = api_docs.error_codes()
    assert [code for code, _, words in codes if not words] == []
    assert [code for code, _, _ in codes if f"err_{code}:" not in de] == []
