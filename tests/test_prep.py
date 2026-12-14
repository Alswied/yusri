# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""ML5: preparing a receipt photo (crop, straighten, contrast, strips) and marking only the fields two readings saw
differently."""
import base64
import io
import pathlib
import sys

from PIL import Image, ImageDraw
from shared import *  # noqa: F403

from household import prep, receipts

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "proof"))
import synth_receipts  # noqa: E402


def png(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def test_the_receipt_is_found_on_the_table():
    table = Image.new("RGB", (1000, 1400), (90, 90, 90))
    table.paste(synth_receipts.draw(synth_receipts.plan(5)).convert("RGB").resize((400, 900)), (300, 250))
    cut = prep.crop(table)
    assert 400 <= cut.width <= 460 and 900 <= cut.height <= 980
    paper = synth_receipts.draw(synth_receipts.plan(5)).convert("RGB")
    assert prep.crop(paper).size == paper.size  # the paper fills the picture already


def test_a_tilted_receipt_is_straightened():
    clean = synth_receipts.draw(synth_receipts.plan(7)).convert("RGB")
    assert abs(prep.skew_angle(clean)) <= 0.5
    tilted = clean.rotate(4, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=(250, 250, 250))
    assert abs(prep.skew_angle(tilted) + 4) <= 1
    assert prep.deskew(clean) is clean


def test_faded_print_is_stretched_to_black_and_white():
    faded = Image.new("L", (200, 100), 200)
    ImageDraw.Draw(faded).rectangle((50, 30, 150, 60), fill=150)
    lo, hi = prep.contrast(faded).convert("L").getextrema()
    assert lo < 20 and hi > 235


def test_a_long_receipt_is_cut_into_overlapping_strips():
    long = Image.new("RGB", (500, 3000), "white")
    pieces = prep.strips(long)
    assert len(pieces) >= 3 and all(p.width == 500 for p in pieces)
    assert sum(p.height for p in pieces) > 3000  # they overlap
    assert prep.strips(Image.new("RGB", (500, 1000), "white")) == [prep.strips(Image.new("RGB", (500, 1000), "white"))[0]]
    assert len(prep.prepare(png(long), ["strips"])) == len(pieces) and len(prep.prepare(png(long), [])) == 1


def line(name, cents, quantity=1):
    return {"name": name, "price_cents": cents, "quantity": quantity}


def test_lines_read_twice_at_a_seam_are_kept_once():
    top = [line("MILCH", 99), line("BROT", 249), line("BUTTER", 199)]
    bottom = [line("BROT", 249), line("BUTTER", 199), line("EIER", 299)]
    assert [x["name"] for x in prep.join_strips([top, bottom])] == ["MILCH", "BROT", "BUTTER", "EIER"]
    assert [x["name"] for x in prep.join_strips([top, [line("KAESE", 399)]])] == ["MILCH", "BROT", "BUTTER", "KAESE"]


def test_only_fields_the_two_readings_saw_differently_are_marked():
    first = [line("MILCH", 99), line("BROT", 249), line("BUTTER", 199, 2), line("EIER", 299)]
    second = [line("MILCH", 99), line("BROT", 279), line("BUTER", 199, 1)]
    prep.doubtful(first, second)
    assert [x.get("doubt") for x in first] == [None, {"price_cents": 279}, {"name": "BUTER", "quantity": 1}, {"line": True}]


class ScriptedReader(receipts.Reader):
    """The real reading steps, with the AI's answers given in order."""

    def __init__(self, answers):
        super().__init__()
        self.answers, self.images = list(answers), []

    def ask(self, schema, messages, longest=-1, temperature=0):
        self.images += [img for m in messages for img in m.get("images", [])]
        if schema is receipts.SCHEMA:
            return self.answers.pop(0)
        return {"lines": [], "savings": []}


def answer(*items, total):
    return {"store": "REWE", "date": "14.10.2026", "total": total, "items": [{"name": n, "price": p, "category": "food"} for n, p in items]}


def test_a_receipt_that_doesnt_add_up_is_read_twice_and_marked():
    photo = png(synth_receipts.draw(synth_receipts.plan(3)).convert("RGB"))
    reader = ScriptedReader([answer(("MILCH", "0,99"), ("BROT", "2,49"), total="3,78"), answer(("MILCH", "0,99"), ("BROT", "2,49"), total="3,78"),
                             answer(("MILCH", "0,99"), ("BROT", "2,79"), total="3,78")])  # first, the sharper read (no help), the re-read
    reader.reread = True
    draft = reader.read(photo, "r.png")
    assert draft["read_twice"] and [x.get("doubt") for x in draft["lines"]] == [None, {"price_cents": 279}]
    quiet = ScriptedReader([answer(("MILCH", "0,99"), ("BROT", "2,49"), total="3,48")])
    quiet.reread = True
    assert "read_twice" not in quiet.read(photo, "r.png")  # it adds up: read once


def test_strips_are_read_one_by_one_and_joined():
    long = png(Image.new("RGB", (500, 3000), "white"))
    pieces = len(prep.strips(Image.new("RGB", (500, 3000), "white")))
    answers = [answer(("MILCH", "0,99"), total=None)] + [answer(("MILCH", "0,99"), ("BROT", "2,49"), total=None)] * (pieces - 2) + [answer(("BROT", "2,49"), ("EIER", "1,00"), total="4,48")]
    reader = ScriptedReader(answers)
    reader.prep_steps = ["strips"]
    draft = reader.read(long, "long.png")
    assert [x["name"] for x in draft["lines"]] == ["MILCH", "BROT", "EIER"] and draft["total_cents"] == 448


def test_an_admin_keeps_the_steps_that_help(tmp_path):
    reader = FakeReader()
    c = TestClient(create_app(tmp_path, reader))
    admin = c.post("/api/people", json={"name": "Hanna", "language": "de"}).json()["id"]
    assert c.get("/api/reading").json() == {"steps": [], "reread": False, "bigger": None, "choices": list(prep.STEPS)}
    assert c.put("/api/reading", json={"by": admin, "steps": ["deskew", "made-up"], "reread": True}).json() == {"steps": ["deskew"], "reread": True, "bigger": None}
    assert reader.prep_steps == ["deskew"] and reader.reread is True
    lena = c.post("/api/people", json={"name": "Lena", "language": "de"}).json()["id"]
    assert c.put("/api/reading", json={"by": lena, "steps": []}).json()["detail"] == "admin_only"
    again = FakeReader()
    TestClient(create_app(tmp_path, again))
    assert again.prep_steps == ["deskew"]  # kept for the next start


def test_a_receipt_that_doesnt_add_up_is_read_again_sharper_and_kept_only_if_it_then_adds_up():
    """Hadi, 11 Dec 2026: Bizim's small "F-Lebensmittel 0,20" was joined to the line above and "aabrot 8,00" skipped. At
    2400 px the model read every line. The sharper reading replaces the lines only when it adds up to the total."""
    photo = png(Image.new("RGB", (900, 3000), "white"))
    first = answer(("Wassermelonenkerne F-Lebensmittel", "2,29"), ("Bananen", "1,86"), total="12,35")
    sharp = answer(("Wassermelonenkerne", "2,29"), ("F-Lebensmittel", "0,20"), ("aabrot(10St *0,80 €/St)", "8,00"), ("Bananen", "1,86"), total="12,35")
    reader = ScriptedReader([first, sharp])
    draft = reader.read(photo, "r.jpg")
    assert [(x["name"], x["quantity"], x["price_cents"]) for x in draft["lines"]] == [
        ("Wassermelonenkerne", 1, 229), ("F-Lebensmittel", 1, 20), ("aabrot", 10, 800), ("Bananen", 1, 186)]
    assert draft["sharper"] and draft["store"] == "REWE" and receipts.adds_up(draft)
    sizes = [max(Image.open(io.BytesIO(base64.b64decode(img))).size) for img in reader.images]
    assert sizes[0] == receipts.MAX_SIDE and sizes.count(receipts.SHARP_SIDE) == 1  # the first read, and one sharper one
    still_wrong = ScriptedReader([first, answer(("Wassermelonenkerne", "2,29"), ("aabrot", "8,00"), ("Bananen", "1,86"), total="12,35")])
    kept = still_wrong.read(photo, "r.jpg")
    assert "sharper" not in kept and [x["price_cents"] for x in kept["lines"]] == [229, 186]
    fine = ScriptedReader([answer(("Bananen", "1,86"), total="1,86")])
    assert "sharper" not in fine.read(photo, "r.jpg")  # adds up at once: read once (a second read would find no answer left)
