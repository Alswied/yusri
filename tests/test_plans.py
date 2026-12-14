# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""F3: plans from PDFs and photos. Code finds the dates, the AI makes rows page by page, and code checks the AI's dates."""
from datetime import date

import pytest
from shared import *  # noqa: F403

from household import plans

TODAY = date(2026, 11, 15)
ROLLING = plans.Years("", TODAY)


def dates(line, years=ROLLING):
    return [(f["start"], f["end"]) for f in plans.find_dates(line, years)]


@pytest.mark.parametrize("line, found", [
    ("Elternabend 14.10.2027", [("2027-10-14", None)]),
    ("Elternabend 14.10.27", [("2027-10-14", None)]),
    ("Zeugnisse 2027-01-29", [("2027-01-29", None)]),
    ("Match 14/03/2027", [("2027-03-14", None)]),
    ("Weihnachtsferien 23.12.–02.01.", [("2026-12-23", "2027-01-02")]),
    ("Weihnachtsferien vom 23.12. bis 02.01.", [("2026-12-23", "2027-01-02")]),
    ("Herbstferien 14.–18.10.2027", [("2027-10-14", "2027-10-18")]),
    ("Mo 14.12. Elternabend", [("2026-12-14", None)]),
    ("Montag, 14.12. Elternabend", [("2026-12-14", None)]),
    ("14. Dezember Laternenfest", [("2026-12-14", None)]),
    ("14. Dez. 2027 Feier", [("2027-12-14", None)]),
    ("23. Dezember bis 2. Januar geschlossen", [("2026-12-23", "2027-01-02")]),
    ("14.–18. Dezember Projektwoche", [("2026-12-14", "2026-12-18")]),
    ("Picture day on December 14th", [("2026-12-14", None)]),
    ("14 March 2027 match", [("2027-03-14", None)]),
    ("KW 51 Projektwoche", [("2026-12-14", "2026-12-18")]),
    ("Kalenderwoche 2: Skifreizeit", [("2027-01-11", "2027-01-15")]),
    ("Preis 1.5 km für 3.50 €, Treffen 9.30 Uhr", []),
])
def test_dates_in_every_way_plans_write_them(line, found):
    assert dates(line) == found


def test_times_on_a_line():
    assert [(f["start_time"], f["end_time"]) for f in plans.find_dates("Sommerfest 3.7.2027, 15–18 Uhr", ROLLING)] == [("15:00", "18:00")]
    assert [(f["start_time"], f["end_time"]) for f in plans.find_dates("Nikolaus 5.12. 9.30–11.00", ROLLING)] == [("09:30", "11:00")]
    assert [(f["start_time"], f["end_time"]) for f in plans.find_dates("Laternenfest 11.11.2027 17:00 bis 18:30", ROLLING)] == [("17:00", "18:30")]
    assert [(f["start_time"], f["end_time"]) for f in plans.find_dates("Elternabend 14.12. 19 Uhr", ROLLING)] == [("19:00", None)]


def test_the_year_of_a_date_without_one():
    school = plans.Years("Termine im Kita-Jahr 2026/27", TODAY)
    assert dates("Laternenfest 11.11.", school) == [("2026-11-11", None)] and dates("Sommerfest 3.7.", school) == [("2027-07-03", None)]
    assert dates("Elternabend 15.9.", school) == [("2026-09-15", None)]  # already past, but the school year says 2026
    both = plans.Years("Ferien 2026 und 2027", TODAY)
    assert dates("Osterferien 29.3.–9.4.", both) == [("2027-03-29", "2027-04-09")]
    printed = plans.Years("Spielplan Saison 2027", TODAY)
    assert dates("Spiel 14.2.", printed) == [("2027-02-14", None)]  # a printed year wins
    assert dates("Elternabend 1.9.") == [("2027-09-01", None)]  # no year anywhere: the next one, from two months ago
    assert dates("Laternenfest 11.11.") == [("2026-11-11", None)]
    assert dates("Silvester 31.12.–1.1.", printed) == [("2027-12-31", "2028-01-01")]  # a range runs over the new year
    june = plans.Years("Termine für das neue Schuljahr", date(2026, 6, 10))
    assert dates("Einschulung 5.9.", june) == [("2026-09-05", None)] and dates("Zeugnisse 1.7.", june) == [("2027-07-01", None)]


def test_a_printed_weekday_that_doesnt_match_is_flagged():
    assert plans.find_dates("Mo 14.12. Elternabend", ROLLING)[0]["flags"] == []  # 14 December 2026 is a Monday
    assert plans.find_dates("Di 14.12. Elternabend", ROLLING)[0]["flags"] == ["wrong_weekday"]
    assert plans.find_dates("Mo 14.12.–Fr 19.12.", ROLLING)[0]["flags"] == ["wrong_weekday"]  # the 19th is a Saturday


def test_every_printed_short_weekday_is_understood_including_sam_for_samstag():
    """Nothing covered the short weekday words themselves, so on 12 December 2026 a rename of the family's test names
    turned "sam" (Samstag) into a person's name inside plans.WEEKDAY_WORDS and all 1610 tests still passed."""
    for word, weekday in (("mo", 0), ("mon", 0), ("di", 1), ("tue", 1), ("mi", 2), ("do", 3), ("fr", 4),
                          ("sa", 5), ("sam", 5), ("sat", 5), ("sonnabend", 5), ("so", 6), ("son", 6)):
        assert plans.WEEKDAY_WORDS[word] == weekday, word
    # and read off a printed line, which is what the table is for: 19 December 2026 is a Saturday
    assert plans.find_dates("Sam 19.12. Basar", ROLLING)[0]["flags"] == []
    assert plans.find_dates("Sam 18.12. Basar", ROLLING)[0]["flags"] == ["wrong_weekday"]


def test_a_line_without_its_date_is_its_first_title():
    for line, title in (("Mo 14.12. Elternabend 19:30 Uhr", "Elternabend"), ("Sommerfest am 3. Juli 2027, 15–18 Uhr", "Sommerfest"),
                        ("Weihnachtsferien vom 23.12. bis 02.01.", "Weihnachtsferien"), ("14.12. | Elternabend | Aula", "Elternabend | Aula")):
        assert plans.title_of(line, plans.find_dates(line, ROLLING)[0]["span"]) == title


KITA = [["KITA Sonnenschein: Termine im Kita-Jahr 2026/27", "Mo 14.12. Elternabend 19:30 Uhr",
         "23.12.–01.01. Weihnachtsferien, KITA geschlossen", "Fr 05.02. Bitte Hausschuhe mitbringen"],
        ["Seite 2", "Anmeldung Sommerfest bis 01.03.", "Fr 02.07. Sommerfest 15–18 Uhr"]]


def pages(c, data, name="kita.pdf"):
    r = c.post("/api/imports/pages", files={"file": (name, data)})
    assert r.status_code == 200, r.text
    return r.json()


def page(c, data, n, name="kita.pdf", **form):
    r = c.post("/api/imports/page", files={"file": (name, data)}, data={"page": str(n), **form})
    assert r.status_code == 200, r.text
    return r.json()


def test_a_pdf_with_text_is_read_page_by_page_and_reviewed(client):
    c, path = client
    data = text_pdf(KITA)
    assert pages(c, data) == {"pages": 2, "text": [True, True], "photo": False}
    first, second = page(c, data, 0), page(c, data, 1)
    assert first["method"] == "ai" and [r["starts_on"] for r in first["rows"]] == ["2026-12-14", "2026-12-23", "2027-02-05"]
    assert [r["starts_on"] for r in second["rows"]] == ["2027-03-01", "2027-07-02"]  # the year from page 1's school year
    assert first["rows"][1]["ends_on"] == "2027-01-01" and second["rows"][1]["start_time"] is None  # the AI said no time
    r = c.post("/api/imports/review", json={"source": "KITA Sonnenschein", "rows": first["rows"] + second["rows"], "info": {"pages": 2}})
    assert r.status_code == 200, r.text
    rows = r.json()["rows"]
    assert all(x["status"] == "new" and x["choice"] != "skip" for x in rows)
    assert c.post("/api/imports/save", json={"source": "KITA Sonnenschein", "rows": rows}).status_code == 201
    con = db.connect(path / "household.db")
    assert con.execute("SELECT COUNT(*) FROM imported_rows").fetchone()[0] == 5
    nothing = c.post("/api/imports/review", json={"source": "KITA Sonnenschein", "rows": first["rows"] + second["rows"]}).json()
    assert {x["status"] for x in nothing["rows"]} == {"same"}  # the same PDF again adds nothing


def test_a_date_the_ai_invents_is_flagged_and_skipped(asked):
    c, reader, _ = asked
    reader.plan_answer = {"rows": [
        {"title": "Elternabend", "starts_on": "2026-12-14", "start_time": "19:30", "kind": "appointment", "line": "Mo 14.12. Elternabend 19:30 Uhr"},
        {"title": "Weihnachtsfeier", "starts_on": "2026-12-18", "kind": "event", "line": "invented"},
        {"title": "Ferien", "starts_on": "2026-12-23", "ends_on": "2027-01-09", "kind": "closed", "line": "23.12.–01.01."}]}
    rows = page(c, text_pdf(KITA), 0)["rows"]
    by_title = {r["title"]: r for r in rows}
    assert by_title["Elternabend"]["flags"] == [] and by_title["Elternabend"]["kind"] == "appointment"
    assert by_title["Weihnachtsfeier"]["flags"] == ["not_in_file"]
    # Since X-F3b code's end (01.01.) replaces the invented 09.01., and not_in_file stays, so the row is still
    # preset to Skip: mending a date must not switch the warning off.
    assert by_title["Ferien"]["flags"] == ["end_from_code", "not_in_file"]
    assert by_title["Ferien"]["ends_on"] == "2027-01-01"
    missed = [r for r in rows if "only_code" in r["flags"]]  # the AI made no row for the 5 February: code offers one
    assert [(r["starts_on"], r["title"]) for r in missed] == [("2027-02-05", "Bitte Hausschuhe mitbringen")]
    review = c.post("/api/imports/review", json={"source": "KITA", "rows": rows}).json()["rows"]
    assert {r["title"]: r["choice"] for r in review} == {"Elternabend": "event", "Weihnachtsfeier": "skip", "Ferien": "skip",
                                                         "Bitte Hausschuhe mitbringen": "skip"}


def test_a_wrong_weekday_stays_flagged_through_the_ai(asked):
    c, reader, _ = asked
    data = text_pdf([["Termine 2026", "Di 14.12. Elternabend"]])
    rows = page(c, data, 0)["rows"]
    assert rows[0]["starts_on"] == "2026-12-14" and "wrong_weekday" in rows[0]["flags"]


def test_without_the_ai_a_pdf_with_text_still_gives_a_row_per_date(asked):
    c, reader, _ = asked
    reader.ready = lambda: False
    got = page(c, text_pdf(KITA), 0)
    assert got["method"] == "code"
    assert [(r["title"], r["starts_on"], r["ends_on"], r["start_time"]) for r in got["rows"]] == [
        ("Elternabend", "2026-12-14", None, "19:30"), ("Weihnachtsferien, KITA geschlossen", "2026-12-23", "2027-01-01", None),
        ("Bitte Hausschuhe mitbringen", "2027-02-05", None, None)]
    assert [r["kind"] for r in got["rows"]] == ["event", "closed", "bring"]


def test_an_ai_that_fails_falls_back_to_code(asked):
    c, reader, _ = asked

    def broken(text):
        raise receipts.ReaderError("model_unavailable")
    reader.read_plan = broken
    assert page(c, text_pdf(KITA), 1)["method"] == "code"


def test_a_photo_or_a_scanned_page_is_read_by_the_ai_and_checked_against_its_own_line(asked):
    c, reader, _ = asked
    reader.plan_photo = {"rows": [
        {"title": "Laternenfest", "starts_on": "11.11.2026", "start_time": "17:00", "kind": "event", "line": "Mi 11.11.2026 Laternenfest 17 Uhr"},
        {"title": "Elternabend", "starts_on": "01.12.2026", "kind": "appointment", "line": "Elternabend am 2.12.2026"}]}
    data = text_pdf([["Termine 2026", "Mi 11.11. Laternenfest"], []])
    assert pages(c, data) == {"pages": 2, "text": [True, False], "photo": False}
    scanned = page(c, data, 1)
    assert scanned["method"] == "photo"
    assert [(r["title"], r["flags"]) for r in scanned["rows"]] == [("Laternenfest", ["photo"]), ("Elternabend", ["photo", "not_in_file"])]
    photo = c.post("/api/imports/page", files={"file": ("plan.jpg", ean_photo("4006381333931"))}, data={"page": "0"}).json()
    assert photo["method"] == "photo" and len(photo["rows"]) == 2
    assert pages(c, ean_photo("4006381333931"), "plan.jpg") == {"pages": 1, "text": [False], "photo": True}


def test_a_photo_without_the_ai_says_so(asked):
    c, reader, _ = asked
    reader.ready = lambda: False
    r = c.post("/api/imports/page", files={"file": ("plan.jpg", ean_photo("4006381333931"))}, data={"page": "0"})
    assert (r.status_code, r.json()["detail"]) == (503, "model_unavailable")


def test_other_files_and_pages_are_refused(client):
    c, _ = client
    assert c.post("/api/imports/pages", files={"file": ("x.doc", b"word")}).json()["detail"] == "unknown_file"
    assert c.post("/api/imports/pages", files={"file": ("x.pdf", b"%PDF-1.7 broken")}).json()["detail"] == "unreadable_file"
    assert c.post("/api/imports/page", files={"file": ("k.pdf", text_pdf(KITA))}, data={"page": "5"}).json()["detail"] == "no_such_page"
    assert c.post("/api/imports/review", json={"source": "x", "rows": [{"title": "", "starts_on": "2026-12-01"}]}).status_code == 422


def test_rows_sent_back_for_the_review_are_rebuilt(client):
    c, _ = client
    rows = c.post("/api/imports/review", json={"source": "x", "rows": [{"title": "Fest", "starts_on": "2026-12-01", "kind": "party",
                                                                         "flags": ["photo", "made_up"], "status": "same", "choice": "task"}]}).json()["rows"]
    assert [(r["kind"], r["flags"], r["status"], r["choice"]) for r in rows] == [("event", ["photo"], "new", "event")]


def test_a_range_keeps_the_end_code_read_even_when_the_ai_drops_it():
    """X-F3b: on the made-up holiday list the model read every range as its first day alone. Where code found a
    range starting on that date, code's end wins and the row carries `end_from_code`."""
    years = plans.Years("2026", TODAY)
    found = plans.found_on_page("Herbstferien 12.10. - 16.10.2026", years)
    assert [(f["start"], f["end"]) for f in found] == [("2026-10-12", "2026-10-16")]

    dropped = {"rows": [{"title": "Herbstferien", "starts_on": "12.10.2026", "kind": "closed",
                         "line": "Herbstferien 12.10. - 16.10.2026"}]}
    rows = plans.checked(dropped, found)
    assert [(r["starts_on"], r["ends_on"], r["flags"]) for r in rows] == \
        [("2026-10-12", "2026-10-16", ["end_from_code"])]

    kept = {"rows": [dropped["rows"][0] | {"ends_on": "16.10.2026"}]}
    assert [(r["ends_on"], r["flags"]) for r in plans.checked(kept, found)] == [("2026-10-16", [])]

    wrong = {"rows": [dropped["rows"][0] | {"ends_on": "20.10.2026"}]}
    assert [(r["ends_on"], r["flags"]) for r in plans.checked(wrong, found)] == \
        [("2026-10-16", ["end_from_code", "not_in_file"])]  # mended, and still flagged: the model made 20.10. up


def test_a_single_date_is_left_alone_when_code_found_no_range():
    years = plans.Years("2026", TODAY)
    found = plans.found_on_page("Elternabend am 3.11.2026", years)
    answer = {"rows": [{"title": "Elternabend", "starts_on": "3.11.2026", "kind": "appointment",
                        "line": "Elternabend am 3.11.2026"}]}
    assert [(r["ends_on"], r["flags"]) for r in plans.checked(answer, found)] == [(None, [])]
