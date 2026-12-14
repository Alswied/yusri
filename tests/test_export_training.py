# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""scripts/export_training.py writes files for fine-tuning by hand (docs/FINE_TUNING.md): checked questions, and
receipt photos with their answer files. It reads a copy and never the real database."""
import importlib.util

from shared import *  # noqa: F403

spec = importlib.util.spec_from_file_location("export_training", pathlib.Path(__file__).parent.parent / "scripts" / "export_training.py")
export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(export)


def test_questions_go_through_a_check_before_they_are_training(asked, tmp_path):
    c, reader, folder = asked
    for text, action in (("we need milk", "shopping_add"), ("what expires?", "pantry_query"), ("hi there joke", "chat")):
        reader.understood = {"action": action}
        c.post("/api/ask", json={"text": text})
    out = tmp_path / "ask"
    export.main(["ask", "--db", str(folder / "household.db"), "--out", str(out)])
    rows = list(csv.DictReader((out / "ask_review.csv").open()))
    assert [r["text"] for r in rows] == ["we need milk", "what expires?", "hi there joke"]
    rows[2]["action"] = "not_an_action"  # a typo in the check is skipped, never trained on
    with (out / "ask_review.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, ["at", "text", "action"])
        w.writeheader()
        w.writerows(rows)
    export.main(["ask", "--ask-csv", str(out / "ask_review.csv"), "--out", str(out)])
    train = [json.loads(line) for line in (out / "train.jsonl").open()]
    valid = [json.loads(line) for line in (out / "valid.jsonl").open()]
    assert len(train) + len(valid) == 2 and valid  # the newest is held back to check on
    assert train[0]["messages"][1]["content"] == "we need milk" and json.loads(train[0]["messages"][2]["content"]) == {"action": "shopping_add"}


def test_receipts_need_an_answer_file_and_the_real_database_is_refused(tmp_path):
    photos = tmp_path / "photos"
    photos.mkdir()
    for n in (1, 2, 3):
        (photos / f"r{n}.jpeg").write_bytes(b"x")
    for n in (1, 2):
        (photos / f"r{n}.json").write_text(json.dumps({"store": "Netto", "date": "01.11.26", "total": "1,29", "items": [{"name": "MILCH", "price": "1,29"}]}))
    export.main(["receipts", "--photos", str(photos), "--out", str(tmp_path / "r")])
    rows = [json.loads(line) for f in ("train", "valid") for line in (tmp_path / "r" / f"{f}.jsonl").open()]
    assert len(rows) == 2 and json.loads(rows[0]["messages"][1]["content"][0]["text"])["items"][0]["name"] == "MILCH"
    with pytest.raises(SystemExit):
        export.main(["ask", "--db", str(export.ROOT / "data" / "household.db"), "--out", str(tmp_path / "no")])
