# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""R1: every route, as a committed snapshot, so moving code around can't drop or rename an endpoint unnoticed.

After adding or changing a route on purpose, write the snapshot again with:
    YUSRI_WRITE_ROUTES=1 .venv/bin/python -m pytest -q tests/test_routes.py
"""
import json
import os
import pathlib

from fastapi.routing import APIRoute

from household.server import create_app

SNAPSHOT = pathlib.Path(__file__).parent / "routes.snapshot.json"


class NoReader:
    model = "none"

    def ready(self):
        return False


def api_routes(app) -> list[APIRoute]:
    """Every API route in the order requests are matched, including those in the routers of household/routes."""
    out = []
    for route in app.routes:
        if isinstance(route, APIRoute):
            out.append(route)
        elif hasattr(route, "original_router"):  # an included router keeps its own routes
            out += [r for r in route.original_router.routes if isinstance(r, APIRoute)]
        elif hasattr(route, "routes") and not hasattr(route, "app"):
            out += [r for r in route.routes if isinstance(r, APIRoute)]
    return out


def inventory(tmp_path) -> list[dict]:
    app = create_app(tmp_path, NoReader())
    rows = []
    for route in api_routes(app):
        params = route.dependant.body_params
        if len(params) == 1 and isinstance(params[0].field_info.annotation, type) and params[0].name == "body":
            model = params[0].field_info.annotation.__name__  # a request model, such as AdditionIn
        else:  # a file or form fields, by name
            model = ",".join(sorted(p.name for p in params)) or None
        rows.append({"methods": sorted(route.methods), "path": route.path, "body": model, "status": route.status_code or 200})
    return sorted(rows, key=lambda r: (r["path"], r["methods"]))


def test_every_route_matches_the_snapshot(tmp_path):
    rows = inventory(tmp_path)
    if os.environ.get("YUSRI_WRITE_ROUTES"):
        SNAPSHOT.write_text(json.dumps(rows, indent=1) + "\n")
    saved = json.loads(SNAPSHOT.read_text())
    missing = [r for r in saved if r not in rows]
    added = [r for r in rows if r not in saved]
    assert not missing and not added, f"routes changed. Missing: {missing}. New: {added}. " \
        "If on purpose, write the snapshot again (see this file's docstring)."


def test_no_route_hides_another(tmp_path):
    """A fixed path such as /api/products/similar must reach its own route, not one with a parameter registered before
    it, such as /api/products/{pid}. Moving routes between routers could change that order."""
    routes = api_routes(create_app(tmp_path, NoReader()))
    for route in routes:
        if "{" in route.path:
            continue
        for method in route.methods:
            first = next(r for r in routes if method in r.methods and r.path_regex.match(route.path))
            assert first is route, f"{method} {route.path} is caught by {first.path}"
