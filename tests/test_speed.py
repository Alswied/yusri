# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""How fast Yusri opens: what a browser may keep, and the family's data never kept (Hadi, 4 Dec 2026)."""
from shared import *  # noqa: F403

from household import __version__


def test_the_family_data_and_the_page_are_never_kept(tmp_path):
    c = TestClient(create_app(tmp_path, FakeReader()))
    c.post("/api/people", json={"name": "Alex", "language": "en"})
    for path in ("/", "/index.html", "/api/people", "/api/status", "/api/changes", "/no-such-file.js"):
        assert c.get(path).headers["cache-control"] == "no-store", path


def test_the_app_files_are_kept_and_checked_cheaply(tmp_path):
    c = TestClient(create_app(tmp_path, FakeReader()))
    versioned = c.get(f"/core.js?v={__version__}")
    assert versioned.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert c.get("/core.js?v=0.0.1").headers["cache-control"] == "no-cache"  # an old name is checked, never trusted
    picture = c.get("/themes/snow/board.webp")
    assert picture.status_code == 200 and picture.headers["cache-control"] == "no-cache"
    same = c.get("/themes/snow/board.webp", headers={"if-none-match": picture.headers["etag"]})
    assert same.status_code == 304 and not same.content  # nothing downloaded again when it didn't change
    page = c.get("/").text
    assert f"core.js?v={__version__}" in page and f"appearance.css?v={__version__}" in page


def test_the_default_look_picture_is_small(tmp_path):
    web = pathlib.Path(__file__).parent.parent / "household" / "web"
    assert not (web / "botanical-branches.png").exists()
    assert (web / "botanical-branches.webp").stat().st_size < 250_000  # was a 1.6 MB PNG on every load
    css = (web / "appearance.css").read_text(encoding="utf-8")
    assert "botanical-branches.png" not in css and "botanical-branches.webp" in css
