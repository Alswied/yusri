# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Canonical comparison for account names, without changing how they are displayed."""

import unicodedata


def identity_key(value: str) -> str:
    """Treat case, Unicode composition, compatibility forms and repeated whitespace as equivalent."""
    return " ".join(unicodedata.normalize("NFKC", value).split()).casefold()
