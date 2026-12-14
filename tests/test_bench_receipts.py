# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The receipt benchmark's configs must really reach the reader (a check that switched itself off).

`proof/bench_receipts.py` builds the app with `create_app`, and `create_app` sets `prep_steps`, `reread` and `bigger`
on the reader from its own `reading` setting. On an empty database that is all off, so from the day the ML5 steps were
added until 11 December 2026 every `prep_*`, `reread` and `cascade` run measured the shipped path and reported the
shipped score. This test reads one made-up receipt with a fake model through the benchmark itself and fails if the
config did not arrive.
"""
import pathlib
import sys

from shared import *  # noqa: F403

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "proof"))
import bench_receipts  # noqa: E402
import synth_receipts  # noqa: E402


def test_a_prep_config_reaches_the_reader(tmp_path, monkeypatch):
    seen = {}
    data, truth = synth_receipts.receipt(11)
    photo = tmp_path / "made-up.jpg"
    photo.write_bytes(data)

    def fake_read(self, body: bytes, filename: str = "", country=None):
        seen["steps"], seen["reread"], seen["bigger"] = list(self.prep_steps), self.reread, self.bigger
        return {"lines": [], "total_cents": None, "date": None, "store": None, "branch": None, "raw": {"items": []}}

    monkeypatch.setattr(bench_receipts.receipts.Reader, "read", fake_read)
    for config, steps, reread in (({"prep": ["crop", "strips"]}, ["crop", "strips"], False), ({"reread": True}, [], True)):
        seen.clear()
        bench_receipts.scan(config, photo, truth, "de")
        assert seen["steps"] == steps, f"{config} reached the reader as {seen['steps']}"
        assert seen["reread"] is reread
        assert seen["bigger"] is None
