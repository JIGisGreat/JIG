"""The limits on what goes out (docs/architecture/safeguards/what-goes-out.md#the-limits): how fast
JIG's web requests reach one site, when a run is paused to ask, how much mail an account sends
an hour, and how much a paid service is used a day.

They're kept in the config folder's `limits.json`, which runs and agents can't reach
(`operations/own_files.py`), and changed only from Preferences, by the user (`api/limits.py`):
never by a node, an operation, an agent or an automation. A value past its ceiling here is
refused, whatever asks; one under its floor too."""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path
from typing import Any

from .messages import Said
from .storage import read_json, write_json


class LimitError(Said, ValueError):
    pass


@dataclass(frozen=True)
class Limits:
    # Requests a second to one site, steadily: a burst of `pacing.BURST` goes at once first.
    rate: float = 2.0
    # Requests open at once to one site.
    connections: int = 4
    # Refusals (401, 403, 429) from one site in a run before it's paused to ask.
    refusals: int = 10
    # Sites one run reaches before it's paused to ask.
    hosts: int = 50
    # Connections that fail within a minute in a run before it's paused to ask.
    failures: int = 10
    # Recipients an account's mail reaches in an hour, from runs.
    mail: int = 50
    # Recipients of one of an agent's messages above which it's asked about.
    recipients: int = 10
    # Tokens a paid model service is sent and gives in a day, per connection.
    tokens: int = 2_000_000
    # Searches through a paid search service in a day.
    searches: int = 200
    # Whether robots.txt is followed by Read Page, Download File and an agent's reads.
    robots: bool = True


DEFAULTS = Limits()

# The most each can be raised to, whoever asks: an attack tool past these is a program of the
# user's own, not JIG.
CEILINGS: dict[str, float] = {
    "rate": 20.0,
    "connections": 16,
    "refusals": 200,
    "hosts": 1000,
    "failures": 200,
    "mail": 1000,
    "recipients": 100,
    "tokens": 100_000_000,
    "searches": 10_000,
}

# The least each can be lowered to.
FLOORS: dict[str, float] = {
    "rate": 0.1,
    "connections": 1,
    "refusals": 1,
    "hosts": 1,
    "failures": 1,
    "mail": 1,
    "recipients": 1,
    "tokens": 1000,
    "searches": 1,
}

NAMES = tuple(f.name for f in fields(Limits))


def checked(given: dict[str, Any], base: Limits = DEFAULTS) -> Limits:
    """`base` with `given` over it, each value checked: a number between its floor and its
    ceiling, robots a yes or no. Anything else is refused, naming it."""
    changes: dict[str, Any] = {}
    for name, value in given.items():
        if name not in NAMES:
            raise LimitError("There's no limit named {name}", name=name)
        if name == "robots":
            if not isinstance(value, bool):
                raise LimitError("Follow robots.txt is on or off")
            changes[name] = value
            continue
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise LimitError("{name} is a number", name=name)
        if not FLOORS[name] <= value <= CEILINGS[name]:
            raise LimitError(
                "{name} is from {least} to {most}",
                name=name,
                least=f"{FLOORS[name]:g}",
                most=f"{CEILINGS[name]:g}",
            )
        changes[name] = float(value) if name == "rate" else int(value)
    return replace(base, **changes)


def raised(old: Limits, new: Limits) -> list[str]:
    """The limits `new` loosens: a number made higher, or robots.txt no longer followed."""
    out = []
    for name in NAMES:
        a, b = getattr(old, name), getattr(new, name)
        if (name == "robots" and a and not b) or (name != "robots" and b > a):
            out.append(name)
    return out


def changed(old: Limits, new: Limits) -> dict[str, tuple[Any, Any]]:
    return {
        n: (getattr(old, n), getattr(new, n)) for n in NAMES if getattr(old, n) != getattr(new, n)
    }


class LimitStore:
    """`limits.json`, read when it changes on disk: what's saved over the defaults. A value it
    holds past its ceiling (written by hand) is read as the ceiling."""

    def __init__(self, path: Path):
        self.path = path
        self._read: tuple[float, Limits] | None = None

    def get(self) -> Limits:
        try:
            stamp = self.path.stat().st_mtime
        except OSError:
            return DEFAULTS
        if self._read is None or self._read[0] != stamp:
            self._read = (stamp, _clamped(read_json(self.path)))
        return self._read[1]

    def set(self, limits: Limits) -> None:
        saved = {k: v for k, v in asdict(limits).items() if getattr(DEFAULTS, k) != v}
        write_json(self.path, saved, 0o600)
        self._read = None

    def reset(self) -> None:
        self.path.unlink(missing_ok=True)
        self._read = None


def _clamped(saved: dict[str, Any]) -> Limits:
    out = DEFAULTS
    for name, value in saved.items():
        if name not in NAMES:
            continue
        if name != "robots" and isinstance(value, int | float) and not isinstance(value, bool):
            value = min(max(value, FLOORS[name]), CEILINGS[name])
        try:
            out = checked({name: value}, out)
        except LimitError:
            continue
    return out


def described(limits: Limits) -> dict[str, Any]:
    """As Preferences shows them: the values, the defaults, the floors and the ceilings."""
    return {
        "limits": asdict(limits),
        "defaults": asdict(DEFAULTS),
        "floors": FLOORS,
        "ceilings": CEILINGS,
    }
