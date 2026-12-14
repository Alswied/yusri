# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Q3: the AI reads one thing at a time, so a second job is told it waits. Receipts, booklets, bin calendars and plans
stand in one line."""
import threading
import time

from shared import *  # noqa: F403


class SlowReader(FakeReader):
    """Holds each receipt until the test lets it go, like a slow computer reading."""

    def __init__(self):
        super().__init__()
        self.go = threading.Event()

    def read(self, data, filename="", country=None):
        assert self.go.wait(10)
        return super().read(data, filename, country)

    def read_booklet(self, data, filename="", country=None):
        assert self.go.wait(10)
        return super().read_booklet(data, filename, country=country)


def until(check, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if (found := check()):
            return found
        time.sleep(0.02)
    raise AssertionError("never happened")


def test_a_second_job_sees_it_is_waiting(tmp_path):
    reader = SlowReader()
    c = TestClient(create_app(tmp_path, reader))
    assert c.get("/api/scan/status").json() | {"reading": None} == {"busy": False, "waiting": 0, "ahead": None, "reading": None}
    answers = {}

    def send(name, url, ticket):
        answers[name] = c.post(url, files={"file": ("p.jpg", ean_photo("4006381333931"))}, headers={"x-yusri-job": ticket}).status_code
    first = threading.Thread(target=send, args=("receipt", "/api/scan", "phone-one"))
    first.start()
    until(lambda: c.get("/api/scan/status").json()["busy"])
    second = threading.Thread(target=send, args=("booklet", "/api/kids/read", "phone-two"))
    second.start()
    status = until(lambda: (s := c.get("/api/scan/status?job=phone-two").json())["waiting"] == 1 and s)
    assert status["busy"] and status["ahead"] == 1 and status["reading"]["where"] == "here"
    assert c.get("/api/scan/status?job=phone-one").json()["ahead"] == 0
    reader.go.set()
    first.join(10)
    second.join(10)
    assert answers == {"receipt": 200, "booklet": 200}
    assert c.get("/api/scan/status?job=phone-two").json() | {"reading": None} == {"busy": False, "waiting": 0, "ahead": None, "reading": None}


def test_a_failed_job_leaves_the_line(tmp_path):
    reader = FakeReader()

    def broken(data, filename="", country=None):
        raise receipts.ReaderError("model_unavailable")
    reader.read = broken
    c = TestClient(create_app(tmp_path, reader))
    assert c.post("/api/scan", files={"file": ("p.jpg", ean_photo("4006381333931"))}, headers={"x-yusri-job": "phone-one"}).status_code >= 400
    assert c.get("/api/scan/status").json()["busy"] is False


def test_every_reading_page_sends_its_ticket():
    for page in ("scan.js", "kids.js", "waste.js", "imports.js"):
        assert "headers: job.headers" in (WEB / "pages" / page).read_text(), page


def test_a_page_that_missed_the_answer_gets_the_draft_by_its_ticket(tmp_path):
    """A phone's screen goes off during a long reading: Yusri reads on, and the page asks for the draft when it wakes."""
    reader = SlowReader()
    c = TestClient(create_app(tmp_path, reader))
    assert c.get("/api/scan/result?job=never-sent").json() == {"state": "gone"}
    answers = {}
    first = threading.Thread(target=lambda: answers.update(r=c.post("/api/scan", files={"file": ("p.jpg", ean_photo("4006381333931"))},
                                                                     headers={"x-yusri-job": "phone-asleep"}).json()))
    first.start()
    assert until(lambda: c.get("/api/scan/result?job=phone-asleep").json()["state"] == "reading")
    reader.go.set()
    first.join(10)
    done = c.get("/api/scan/result?job=phone-asleep").json()
    assert done["state"] == "done" and done["draft"]["id"] == answers["r"]["id"] and done["draft"]["lines"]


def test_a_failed_reading_says_why_to_the_page_that_asks(tmp_path):
    reader = FakeReader()

    def broken(data, filename="", country=None):
        raise receipts.ReaderError("not_enough_memory")
    reader.read = broken
    c = TestClient(create_app(tmp_path, reader))
    c.post("/api/scan", files={"file": ("p.jpg", ean_photo("4006381333931"))}, headers={"x-yusri-job": "phone-asleep"})
    assert c.get("/api/scan/result?job=phone-asleep").json() == {"state": "failed", "code": "not_enough_memory"}


def test_the_scan_page_waits_for_the_result_instead_of_sending_the_photo_again():
    page = (WEB / "pages" / "scan.js").read_text()
    assert 'e.message === "network") return scanWait(' in page and "/api/scan/result?job=" in page
    assert "pendingScan()" in (WEB / "pages" / "home.js").read_text()


def test_photo_preparation_is_folded_away_and_explained_without_developer_words():
    page = (WEB / "pages" / "models.js").read_text()
    assert 'infoTip(t("prep_title")' in page and 'infoTip(t("learn_title")' in page
    for lang in ("en", "de"):
        text = (WEB / "i18n" / f"{lang}.js").read_text()
        for key in ("ai_advanced", "ai_advanced_hint", "ai_advanced_on", "ai_advanced_off", "about_advanced", "prep_why_what", "prep_why_cost", "prep_why_decide", "prep_why_reread", "prep_why_bigger", "prep_why_admin"):
            assert f"{key}:" in text, (lang, key)
        assert "proof page" not in text and "benchmark" not in text.lower(), lang


def test_advanced_settings_have_their_own_page_and_say_when_one_is_on(tmp_path):
    c = TestClient(create_app(tmp_path, FakeReader()))
    assert c.get("/api/ai-place").json()["advanced_on"] is False
    admin = c.post("/api/people", json={"name": "Admin"}).json()["id"]
    c.put("/api/reading", json={"by": admin, "steps": ["deskew"], "reread": False})
    assert c.get("/api/ai-place").json()["advanced_on"] is True
    assert "function viewAdvanced()" in (WEB / "pages" / "models.js").read_text()
    assert "onclick: viewAdvanced" in (WEB / "pages" / "purchases.js").read_text()


def test_a_booklet_reading_goes_on_when_the_phone_switches_app(tmp_path):
    """The family opens another app while an Impfpass page is read: the request drops, Yusri reads on, and the child's
    page gets the read page once by its ticket. A page that got its answer leaves nothing behind."""
    import asyncio

    import httpx
    reader = SlowReader()
    app = create_app(tmp_path, reader)
    photo = {"file": ("p.jpg", b"secret-photo-bytes", "image/jpeg")}

    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost",
                                     headers={"origin": "http://localhost"}) as c:
            assert (await c.get("/api/kids/read/result?job=never-sent")).json() == {"state": "gone"}
            sent = asyncio.ensure_future(c.post("/api/kids/read", files=photo, headers={"x-yusri-job": "other-app"}))
            for _ in range(250):
                if (await c.get("/api/kids/read/result?job=other-app")).json()["state"] == "reading":
                    break
                await asyncio.sleep(0.02)
            else:
                raise AssertionError("never reading")
            sent.cancel()  # the phone went to another app
            reader.go.set()
            for _ in range(250):
                r = (await c.get("/api/kids/read/result?job=other-app")).json()
                if r["state"] != "reading":
                    break
                await asyncio.sleep(0.02)
            assert r["state"] == "done" and r["page"]["child"] == "Nora"
            assert (await c.get("/api/kids/read/result?job=other-app")).json() == {"state": "gone"}  # handed out once
            page = (await c.post("/api/kids/read", files=photo, headers={"x-yusri-job": "stayed"})).json()
            assert page["child"] == "Nora"
            assert (await c.get("/api/kids/read/result?job=stayed")).json() == {"state": "gone"}  # nothing kept
    asyncio.run(run())


def test_a_failed_booklet_reading_says_why(tmp_path):
    reader = FakeReader()

    def broken(data, filename="", country=None):
        raise receipts.ReaderError("not_enough_memory")
    reader.read_booklet = broken
    c = TestClient(create_app(tmp_path, reader))
    c.post("/api/kids/read", files={"file": ("p.jpg", b"x", "image/jpeg")}, headers={"x-yusri-job": "away-now"})
    assert c.get("/api/kids/read/result?job=away-now").json() == {"state": "failed", "code": "not_enough_memory"}


def test_the_child_page_picks_up_a_booklet_reading_and_names_what_it_reads():
    kids_page = (WEB / "pages" / "kids.js").read_text()
    assert 'e.message === "network") { if (busy.isConnected) bookletWait(' in kids_page and "/api/kids/read/result?job=" in kids_page
    assert "pendingBooklet(id)" in kids_page and 'aiJob({ text: t("reading_booklet") })' in kids_page
    assert 'aiJob({ text: t("reading_calendar") })' in (WEB / "pages" / "waste.js").read_text()
