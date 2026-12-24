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


def test_a_second_reading_keeps_the_mark_a_line_already_has():
    """The real order: the first reading marks a line that costs the whole total, then the second reading is compared."""
    total = {"doubt": {"total": True}}
    first = [line("MILCH", 99) | total, line("BROT", 249) | total, line("KASSE", 500) | total]
    prep.doubtful(first, [line("MILCH", 99), line("BROT", 279)])
    assert [x["doubt"] for x in first] == [{"total": True}, {"total": True, "price_cents": 279}, {"total": True, "line": True}]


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
    both = ScriptedReader([answer(("MILCH", "0,99"), ("BROT", "2,49"), ("KASSE 3", "5,00"), total="5,00")] * 2
                          + [answer(("MILCH", "0,99"), ("BROT", "2,49"), ("KASSE 3", "5,10"), total="5,00")])
    both.reread = True
    assert both.read(photo, "r.png")["lines"][2]["doubt"] == {"total": True, "price_cents": 510}  # both marks reach the check page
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


def test_strips_are_held_against_the_total_only_once_joined(monkeypatch):
    """The last strip holds the total and few lines: on its own nothing there adds up, joined everything does."""
    photo = png(synth_receipts.draw(synth_receipts.plan(3)).convert("RGB"))
    monkeypatch.setattr(receipts.Reader, "pictures", lambda self, data, filename, steps: ["one", "two"] if "strips" in steps else ["whole"])
    reader = ScriptedReader([answer(("PFANNE", "5,00"), total=None), answer(("TOPF", "15,00"), ("GIR0", "20,00"), total="20,00")])
    reader.prep_steps = ["strips"]
    draft = reader.read(photo, "r.png")
    assert [x["raw_name"] for x in draft["lines"]] == ["PFANNE", "TOPF"]
    assert draft["left_out"] == [{"name": "GIR0", "price_cents": 2000}]
    alone = ScriptedReader([answer(("PFANNE", "20,00"), total=None), answer(("MILCH", "0,99"), total="20,99")])
    alone.prep_steps = ["strips"]
    assert [x["price_cents"] for x in alone.read(photo, "r.png")["lines"]] == [2000, 99]  # one line on a strip is not the whole receipt


def test_a_sharper_reading_says_what_it_left_out_itself():
    photo = png(synth_receipts.draw(synth_receipts.plan(3)).convert("RGB"))
    reader = ScriptedReader([answer(("MILCH", "0,99"), total="3,48"), answer(("MILCH", "0,99"), ("BROT", "2,49"), ("KASSE 3", "3,48"), total="3,48")])
    reader.answers[0]["items"].append({"name": "BRO", "price": "2,00", "category": "food"})
    draft = reader.read(photo, "r.png")
    assert draft["sharper"] and [x["name"] for x in draft["lines"]] == ["MILCH", "BROT"]
    assert draft["left_out"] == [{"name": "KASSE 3", "price_cents": 348}]


def test_a_sharper_reading_of_one_line_never_replaces_the_articles():
    """Four articles that don't add up, then only the milk at 1,29: given the total it "added up" and stood alone for 9,99."""
    photo = png(synth_receipts.draw(synth_receipts.plan(3)).convert("RGB"))
    first = answer(("MILCH", "1,29"), ("BROT", "2,49"), ("BUTTER", "2,19"), ("EIER", "2,99"), total="9,99")
    draft = ScriptedReader([first, answer(("MILCH", "1,29"), total="9,99")]).read(photo, "r.png")
    assert [(x["name"], x["price_cents"]) for x in draft["lines"]] == [("MILCH", 129), ("BROT", 249), ("BUTTER", 219), ("EIER", 299)]
    assert "sharper" not in draft and not receipts.adds_up(draft), "the check screen still says that something is missing"
    one = ScriptedReader([answer(("PFANNE", "9,99"), ("RABATTKARTE", "1,00"), total="9,99"), answer(("PFANNE", "9,99"), total="9,99")]).read(photo, "r.png")
    assert one["sharper"] and [x["price_cents"] for x in one["lines"]] == [999], "a single article that was read with its price still counts"


def test_a_coupon_found_later_takes_the_total_doubt_away():
    reader = receipts.Reader()
    reader.ask = lambda *a, **k: {"savings": [{"name": "COUPON", "amount": "-0,99"}]}
    draft = receipts.draft_from(answer(("KAFFEE", "6,49"), ("MILCH", "0,99"), total="6,49"))
    assert draft["lines"][0]["doubt"] == {"total": True}
    draft["lines"][1]["doubt"] = {"name": "MILC"}
    reader.find_savings(draft, "")
    assert receipts.adds_up(draft) and "doubt" not in draft["lines"][0] and draft["lines"][1]["doubt"] == {"name": "MILC"}


def test_an_article_named_like_a_till_line_comes_back_on_a_receipt_read_in_strips(monkeypatch):
    """Both strips saw it at their seam: it is one line, put back once, where it stood."""
    photo = png(synth_receipts.draw(synth_receipts.plan(3)).convert("RGB"))
    monkeypatch.setattr(receipts.Reader, "pictures", lambda self, data, filename, steps: ["one", "two"] if "strips" in steps else ["whole"])
    seam = [("BROT", "2,49"), ("CARD HOLDER", "5,00")]
    for first in (seam, seam[:1]):  # seen by both strips, or only by the second one, whose own BROT is gone after joining
        reader = ScriptedReader([answer(("MILCH", "0,99"), *first, total=None), answer(*seam, ("EIER", "3,00"), ("Bar", "20,00"), total="11,48")])
        reader.prep_steps = ["strips"]
        draft = reader.read(photo, "r.png")
        assert [x["raw_name"] for x in draft["lines"]] == ["MILCH", "BROT", "CARD HOLDER", "EIER"] and "dropped" not in draft
