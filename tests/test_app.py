"""The agents shown by the app and its notes on stderr."""

import contextlib
import io
import json
import sys
import unittest
from unittest import mock

from ai_usage import app
from ai_usage.model import Agent, Failure, Status, Usage

ABSENT = Usage(Agent("Codex", Status.ABSENT, usable=False))
INSTALLED = Usage(Agent("Antigravity", Status.INSTALLED, usable=True))
FAILED = Failure("Claude Code", "timed out")


class Collector:
    """A collector fixture."""

    def __init__(self, usage):
        self.NAME = usage.name if isinstance(usage, Failure) else usage.agent.name
        self.usage = usage

    def collect(self):
        return self.usage


def run(usages, *args):
    """Run the app with args and collectors returning usages; return its exit code, the JSON agents and stderr."""
    # The app reconfigures stdout, which StringIO can't do.
    stdout, stderr = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", newline=""), io.StringIO()
    with (
        mock.patch.object(sys, "argv", ["ai-usage", "--json", *args]),
        mock.patch("ai_usage.app.COLLECTORS", [Collector(u) for u in usages]),
        contextlib.redirect_stdout(stdout),
        contextlib.redirect_stderr(stderr),
    ):
        try:
            app.main()
        except SystemExit as e:
            code = e.code
    stdout.flush()
    return code, list(json.loads(stdout.buffer.getvalue())), stderr.getvalue()


class AppTest(unittest.TestCase):
    def test_absent_hidden_by_default(self):
        self.assertEqual(run([ABSENT, INSTALLED]), (0, ["Antigravity"], ""))

    def test_absent_shown_with_all(self):
        self.assertEqual(run([ABSENT, INSTALLED], "--all"), (0, ["Codex", "Antigravity"], ""))

    def test_failure_reason(self):
        self.assertEqual(run([FAILED, INSTALLED]), (1, ["Claude Code", "Antigravity"], "ai-usage: Claude Code: timed out\n"))

    def test_none_installed(self):
        self.assertEqual(run([ABSENT]), (0, [], "ai-usage: no agents installed\n"))


if __name__ == "__main__":
    unittest.main()
