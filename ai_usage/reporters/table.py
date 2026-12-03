"""Table reporter."""

from datetime import datetime
from typing import ClassVar

from rich.console import Console
from rich.table import Column, Table
from rich.text import Text

from ..model import Failure, Status


class TableReporter:
    """Reports usages as a table."""

    class Levels:
        """Grades quotas by percent left: low below `low`, medium below `medium`."""

        EXHAUSTED, LOW, MEDIUM, HIGH = "exhausted", "low", "medium", "high"

        def __init__(self, low=15, medium=40):
            self.low = low
            self.medium = medium

        def of(self, quota):
            """Return the level of a quota."""
            if quota.left <= 0:
                return self.EXHAUSTED
            if quota.left < self.low:
                return self.LOW
            if quota.left < self.medium:
                return self.MEDIUM
            return self.HIGH

    class Resets:
        """Formats reset times in local time and relative to now; tz=None means the system time zone."""

        def __init__(self, now, tz=None):
            self.now = now
            self.tz = tz

        @classmethod
        def for_system(cls):
            """Create resets relative to now, in the system time zone."""
            return cls(datetime.now().astimezone())

        def format(self, dt):
            """Format a reset time, e.g. `Tue Oct 06 19:50 (in 2h 59m)`."""
            if dt is None:
                return "-"
            dt = dt.astimezone(self.tz)
            mins = max(0, int((dt - self.now).total_seconds() // 60))
            days, rem = divmod(mins, 24 * 60)
            hours, mins = divmod(rem, 60)
            relative = f"{days}d {hours}h" if days else f"{hours}h {mins:02d}m"
            return f"{dt:%a %b %d %H:%M} (in {relative})"

    WINDOWS = ("session", "week")  # usage attributes, in display order
    BAR_WIDTH = 20
    FAILED_STATUS = "error"  # the status shown for a Failure
    WIDTH = 1000  # wide enough for any row, so rich never wraps one; a narrower terminal wraps the lines itself

    STATUS_COLORS: ClassVar = {Status.ABSENT: "bright_black", Status.LOGGED_OUT: "yellow"}
    LEVEL_COLORS: ClassVar = {Levels.HIGH: "green", Levels.MEDIUM: "yellow", Levels.LOW: "red", Levels.EXHAUSTED: "red"}

    def __init__(self, console, resets, levels=None):
        self.console = console
        self.resets = resets
        self.levels = levels or self.Levels()

    @classmethod
    def for_stdout(cls):
        """Create a reporter for stdout, with reset times in the system time zone."""
        return cls(Console(width=cls.WIDTH), cls.Resets.for_system())

    def report(self, usages):
        """Report usages as a table."""
        table = Table("AGENT", "STATUS", "WINDOW", "QUOTA", Column("LEFT", justify="right"), "LEVEL", "RESET",
                      box=None, pad_edge=False)
        for u in usages:
            if isinstance(u, Failure):
                table.add_row(u.name, Text(self.FAILED_STATUS, "red"))
                continue
            agent = u.agent
            status = Text(agent.status, self.STATUS_COLORS.get(agent.status, ""))
            if not agent.usable:
                table.add_row(agent.name, status)
                continue
            for i, window in enumerate(self.WINDOWS):
                quota = getattr(u, window)
                lead = (agent.name, status) if i == 0 else ("", "")
                if quota is None:
                    table.add_row(*lead, window, "", "-", "n/a", "-")
                    continue
                level = self.levels.of(quota)
                color = self.LEVEL_COLORS[level]
                table.add_row(*lead, window, Text(self._bar(quota), color), Text(f"{quota.left}%", color),
                              Text(level, color), self.resets.format(quota.reset))
        self.console.print(table, markup=False, highlight=False)

    def _bar(self, quota):
        left = round(quota.left / 100 * self.BAR_WIDTH)
        return "█" * left + "░" * (self.BAR_WIDTH - left)
