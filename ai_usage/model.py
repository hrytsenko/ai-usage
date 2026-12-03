"""The model shared by the collectors and reporters: agents and their usage."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import ClassVar


class Status(StrEnum):
    """What detection found about an agent."""

    ABSENT = "absent"  # agent not found
    INSTALLED = "installed"  # agent found but can't report its login
    LOGGED_IN = "logged in"
    LOGGED_OUT = "logged out"


@dataclass
class Agent:
    """An agent and what detection found about it."""

    name: str
    status: Status
    usable: bool  # whether quotas can be read


@dataclass
class Quota:
    """One rate-limit window."""

    left: int  # percent of the limit left
    reset: datetime | None  # when the window resets, in UTC

    @classmethod
    def of(cls, left, reset):
        """Make a Quota from a raw percent left."""
        return cls(max(0, min(100, round(left))), reset)


@dataclass
class Usage:
    """An agent and its session (5-hour) and weekly quotas."""

    agent: Agent
    session: Quota | None = None
    week: Quota | None = None


@dataclass
class Failure:
    """Replaces an agent's Usage when collecting it raised."""

    STATUS: ClassVar = "error"  # reported in place of the agent's status

    name: str
    reason: str

    @classmethod
    def of(cls, name, error):
        """Make a Failure for an error."""
        text = str(error).strip()
        return cls(name, text.splitlines()[0] if text else type(error).__name__)
