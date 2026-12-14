# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""AI3: any model, from a catalogue that is only a hint, tested on made-up receipts on this computer."""
import time

from shared import *  # noqa: F403

from household import receipts, selftest, synth


class Knows:
    """Reads the made-up receipts as a model would: `right` of each receipt's lines, taking `seconds`."""

    def __init__(self, right=1.0, seconds=1.0, fails=False):
        self.right, self.seconds, self.fails = right, seconds, fails

    def read(self, data, filename):
        if self.fails:
            raise receipts.ReaderError("model_unavailable")
        seed = int(filename.rsplit("-", 1)[1].split(".")[0])
        answer = synth.receipt(seed)[1]
        goods = selftest.products(answer)
        lines = [{"name": x["name"], "price_cents": round(x["price"] * 100)} for x in goods[:round(len(goods) * self.right)]]
        selftest_clock[0] += self.seconds
        return {"lines": lines, "total_cents": round(answer["total"] * 100)}


selftest_clock = [0.0]


def wait(c):
    for _ in range(200):
        state = c.get("/api/models/test").json()
        if state.get("done"):
            return state
        time.sleep(0.02)
    raise AssertionError("the test never finished")


def test_the_catalogue_is_a_data_file_and_only_a_hint():
    assert models.CATALOG_FILE.name == "catalog.json" and models.entry("qwen3.5:4b")["recommended"]
    assert models.SPEEDS[("shared", "qwen3.5:4b")]["seconds"] == 29 and models.PICK_ORDER[0] == "qwen3.5:4b"


def test_lines_are_scored_by_price_and_a_nearly_same_name():
    answer = {"items": [{"name": "BIO VOLLM. 1,5%", "price": 1.29}, {"name": "BROT", "price": 2.49}, {"name": "BROT", "price": 2.49}]}
    draft = {"lines": [{"name": "BIO VOLLM 1,5%", "price_cents": 129}, {"name": "BROT", "price_cents": 249}, {"name": "KAESE", "price_cents": 249}]}
    assert selftest.right_lines(draft, answer) == 2  # each line counted once, a wrong name doesn't count
    shared = {"items": [{"name": "BROT", "price": 2.49}, {"name": "COUPON", "price": -0.5, "coupon": True}]}
    assert selftest.right_lines({"lines": [{"name": "BROT", "price_cents": 199, "discount_cents": 50}]}, shared) == 1


def test_a_model_outside_the_catalogue_is_installed_tested_and_kept(client, ollama, monkeypatch):
    c, _ = client
    monkeypatch.setattr(selftest.time, "monotonic", lambda: selftest_clock[0])
    monkeypatch.setattr(selftest, "reader_like", lambda base, model, where: {"qwen3.5:4b": Knows(0.8, 30), "llava:13b": Knows(1.0, 10)}[model])
    assert c.post("/api/models/test", json={"id": "llava:13b"}).json()["detail"] == "not_installed"
    ollama.tags.append("llava:13b")
    c.post("/api/models/use", json={"id": "qwen3.5:4b"})
    c.post("/api/models/test", json={"id": "llava:13b"})
    tested = wait(c)["result"]
    assert tested["ok"] and tested["lines_right"] == tested["lines"] and tested["seconds"] == 10
    view = c.get("/api/models").json()
    row = next(m for m in view["models"] if m["id"] == "llava:13b")
    assert row["custom"] and row["installed"] and row["tested"]["lines_right"] == tested["lines"]
    assert view["suggest"] is None  # the model in use isn't tested yet: nothing to compare
    c.post("/api/models/test", json={"id": "qwen3.5:4b"})
    wait(c)
    suggest = c.get("/api/models").json()["suggest"]
    assert suggest["model"] == "llava:13b" and suggest["more_right"] > 0 and suggest["faster_s"] == 20


def test_a_failed_or_text_only_model_is_refused_and_never_suggested(client, ollama, monkeypatch):
    c, _ = client
    monkeypatch.setattr(selftest, "reader_like", lambda base, model, where: {"qwen3.5:4b": Knows(0.8), "gemma4:e2b": Knows(fails=True)}[model])
    c.post("/api/models/use", json={"id": "qwen3.5:4b"})
    c.post("/api/models/test", json={"id": "qwen3.5:4b"})
    wait(c)
    c.post("/api/models/test", json={"id": "gemma4:e2b"})
    failed = wait(c)["result"]
    assert not failed["ok"] and failed["error"] == "model_unavailable"
    assert c.get("/api/models").json()["suggest"] is None
    ollama.vision = False
    assert c.post("/api/models/test", json={"id": "gemma4:e2b"}).json()["detail"] == "no_vision"


def test_suggested_only_when_it_beats_the_model_in_use():
    def r(right, seconds, ok=True):
        return {"lines_right": right, "seconds": seconds, "ok": ok}
    assert selftest.suggestion({"a": r(50, 30), "b": r(53, 10)}, "a") == {"model": "b", "more_right": 3, "faster_s": 20}
    assert selftest.suggestion({"a": r(50, 30), "b": r(50, 29)}, "a") is None  # as good and hardly faster
    assert selftest.suggestion({"a": r(50, 30), "b": r(50, 20)}, "a")["faster_s"] == 10
    assert selftest.suggestion({"a": r(50, 30), "b": r(52, 90)}, "a") is None  # a little better but three times slower
    assert selftest.suggestion({"a": r(50, 30), "b": r(49, 5)}, "a") is None  # faster but fewer right
    assert selftest.suggestion({"a": r(50, 30), "b": r(60, 10, ok=False)}, "a") is None
    assert selftest.suggestion({"b": r(53, 10)}, "a") is None


def test_every_result_is_kept_per_computer_and_test_version(tmp_path):
    TestClient(create_app(tmp_path, FakeReader()))
    con = db.connect(tmp_path / "household.db")
    selftest.save(con, "m", "here", {"ok": True, "error": None, "receipts": 5, "lines": 40, "lines_right": 30, "totals_right": 4, "seconds": 20})
    selftest.save(con, "m", "here", {"ok": True, "error": None, "receipts": 5, "lines": 40, "lines_right": 35, "totals_right": 5, "seconds": 18})
    selftest.save(con, "m", "192.168.1.20", {"ok": True, "error": None, "receipts": 5, "lines": 40, "lines_right": 20, "totals_right": 1, "seconds": 9})
    assert selftest.latest(con, "here")["m"]["lines_right"] == 35 and selftest.latest(con, "192.168.1.20")["m"]["seconds"] == 9
    assert con.execute("SELECT COUNT(*) FROM model_tests").fetchone()[0] == 3
    con.close()


def test_the_self_test_reads_with_the_apps_own_steps_on_made_up_receipts_only():
    seen = []

    class Watch(Knows):
        def read(self, data, filename):
            seen.append(filename)
            return super().read(data, filename)
    result = selftest.run(Watch(0.5))
    assert seen == [f"made-up-{s}.jpg" for s in selftest.SEEDS] and result["receipts"] == len(selftest.SEEDS)
    assert result["ok"] == (result["lines_right"] >= selftest.PASS * result["lines"])
    assert not selftest.run(Knows(0.2))["ok"]
