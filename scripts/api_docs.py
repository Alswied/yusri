# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Writes the generated part of docs/dev/API.md from the code: every route grouped by feature, who may call it (from
household/pin.py), what it takes (the request models in household/schemas.py and the routes), its one-line description
(the route's docstring), and every error code with the words a person sees. tests/test_api_docs.py fails when the page
is behind the code. Run from the repo root:

    .venv/bin/python scripts/api_docs.py
"""

import inspect
import pathlib
import re
import sys
import tempfile
import typing

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.routing import APIRoute  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from household import pin  # noqa: E402

PAGE = ROOT / "docs" / "dev" / "API.md"
MARK = "<!-- generated: scripts/api_docs.py writes everything below; don't edit it by hand -->"

SECTIONS = {  # router module → heading, in the order of the page
    "photos": "Photo library and screensaver", "server": "Core", "home": "Home", "people": "People", "pin": "Sign-in and PINs", "receipts": "Receipts and adding products",
    "stock": "Stock", "shopping": "Shopping list and deposit", "names": "Stock translation", "calendar": "Calendar and tasks",
    "feeds": "Calendar links", "imports": "Importing plans", "routines": "Routines", "kids": "Children",
    "waste": "Bins", "contracts": "Contracts, papers and warranties", "analytics": "Statistics", "market": "Market data", "ask": "Ask Yusri and reminders",
    "models": "AI model and AI server", "settings": "Household settings", "backup": "Backups and exports", "training": "Training data",
    "online": "Connected features", "push": "Push notifications", "secure": "HTTPS", "extras": "Home extras and Home Assistant",
    "about": "About", "install": "Home-screen app", "sync": "Sync with the phones"}

SAMPLE = {"day": "2026-01-05", "date": "2026-01-05", "key": "ha", "size": "192", "model_id": "qwen3.5:4b", "token": "abc", "name": "x"}


class _NoReader:
    model = "none"

    def ready(self):
        return False


def app_routes() -> list[APIRoute]:
    """Every API route, in the order requests are matched."""
    from household.server import create_app
    app = create_app(pathlib.Path(tempfile.mkdtemp()), _NoReader())
    out = []
    for route in app.routes:
        if isinstance(route, APIRoute):
            out.append(route)
        elif hasattr(route, "original_router"):
            out += [r for r in route.original_router.routes if isinstance(r, APIRoute)]
        elif hasattr(route, "routes") and not hasattr(route, "app"):
            out += [r for r in route.routes if isinstance(r, APIRoute)]
    return [r for r in out if r.include_in_schema]


def sample_path(path: str) -> str:
    """A real-looking path for a template, to test it against pin.py's rules."""
    def one(m):
        name = m.group(1).split(":")[0]
        return next((v for k, v in SAMPLE.items() if k in name), "1")
    return re.sub(r"\{([^}]+)\}", one, path)


def who(method: str, path: str) -> tuple[str, str]:
    """(who may call it, what a signed-in child may do) from household/pin.py, the rules the who_guard middleware uses."""
    real = sample_path(path)
    if not real.startswith("/api/"):
        return "anyone at home", "yes"
    if pin.open_route(method, real):
        return "anyone at home, no sign-in", "yes"
    caller = "admin" if pin.admin_only(method, real) else "signed in"
    if pin.admin_only(method, real) or pin._match(pin.CHILD_NEVER, method, real):
        return caller, "never"
    if pin._match(pin.CHILD_ALWAYS, method, real):
        return caller, "always"
    for page, steps in pin.PAGE_ROUTES.items():
        for needed, rules in steps:
            if pin._match(rules, method, real):
                return caller, f"{page} ≥ {needed}"
    # Nothing else is a child's: only the reads pin.CHILD_READS names on purpose (14 December 2026). This line used to
    # read `"yes" if method in ("GET", "HEAD")`, its own copy of the old default, which would now tell the page the
    # opposite of what the server does. tests/test_permission_default.py holds the two together.
    return caller, "yes" if pin._match(pin.CHILD_READS, method, real) else "never"


def type_name(t) -> str:
    origin, args = typing.get_origin(t), typing.get_args(t)
    if origin in (typing.Union, getattr(__import__("types"), "UnionType", None)):
        parts = [type_name(a) for a in args if a is not type(None)]
        return " or ".join(parts) + (" or null" if type(None) in args else "")
    if origin in (list, tuple, set):
        return f"list of {type_name(args[0])}" if args else "list"
    if origin is dict:
        return "object"
    if origin is typing.Literal:
        return " / ".join(repr(a) for a in args)
    if isinstance(t, type) and issubclass(t, BaseModel):
        return f"[{t.__name__}](#{t.__name__.lower()})"
    return {str: "text", int: "number", float: "number", bool: "true/false", dict: "object", list: "list"}.get(t, getattr(t, "__name__", str(t)))


def limits(field) -> str:
    out = []
    for m in field.metadata:
        for attr, word in (("max_length", "at most {} long"), ("min_length", "at least {} long"), ("pattern", "matches `{}`"),
                           ("ge", "≥ {}"), ("gt", "> {}"), ("le", "≤ {}"), ("lt", "< {}")):
            value = getattr(m, attr, None)
            if value is not None:
                out.append(word.format(value))
    return ", ".join(out).replace("|", "\\|")  # a | would end the table cell


def first_paragraph(obj) -> str:
    doc = inspect.getdoc(obj) or ""
    return " ".join(doc.split("\n\n")[0].split())


def body_of(route) -> tuple[str, list]:
    params = route.dependant.body_params
    if len(params) == 1 and isinstance(params[0].field_info.annotation, type) and issubclass(params[0].field_info.annotation, BaseModel):
        model = params[0].field_info.annotation
        return f"[{model.__name__}](#{model.__name__.lower()})", [model]
    if params:
        return ", ".join(f"`{p.name}` ({'file' if 'UploadFile' in str(p.field_info.annotation) else type_name(p.field_info.annotation)})" for p in params) + " as a form", [a for p in params for a in (p.field_info.annotation, *typing.get_args(p.field_info.annotation))
                                                        if isinstance(a, type) and issubclass(a, BaseModel)]
    return "", []


def default_of(info) -> str:
    """", optional" or ", default x" for a field that may be left out."""
    if info.is_required():
        return ""
    if info.default is None or info.default_factory is not None:
        return ", optional"
    return f", default `{str(info.default).lower() if isinstance(info.default, bool) else info.default}`" if info.default != "" else ", optional"


def query_of(route) -> str:
    out = []
    for p in route.dependant.query_params:
        out.append(f"`{p.alias}` ({type_name(p.field_info.annotation).replace(' or null', '')}{default_of(p.field_info)})")
    return ", ".join(out)


def nested(model, seen: dict) -> None:
    if model.__name__ in seen:
        return
    seen[model.__name__] = model
    for f in model.model_fields.values():
        for t in [f.annotation, *typing.get_args(f.annotation)]:
            for a in [t, *typing.get_args(t)]:
                if isinstance(a, type) and issubclass(a, BaseModel):
                    nested(a, seen)


def error_codes() -> list[tuple[str, str, str]]:
    """Every `detail` code the server sends, its HTTP status, and what a person reads (TEXT.en err_<code>)."""
    found: dict[str, set] = {}
    for path in sorted((ROOT / "household").rglob("*.py")):
        text = path.read_text()
        for status, code in re.findall(r'HTTPException\((\d{3}), "([a-z0-9_]+)"', text):
            found.setdefault(code, set()).add(status)
        for code, status in re.findall(r'\{"detail": "([a-z0-9_]+)"\}, status_code=(\d{3})', text):
            found.setdefault(code, set()).add(status)
        for code in re.findall(r'raise ValueError\("([a-z_]+)"\)', text):
            found.setdefault(code, set()).add("422")
    words = dict(re.findall(r'\berr_([a-z0-9_]+):"([^"]*)"', (ROOT / "household" / "web" / "i18n" / "en.js").read_text()))
    return [(code, ", ".join(sorted(found[code])), words.get(code, "")) for code in sorted(found)]


def generated() -> str:
    routes = app_routes()
    groups: dict[str, list] = {}
    for r in routes:
        groups.setdefault(r.endpoint.__module__.split(".")[-1], []).append(r)
    unknown = set(groups) - set(SECTIONS)
    if unknown:
        raise SystemExit(f"add these modules to SECTIONS in scripts/api_docs.py: {sorted(unknown)}")
    lines = [MARK, "", "## Every route", "",
             f"{len(routes)} routes, grouped by feature.", "",
             "Routes are listed in the order requests are matched. **Who** and **Child** come from `household/pin.py`; "
             "routes that act for an admin also check the `by` they are sent. Answers are JSON unless a file is named.", ""]
    lines += ["| Feature | Routes |", "|---|---|"]
    lines += [f"| [{SECTIONS[m]}](#{SECTIONS[m].lower().replace(' ', '-').replace(',', '')}) | {len(groups[m])} |" for m in SECTIONS if m in groups]
    models: dict = {}
    for mod in SECTIONS:
        if mod not in groups:
            continue
        lines += ["", f"### {SECTIONS[mod]}", "", "| Method | Path | Who | Child | What it does |", "|---|---|---|---|---|"]
        for r in groups[mod]:
            for method in sorted(r.methods - {"HEAD"}):
                caller, child = who(method, r.path)
                lines.append(f"| {method} | `{r.path}` | {caller} | {child} | {first_paragraph(r.endpoint).replace('|', '/')} |")
        details = []
        for r in groups[mod]:
            body, found = body_of(r)
            for m in found:
                nested(m, models)
            query = query_of(r)
            status = r.status_code or 200
            if body or query or status != 200:
                parts = [f"`{' '.join(sorted(r.methods - {'HEAD'}))} {r.path}`:"]
                parts += [f"query {query};"] if query else []
                parts += [f"body {body};"] if body else []
                parts += [f"answers {status}."]
                details.append("- " + " ".join(parts).replace(";.", ".").rstrip(";"))
        if details:
            lines += ["", "What they take:", "", *details]
    lines += ["", "## Request bodies", "", "Every field, its type and limits. A field with a default may be left out."]
    for name in sorted(models):
        model = models[name]
        lines += ["", f"### {name}", ""]
        what = " ".join((model.__dict__.get("__doc__") or "").strip().split("\n\n")[0].split())  # its own docstring, never pydantic's
        lines += [what, ""] if what else []
        lines += ["| Field | Type | Needed | Limits |", "|---|---|---|---|"]
        for fname, f in model.model_fields.items():
            needed = "yes" if f.is_required() else "no" + default_of(f).replace(", optional", "")
            lines.append(f"| `{f.alias or fname}` | {type_name(f.annotation)} | {needed} | {limits(f)} |".replace("||", "| |"))
    lines += ["", "## Error codes", "", "A refused request answers `{\"detail\": \"<code>\"}` with an HTTP status. A form whose own check fails "
              "answers 422 with a list, whose first `msg` is `Value error, <code>`. The page shows the words below.", "",
              "| Code | Status | What a person reads |", "|---|---|---|"]
    lines += [f"| `{code}` | {status} | {words or '–'} |" for code, status, words in error_codes()]
    return "\n".join(lines) + "\n"


def page_with(generated_part: str) -> str:
    current = PAGE.read_text()
    head = current.split(MARK)[0] if MARK in current else current.rstrip() + "\n\n"
    return head + generated_part


if __name__ == "__main__":
    PAGE.write_text(page_with(generated()))
    print(f"wrote {PAGE.relative_to(ROOT)}")
