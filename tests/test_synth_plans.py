# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""F3's made-up plans: the same seed gives the same papers, and every answer really stands in the document code reads.

Without this, the floor could stop testing anything in silence: an answers file that names a date the document does not
print would score the reader against nothing, and a document whose dates code cannot find would fail the reader for the
generator's mistake.
"""
import json
import pathlib
import sys
from datetime import date

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "proof"))
import synth_plans  # noqa: E402

from household import plans  # noqa: E402


def built(tmp_path: pathlib.Path, seed: int = 1) -> pathlib.Path:
    sys.argv = ["synth_plans.py", "--out", str(tmp_path), "--seed", str(seed)]
    synth_plans.main()
    return tmp_path


def test_the_same_seed_gives_the_same_papers(tmp_path):
    one, two = built(tmp_path / "a"), built(tmp_path / "b")
    three = built(tmp_path / "c", seed=2)
    for name, _build, _part, kind in synth_plans.DOCS:
        same = (one / f"{name}.{kind}").read_bytes() == (two / f"{name}.{kind}").read_bytes()
        assert same, f"{name} differs between two runs of the same seed"
    assert (one / "kita-jahr.pdf").read_bytes() != (three / "kita-jahr.pdf").read_bytes()


def test_every_answer_stands_in_the_pdf_and_code_finds_it(tmp_path):
    folder = built(tmp_path)
    for name, _build, _part, kind in synth_plans.DOCS:
        if kind != "pdf":  # a photo has no text to read; only the AI reads those
            continue
        texts = plans.page_texts((folder / f"{name}.{kind}").read_bytes())
        years = plans.Years("\n".join(texts), date(2026, 9, 1))
        rows = [r for text in texts for r in plans.code_rows(plans.found_on_page(text, years))]
        want = json.loads((folder / f"{name}.{kind}.answers.json").read_text())["rows"]
        found = {(r["starts_on"], r["ends_on"]) for r in rows}
        for row in want:
            assert (row["starts_on"], row["ends_on"]) in found, f"{name}: the answer {row['title']} is not in the file"


def test_the_answers_say_they_are_made_up(tmp_path):
    folder = built(tmp_path)
    for path in folder.glob("*.answers.json"):
        assert json.loads(path.read_text())["made_up"] is True
