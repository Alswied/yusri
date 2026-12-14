# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""GitHub Actions: tests on every pull request to main, the contributor agreement on pull requests and
comments, and nothing else automatic. Actions minutes are limited, so a push trigger must not creep in."""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
FLOWS = ROOT / ".github" / "workflows"


def triggers(name):
    text = (FLOWS / name).read_text()
    block = re.search(r"^on:\n((?:[ #].*\n|\n)*?)(?=^\S)", text, re.M)[1]
    return {m for m in re.findall(r"^  (\w+):", block, re.M)}


def test_tests_run_on_pull_requests_to_main_and_by_hand_only():
    assert triggers("tests.yml") == {"pull_request", "workflow_dispatch"}
    text = (FLOWS / "tests.yml").read_text()
    assert "branches: [main]" in text
    assert "pull_request_target" not in text  # that one would hand fork pull requests a write token and secrets


def test_tests_need_no_secrets_and_only_read():
    text = (FLOWS / "tests.yml").read_text()
    assert "secrets." not in text
    assert re.search(r"^permissions:\n  contents: read\n", text, re.M)


def test_the_agreement_check_runs_on_pull_requests_and_comments_only():
    # It needs a write token to record a signature, so pull_request_target is deliberate; it must never
    # run on a push, and it must never check out or run the pull request's own code.
    assert triggers("cla.yml") == {"pull_request_target", "issue_comment"}
    text = (FLOWS / "cla.yml").read_text()
    assert "\n  push:" not in text
    assert "actions/checkout" not in text


def test_the_other_workflows_run_only_by_hand():
    for name in ("docker.yml", "platforms.yml"):
        assert triggers(name) == {"workflow_dispatch"}, name
