# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The family's own categories in English and German (Hadi, 4 Dec 2026).

The words receipts bring in, such as Blumen or School, used to read the same in both languages. They are translated the
same way product names are, with one difference that matters: the stored word is what every product and receipt line
points at, and a receipt line can never be changed, so nothing here renames anything.
"""
from shared import *  # noqa: F403

from household import categories


class TranslatingCategories(Translating):
    words = dict(Translating.words, Blumen=("de", "flowers", "Blumen"), School=("en", "school", "Schule"),
                 Party=("en", "Party", "Party"))


@pytest.fixture
def catted(tmp_path):
    return TestClient(create_app(tmp_path, TranslatingCategories()))


def own(c, word="Blumen", name="Pflanze"):
    """A receipt line with a word that is none of the six built-in ones makes a category of the family's own."""
    c.post("/api/additions", json={"name": name, "quantity": 1, "category": word})


def test_a_new_category_reads_as_it_was_typed_until_something_translates_it(catted):
    own(catted)
    row = next(r for r in catted.get("/api/categories").json() if r["name"] == "Blumen")
    assert (row["en"], row["de"], row["source"], row["same"], row["used"]) == ("Blumen", "Blumen", None, True, True)


def test_the_ai_fills_both_sides_and_keeps_the_typed_word_on_its_own_side(catted):
    own(catted)
    own(catted, "School", "Bleistift")
    assert catted.post("/api/categories/fill").json() == {"filled": 2}
    rows = {r["name"]: r for r in catted.get("/api/categories").json()}
    # The typed word stays word for word on the language it was written in; the other side is the AI's.
    assert (rows["Blumen"]["en"], rows["Blumen"]["de"]) == ("flowers", "Blumen")
    assert (rows["School"]["en"], rows["School"]["de"]) == ("School", "Schule")
    assert rows["Blumen"]["source"] == "model" and not rows["Blumen"]["same"]


def test_the_stored_word_never_moves_so_products_and_receipt_lines_still_point_at_it(catted):
    own(catted)
    catted.post("/api/categories/fill")
    assert catted.put("/api/categories", json={"name": "Blumen", "en": "plants", "de": "Pflanzen"}).status_code == 200
    # The key is untouched: the product and the receipt line read the same word as before.
    assert [r["name"] for r in catted.get("/api/categories").json() if r["name"] == "Blumen"] == ["Blumen"]
    product = next(p for p in catted.get("/api/products").json() if p["name"] == "Pflanze")
    assert product["category"] == "Blumen"
    row = next(r for r in catted.get("/api/categories").json() if r["name"] == "Blumen")
    assert (row["en"], row["de"], row["source"]) == ("plants", "Pflanzen", "person")


def test_a_persons_correction_is_never_overwritten_by_the_ai(catted):
    own(catted)
    catted.put("/api/categories", json={"name": "Blumen", "en": "plants", "de": "Pflanzen"})
    assert catted.post("/api/categories/fill").json() == {"filled": 0}
    row = next(r for r in catted.get("/api/categories").json() if r["name"] == "Blumen")
    assert (row["en"], row["de"], row["source"]) == ("plants", "Pflanzen", "person")


def test_a_word_that_really_is_the_same_in_both_languages_is_asked_about_only_once(catted):
    own(catted, "Party", "Kerzen")
    assert catted.post("/api/categories/fill").json() == {"filled": 1}
    row = next(r for r in catted.get("/api/categories").json() if r["name"] == "Party")
    assert (row["en"], row["de"], row["source"], row["same"]) == ("Party", "Party", "model", True)
    assert catted.post("/api/categories/fill").json() == {"filled": 0}  # not asked again


def test_an_empty_or_too_long_side_is_refused_and_an_unknown_category_is_not_found(catted):
    own(catted)
    assert catted.put("/api/categories", json={"name": "Blumen", "en": " ", "de": "Pflanzen"}).status_code == 422
    assert catted.put("/api/categories", json={"name": "Blumen", "en": "x" * 41, "de": "Pflanzen"}).status_code == 422
    assert catted.put("/api/categories", json={"name": "Nothing", "en": "a", "de": "b"}).status_code == 404
    assert catted.post("/api/categories/suggest", json={"name": "Nothing"}).status_code == 404


def test_a_suggestion_is_only_offered_and_changes_nothing(tmp_path):
    class Suggesting(TranslatingCategories):
        def suggest_name(self, en, de, avoid=(), again=False):
            if "flowers|Blumen" in avoid:
                return {"en": "plants", "de": "Pflanzen"}
            return {"en": "flowers", "de": "Blumen"}
    c = TestClient(create_app(tmp_path, Suggesting()))
    own(c)
    assert c.post("/api/categories/suggest", json={"name": "Blumen"}).json() == {"en": "flowers", "de": "Blumen", "by": "ai"}
    # Turned down, another wording comes; nothing was stored by either ask.
    assert c.post("/api/categories/suggest", json={"name": "Blumen", "avoid": ["flowers|Blumen"]}).json() == {"en": "plants", "de": "Pflanzen", "by": "ai"}
    row = next(r for r in c.get("/api/categories").json() if r["name"] == "Blumen")
    assert (row["en"], row["de"], row["source"]) == ("Blumen", "Blumen", None)


def test_the_six_built_in_categories_are_never_rows_of_their_own(catted):
    for built_in in ("food", "drinks", "household", "medicine", "hygiene", "other"):
        catted.post("/api/additions", json={"name": f"thing {built_in}", "quantity": 1, "category": built_in})
    assert catted.get("/api/categories").json() == []


def test_shown_gives_the_readers_language_and_falls_back_to_the_typed_word(tmp_path):
    db.create(tmp_path / "household.db")
    conn = db.connect(tmp_path / "household.db")
    conn.execute("INSERT INTO categories (name, en, de, source, created_at) VALUES ('Blumen', 'flowers', 'Blumen', 'model', '2026-12-04')")
    conn.execute("INSERT INTO categories (name, en, de, created_at) VALUES ('Snacks', 'Snacks', 'Snacks', '2026-12-04')")
    assert categories.shown(conn, "Blumen", "en") == "flowers"
    assert categories.shown(conn, "Blumen", "de") == "Blumen"
    assert categories.shown(conn, "Snacks", "de") == "Snacks"  # not translated yet: as it was typed
    assert categories.shown(conn, "food", "de") == "food"  # a built-in one is not a row here; the page translates it
    assert categories.shown(conn, None, "de") is None
    assert categories.missing(conn) == ["Snacks"]


def test_the_level_a_word_is_written_on_is_decided_by_code_not_the_model():
    """names.sides is shared with product names: an empty or over-long side is refused, and the model mislabelling the
    language does not move the typed word."""
    assert names.sides("Blumen", {"language": "en", "en": "flowers", "de": "Blumen"}, 40) == ("flowers", "Blumen")
    assert names.sides("School", {"language": "de", "en": "School", "de": "Schule"}, 40) == ("School", "Schule")
    assert names.sides("Blumen", {"language": "de", "en": "", "de": "Blumen"}, 40) is None
    assert names.sides("Blumen", {"language": "de", "en": "x" * 41, "de": "Blumen"}, 40) is None
