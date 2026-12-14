# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""ML0: made-up receipts. The same seed gives the same picture and answer, and every answer adds up to its total."""
import io
import pathlib
import sys
from decimal import Decimal

from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "proof"))
import synth_receipts  # noqa: E402
from scoring import want_cents  # noqa: E402


def test_the_same_seed_gives_the_same_receipt():
    first, again, other = synth_receipts.receipt(7), synth_receipts.receipt(7), synth_receipts.receipt(8)
    assert first == again and first[0] != other[0]


def test_every_answer_adds_up_to_its_total():
    for seed in range(1, 41):
        answer = synth_receipts.receipt(seed)[1]
        assert sum(want_cents(Decimal(str(x["price"]))) for x in answer["items"]) == want_cents(answer["total"]), seed
        assert answer["items"] and all(x["name"] and x["price"] for x in answer["items"])


def test_the_set_covers_every_chain_and_every_photo_problem():
    plans = [synth_receipts.plan(seed) for seed in range(1, 61)]
    assert {p["chain"] for p in plans} == set(synth_receipts.CHAINS)
    problems = {p for seed in range(1, 61) for p in synth_receipts.receipt(seed)[1]["problems"]}
    assert problems == set(synth_receipts.PROBLEMS)
    kinds = [x for p in plans for x in p["answer"]["items"]]
    assert any(x.get("coupon") for x in kinds) and any(x["name"] == "Pfand" for x in kinds) and any(x.get("quantity") for x in kinds)


def test_a_receipt_is_a_photo_the_app_can_take(client):
    data, answer = synth_receipts.receipt(3)
    picture = Image.open(io.BytesIO(data))
    assert picture.format == "JPEG" and picture.size[0] > 500 and answer["synthetic"] is True
    c, _ = client
    assert c.post("/api/scan", files={"file": ("synth.jpg", data)}).status_code == 200  # the fake reader stands in for the AI


def test_build_writes_each_picture_with_its_answer(tmp_path):
    made = synth_receipts.build(1, 3, tmp_path)
    assert [p.name for p in made] == ["synth-0001.jpg", "synth-0002.jpg", "synth-0003.jpg"]
    assert all(p.with_suffix(".json").exists() for p in made)
