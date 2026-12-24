# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""ML6: a receipt whose checks fail goes, alone, to a bigger model; its reading is kept only if it adds up."""
import io

from PIL import Image
from shared import *  # noqa: F403

from household import receipts


def png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (400, 600), "white").save(out, "PNG")
    return out.getvalue()


class ModelReader(receipts.Reader):
    """The real reading steps, with each model's answer given by name."""

    def __init__(self, answers):
        super().__init__(model="small")
        self.answers, self.models = answers, []

    def ask(self, schema, messages, longest=-1, temperature=0):
        if schema is receipts.SCHEMA:
            self.models.append(self.model)
            answer = self.answers[self.model]
            if isinstance(answer, Exception):
                raise answer
            return answer
        return {"lines": [], "savings": []}


def answer(*items, total):
    return {"store": "REWE", "date": "14.10.2026", "total": total, "items": [{"name": n, "price": p, "category": "food"} for n, p in items]}


WRONG = answer(("MILCH", "0,99"), ("BROT", "2,79"), total="3,48")
RIGHT = answer(("MILCH", "0,99"), ("BROT", "2,49"), total="3,48")


def test_a_receipt_that_doesnt_add_up_goes_to_the_bigger_model_and_its_reading_is_kept():
    reader = ModelReader({"small": WRONG, "big:14b": RIGHT})
    reader.bigger = "big:14b"
    draft = reader.read(png(), "r.png")
    assert reader.models == ["small", "small", "big:14b"] and reader.model == "small"  # the sharper read first, then the bigger model
    assert [x["price_cents"] for x in draft["lines"]] == [99, 249]
    assert draft["cascade"]["model"] == "big:14b" and draft["cascade"]["kept"] is True


def test_when_the_bigger_model_doesnt_help_the_first_reading_stays_and_says_so():
    reader = ModelReader({"small": WRONG, "big:14b": answer(("MILCH", "0,99"), ("BROT", "2,89"), total="3,48")})
    reader.bigger = "big:14b"
    draft = reader.read(png(), "r.png")
    assert [x["price_cents"] for x in draft["lines"]] == [99, 279] and draft["cascade"] == {"model": "big:14b", "why": "sum", "kept": False}
    away = ModelReader({"small": WRONG, "big:14b": receipts.ReaderError("model_too_big")})
    away.bigger = "big:14b"
    gone = away.read(png(), "r.png")
    assert gone["cascade"]["failed"] and [x["price_cents"] for x in gone["lines"]] == [99, 279] and away.model == "small"


def test_one_line_from_the_bigger_model_never_replaces_the_articles():
    reader = ModelReader({"small": WRONG, "big:14b": answer(("MILCH", "0,99"), total="3,48")})
    reader.bigger = "big:14b"
    draft = reader.read(png(), "r.png")
    assert [x["price_cents"] for x in draft["lines"]] == [99, 279] and draft["cascade"]["kept"] is False


def test_no_cascade_when_it_adds_up_or_none_is_chosen():
    fine = ModelReader({"small": RIGHT, "big:14b": RIGHT})
    fine.bigger = "big:14b"
    assert "cascade" not in fine.read(png(), "r.png") and fine.models == ["small"]
    off = ModelReader({"small": WRONG})
    assert "cascade" not in off.read(png(), "r.png") and off.models == ["small", "small"]  # the second is the sharper read


def test_an_admin_chooses_the_bigger_model(tmp_path):
    reader = FakeReader()
    c = TestClient(create_app(tmp_path, reader))
    admin = c.post("/api/people", json={"name": "Hanna", "language": "de"}).json()["id"]
    assert c.put("/api/reading", json={"by": admin, "bigger": "qwen3.5:9b"}).json()["bigger"] == "qwen3.5:9b"
    assert reader.bigger == "qwen3.5:9b"
    assert c.put("/api/reading", json={"by": admin, "bigger": "bad name; rm"}).status_code == 422
    again = FakeReader()
    TestClient(create_app(tmp_path, again))
    assert again.bigger == "qwen3.5:9b"
    c.put("/api/reading", json={"by": admin, "bigger": ""})
    assert reader.bigger is None
