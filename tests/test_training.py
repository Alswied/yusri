# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Training data (ML8): off by default, and a family that never switches it on sees no change. When an admin switches
it on, a grown-up's own Ask answers get ✓ / ✗, and, as a separate choice, a confirmed receipt's photo is kept beside
its answer file. A child's questions and scans are never collected; photos are written only on confirm and never
reach backups or exports; delete-all removes everything; the export reads the checked questions directly."""
import importlib.util
import re

import pytest
from shared import *  # noqa: F403

from household import ask as ask_module, pin, training

spec = importlib.util.spec_from_file_location("export_training", pathlib.Path(__file__).parent.parent / "scripts" / "export_training.py")
export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(export)

JPEG = b"\xff\xd8\xff\xe0" + b"receipt-photo" * 10


@pytest.fixture
def family(tmp_path):
    """Hanna (admin, the first person), Lena (grown-up) and Selim (child)."""
    reader = FakeReader()
    c = TestClient(create_app(tmp_path, reader))
    ids = {n: c.post("/api/people", json={"name": n}).json()["id"] for n in ("Hanna", "Lena", "Selim")}
    c.post("/api/kids", json={"person_id": ids["Selim"], "born_on": "2018-04-15", "language": "en"})
    return c, reader, ids, tmp_path


def switch(c, by, on=True, photos=False):
    return c.put("/api/training", json={"by": by, "on": on, "photos": photos})


def ask(c, reader, pid, text="we need milk", action="shopping_add"):
    reader.understood = {"action": action, "product": "milk"}
    return c.post("/api/ask", json={"text": text, "person_id": pid}).json()


def scan_photo(c, pid):
    return c.post("/api/scan", files={"file": ("r.jpg", JPEG, "image/jpeg")}, data={"person_id": str(pid)}).json()


def confirm(c, draft, **changes):  # as the page sends it: who confirmed
    body = {"store": draft["store"], "date": draft["date"], "total_cents": draft["total_cents"], "lines": draft["lines"],
            "person_id": 1} | changes
    return c.post(f"/api/drafts/{draft['id']}/confirm", json=body)


def files(folder):
    where = training.folder(folder)
    return sorted(f.name for f in where.iterdir()) if where.exists() else []


def test_off_by_default_and_nothing_changes(family):
    c, reader, ids, folder = family
    assert c.get(f"/api/training?by={ids['Hanna']}").json() | {"counts": None, "choices": None} == {
        "on": False, "photos": False, "by": None, "at": None, "counts": None, "choices": None}
    r = ask(c, reader, ids["Hanna"])
    assert "check" not in r  # no ✓ / ✗ under the answer
    assert c.post("/api/ask/check", json={"request_id": r["request_id"], "person_id": ids["Hanna"], "right": True}).json()["detail"] == "training_off"
    draft = scan_photo(c, ids["Hanna"])
    assert confirm(c, draft).status_code == 201
    assert files(folder) == [] and not (folder / "training").exists()
    assert "training" not in {p["key"] for p in c.get("/api/storage").json()["parts"]}  # Data and backup looks as before


def test_only_an_admin_switches_it_and_reads_it(family):
    c, _, ids, _ = family
    assert switch(c, ids["Lena"]).status_code == 403
    assert c.get(f"/api/training?by={ids['Lena']}").status_code == 403
    assert c.post("/api/training/delete", json={"by": ids["Lena"]}).status_code == 403
    v = switch(c, ids["Hanna"], photos=True).json()
    assert v["on"] and v["photos"] and v["counts"]["worth"] == {"ask": 200, "receipts": 100, "receipts_most": 200}
    assert v["choices"] == training.CHOICES
    assert switch(c, ids["Hanna"], on=False, photos=True).json()["photos"] is False  # off stops keeping photos too


def test_the_routes_are_admin_only_and_never_for_a_child():
    assert pin.admin_only("GET", "/api/training") and pin.admin_only("PUT", "/api/training") and pin.admin_only("POST", "/api/training/delete")
    assert not pin.child_may("POST", "/api/ask/check", pin.levels({"ask": "on"}))


def test_right_and_wrong_are_kept_on_the_persons_own_question(family):
    c, reader, ids, folder = family
    switch(c, ids["Hanna"])
    right, wrong, unsure = (ask(c, reader, ids["Lena"], t) for t in ("we need milk", "what's on tomorrow", "hmm"))
    assert right["check"] is True
    post = lambda r, **b: c.post("/api/ask/check", json={"request_id": r["request_id"], "person_id": ids["Lena"]} | b)  # noqa: E731
    assert post(right, right=True).json() == {"ok": True, "checked": "right", "meant": None}
    assert post(wrong, right=False, meant="calendar_query").json()["meant"] == "calendar_query"
    assert post(unsure, right=False).json()["checked"] == "wrong"
    assert post(right, right=False, meant="delete_everything").json()["detail"] == "bad_choice"
    other = c.post("/api/ask/check", json={"request_id": right["request_id"], "person_id": ids["Hanna"], "right": False})
    assert other.json()["detail"] == "not_found"  # only your own questions, even for an admin
    n = c.get(f"/api/training?by={ids['Hanna']}").json()["counts"]
    assert (n["right"], n["corrected"], n["unsure"], n["questions"]) == (1, 1, 1, 2)


def test_a_childs_questions_are_never_collected(family):
    c, reader, ids, folder = family
    switch(c, ids["Hanna"])
    r = ask(c, reader, ids["Selim"])
    assert "check" not in r
    assert c.post("/api/ask/check", json={"request_id": r["request_id"], "person_id": ids["Selim"], "right": True}).json()["detail"] == "child_not_allowed"
    # Signed in as the child: the middleware refuses it before the route, whatever the parent allowed
    sign = c.post("/api/session", json={"person_id": ids["Selim"]})
    assert sign.status_code in (200, 403)  # an untrusted device may not choose a child at all
    if sign.status_code == 200:
        assert "check" not in ask(c, reader, ids["Selim"])
        assert c.post("/api/ask/check", json={"request_id": r["request_id"], "person_id": ids["Selim"], "right": True}).status_code == 403


def test_a_signed_in_phone_marks_only_as_itself(family):
    c, reader, ids, _ = family
    switch(c, ids["Hanna"])
    r = ask(c, reader, ids["Lena"])
    c.post("/api/session", json={"person_id": ids["Hanna"]})
    assert c.post("/api/ask/check", json={"request_id": r["request_id"], "person_id": ids["Lena"], "right": True}).json()["detail"] == "not_you"


def test_photos_are_kept_only_on_confirm_with_the_saved_answer(family):
    c, reader, ids, folder = family
    switch(c, ids["Hanna"], photos=True)
    thrown = scan_photo(c, ids["Hanna"])
    c.delete(f"/api/drafts/{thrown['id']}")
    draft = scan_photo(c, ids["Hanna"])
    assert files(folder) == []  # scanned, not confirmed: nothing on disk
    lines = [x | {"name": "Butter (edited)"} if x["name"] == "Butter" else x for x in draft["lines"]]
    rid = confirm(c, draft, store="Rewe City", lines=lines).json()["id"]
    assert files(folder) == [f"{rid}.jpg", f"{rid}.json"]
    assert (training.folder(folder) / f"{rid}.jpg").read_bytes() == JPEG
    a = json.loads((training.folder(folder) / f"{rid}.json").read_text())
    assert a["store"] == "Rewe City" and a["total"] == 3.78 and all(i["name"] and i["price"] is not None for i in a["items"])
    assert c.get(f"/api/training?by={ids['Hanna']}").json()["counts"]["receipts"] == 1  # the thrown-away scan is not one
    # The scan that was thrown away never comes back, even if its draft id were confirmed later
    assert c.post(f"/api/drafts/{thrown['id']}/confirm", json={"store": "x", "date": draft["date"], "lines": draft["lines"]}).status_code == 404


def test_a_childs_scan_and_a_pdf_are_never_kept(family):
    c, reader, ids, folder = family
    switch(c, ids["Hanna"], photos=True)
    confirm(c, scan_photo(c, ids["Selim"]), person_id=ids["Selim"])
    pdf = c.post("/api/scan", files={"file": ("r.pdf", b"%PDF-1.4 receipt", "application/pdf")}, data={"person_id": str(ids["Hanna"])}).json()
    confirm(c, pdf)
    assert files(folder) == []


def test_a_correction_moves_the_photo_and_a_deleted_receipt_takes_it(family):
    c, reader, ids, folder = family
    switch(c, ids["Hanna"], photos=True)
    draft = scan_photo(c, ids["Hanna"])
    rid = confirm(c, draft).json()["id"]
    r = c.get(f"/api/receipts/{rid}").json()
    lines = [{k: x.get(k) for k in ("name", "quantity", "category", "price_cents", "raw_name", "purchase_id") if k in x} | {"purchase_id": x.get("id")}
             for x in r["lines"]]
    new = c.put(f"/api/receipts/{rid}", json={"person_id": ids["Hanna"], "store": "Edeka", "date": draft["date"], "total_cents": draft["total_cents"], "lines": lines}).json()["id"]
    assert files(folder) == [f"{new}.jpg", f"{new}.json"]
    assert json.loads((training.folder(folder) / f"{new}.json").read_text())["store"] == "Edeka"
    c.delete(f"/api/receipts/{new}")
    assert files(folder) == []


def test_photos_never_reach_backups_or_exports(family):
    c, reader, ids, folder = family
    switch(c, ids["Hanna"], photos=True)
    confirm(c, scan_photo(c, ids["Hanna"]))
    assert c.post("/api/backup", json={}).status_code in (200, 201)
    backup = c.get("/api/backup").content
    assert b"receipt-photo" not in backup and b"training/receipts" not in backup
    assert b"receipt-photo" not in c.get("/api/export/purchases.csv").content
    assert not list((folder / "backups").glob("*.jpg"))
    assert "training" in {p["key"] for p in c.get("/api/storage").json()["parts"]}  # its room is shown


def test_held_photos_are_few_and_only_in_memory():
    held = training.Held()
    for n in range(training.HOLD_COUNT + 3):
        held.hold(n, JPEG)
    assert len(held.photos) == training.HOLD_COUNT and held.take(0) is None and held.take(training.HOLD_COUNT + 2)
    held.hold(99, b"%PDF")  # not a photo the trainer can use
    assert held.take(99) is None


def test_delete_all_removes_every_mark_and_photo_but_keeps_the_questions(family):
    c, reader, ids, folder = family
    switch(c, ids["Hanna"], photos=True)
    r = ask(c, reader, ids["Hanna"])
    c.post("/api/ask/check", json={"request_id": r["request_id"], "person_id": ids["Hanna"], "right": True})
    confirm(c, scan_photo(c, ids["Hanna"]))
    (training.folder(folder) / "notes.txt").write_text("mine")  # something the family put there stays
    gone = c.post("/api/training/delete", json={"by": ids["Hanna"]}).json()
    assert gone["deleted"] == {"marks": 1, "files": 2} and gone["counts"]["questions"] == 0 and gone["counts"]["receipts"] == 0
    assert files(folder) == ["notes.txt"]
    assert c.get("/api/receipts").json() and c.app.state.ctx.held.photos == {}


def test_erasing_a_child_leaves_nothing_collected(family):
    c, reader, ids, folder = family
    switch(c, ids["Hanna"], photos=True)
    ask(c, reader, ids["Selim"])
    assert c.post(f"/api/kids/{ids['Selim']}/erase", json={"by": ids["Hanna"], "name": "Selim"}).status_code == 200
    conn = db.connect(folder / "household.db")
    assert conn.execute("SELECT COUNT(*) FROM requests WHERE person_id = ?", (ids["Selim"],)).fetchone()[0] == 0
    assert files(folder) == []


def test_the_export_reads_the_checked_questions_without_a_csv(family, tmp_path_factory):
    c, reader, ids, folder = family
    switch(c, ids["Hanna"])
    marks = [("we need milk", "shopping_add", True, None), ("what's on friday", "task_query", False, "calendar_query"),
             ("no idea", "chat", False, None), ("when is the bin", "waste_query", True, None)]
    for text, action, right, meant in marks:
        r = ask(c, reader, ids["Lena"], text, action)
        c.post("/api/ask/check", json={"request_id": r["request_id"], "person_id": ids["Lena"], "right": right, "meant": meant})
    child = ask(c, reader, ids["Selim"], "secret child question")
    conn = db.connect(folder / "household.db")
    conn.execute("UPDATE requests SET checked = 'right' WHERE id = ?", (child["request_id"],))  # even if one slipped in
    conn.commit()
    out = tmp_path_factory.mktemp("out")
    export.main(["ask", "--db", str(folder / "household.db"), "--checked", "--out", str(out)])
    rows = [json.loads(line) for f in ("train", "valid") for line in (out / f"{f}.jsonl").open()]
    got = [(r["messages"][1]["content"], json.loads(r["messages"][2]["content"])["action"]) for r in rows]
    assert got == [("we need milk", "shopping_add"), ("what's on friday", "calendar_query"), ("when is the bin", "waste_query")]
    export.main(["ask", "--db", str(folder / "household.db"), "--out", str(out)])  # the CSV way still works, without the child
    assert "secret child question" not in (out / "ask_review.csv").read_text()


def test_the_page_lists_the_same_choices_and_every_choice_has_words():
    js = (WEB / "pages" / "training.js").read_text()
    assert re.findall(r'"(\w+)"', re.search(r"const TRAINING_CHOICES = \[(.*?)\];", js, re.S)[1]) == training.CHOICES
    english, german = text_tables(page_js())
    for key in [f"meant_{a}" for a in training.CHOICES] + ["meant_unsure", "about_training", "askq_finetune"]:
        assert f"{key}:" in english and f"{key}:" in german, key
    assert set(training.CHOICES) <= set(ask_module.FORMS)  # each is an action the AI picks from


MOVING = [("en", "Do the training photos move to a new computer?", {"action": "app_help", "topic": "backup"}, "finetune"),
          ("de", "Ziehen die Trainingsfotos mit auf einen neuen Computer um?", {"action": "chat"}, "finetune"),
          ("en", "What isn't in the moving backup?", {"action": "app_help", "topic": "backup"}, "backup"),
          ("de", "Was fehlt beim Umzug auf einen neuen Computer?", {"action": "app_help", "topic": "backup"}, "backup")]


@pytest.mark.parametrize("lang,text,pick,topic", MOVING)
def test_ask_says_kept_photos_stay_behind_when_moving(family, lang, text, pick, topic):
    """Hanna, 2026-11-27: moving to a new computer must say what to do with the training photos."""
    c, reader, ids, _ = family
    reader.wrote = "NOT_IN_GUIDE"  # the whole topic, as the guide writes it
    reader.understood = pick
    r = c.post("/api/ask", json={"text": text, "language": lang, "person_id": ids["Hanna"]}).json()
    assert r["guide"] == topic, (text, r)
    assert any("training" in x and "backup" in x.lower() for x in [r["text"], *(row["text"] for row in r["rows"])]), r


def test_the_moving_card_and_the_info_name_the_training_folder():
    data = (WEB / "pages" / "data.js").read_text()
    assert 'p.key === "training" && p.bytes > 0) && el("p", { class: "small" }, icon("info"), " ", t("move_training"))' in data
    assert 'place(t("places_training"), part.training.path)' in data
    english, german = text_tables(page_js())
    for key in ("move_training", "places_training", "training_photos_move", "training_collect_short", "training_photos_short", "training_worth", "training_delete_what"):
        assert f"{key}:" in english and f"{key}:" in german, key
    page = (WEB / "pages" / "training.js").read_text()
    assert page.count("why(t(") == 3  # every card's long text sits behind its own ⓘ
