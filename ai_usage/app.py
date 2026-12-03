"""Show session and weekly quotas for the Claude Code, Codex and Antigravity (agy) CLIs.

Checks each agent and reads quotas only from those that are installed and logged in.
Absent agents are hidden unless --all is given.
An agent that fails shows as `error`, and the reason goes to stderr.

Usage:
    ai-usage           # render results as a table
    ai-usage --json    # render results as JSON
    ai-usage --all     # include absent agents
"""

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

from rich.console import Console

from . import __version__
from .collectors import COLLECTORS
from .model import Failure, Status
from .reporters import JsonReporter, TableReporter


def collect():
    """Collect usages in parallel, in COLLECTORS order; in a terminal, a spinner on stderr names the agents still pending."""
    pending = [c.NAME for c in COLLECTORS]
    # Ask stderr itself: rich takes FORCE_COLOR to mean a terminal even when redirected, and would write spinner frames there.
    console = Console(stderr=True, force_terminal=None if sys.stderr.isatty() else False)
    with console.status(f"Checking {', '.join(pending)}") as status, ThreadPoolExecutor(len(COLLECTORS)) as pool:
        futures = {pool.submit(c.collect): c.NAME for c in COLLECTORS}
        for done in as_completed(futures):
            pending.remove(futures[done])
            if pending:
                status.update(f"Checking {', '.join(pending)}")
    return [f.result() for f in futures]


def main():
    parser = argparse.ArgumentParser(prog="ai-usage", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--json", action="store_true", help="render results as JSON")
    parser.add_argument("--all", action="store_true", help="include absent agents")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args()

    # Handle redirected stdout on Windows that uses legacy codepage.
    sys.stdout.reconfigure(encoding="utf-8")

    usages = collect()
    if not args.all:
        usages = [u for u in usages if isinstance(u, Failure) or u.agent.status != Status.ABSENT]

    reporter = JsonReporter() if args.json else TableReporter.for_stdout()
    reporter.report(usages)
    if not usages:
        print(f"{parser.prog}: no agents installed", file=sys.stderr)

    failures = [u for u in usages if isinstance(u, Failure)]
    for f in failures:
        print(f"{parser.prog}: {f.name}: {f.reason}", file=sys.stderr)
    sys.exit(1 if failures else 0)
