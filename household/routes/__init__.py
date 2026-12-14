# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""One router per feature (R2). create_app builds the shared core (settings, the reader, the AI place, the database
dependency Db) and hands it to each router as `ctx`; a router passes back what the others may call. The order keeps
every path matching as before: tests/test_routes.py checks that no route hides another."""

from . import about, analytics, ask, backup, calendar, contracts, extras, feeds, home, imports, install, kids, market, models, names, online, people, photos, pin, push, receipts, routines, secure, settings, shopping, stock, sync, training, waste

ROUTERS = [people, receipts, stock, models, shopping, calendar, routines, analytics, names, settings, ask, kids, waste, backup, market, about, imports, pin, feeds, online, push, secure, install, extras, contracts, training, photos, sync, home]  # home last: it calls the others' routes


def register_all(app, ctx) -> None:
    for router in ROUTERS:
        router.register(app, ctx)
