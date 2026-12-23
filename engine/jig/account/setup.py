"""The setup code: ten letters and digits the engine writes to its log at each start with no
account, which setup asks for first, so only someone who can read the machine's log can make the
account (docs/architecture/sign-in/account.md#setup). Wrong codes are slowed as sign-in's are
(`throttle.py`), and counted by address: only one address's many wrong codes replace it, so
outsiders' can't make the code the owner read stale, and the code before stays right for a while."""

from __future__ import annotations

import hmac
import time
from collections.abc import Callable

from . import keys

# Crockford's base32, as the recovery codes: 50 bits, logged in two groups of five.
LENGTH = 10
# After this many wrong codes from one address, the code is replaced and the new one logged.
RENEW_AFTER = 20
# How long the code before a replacement stays right, for an owner who read it just before.
STILL_RIGHT = 10 * 60.0


class SetupCode:
    """The code, and the wrong tries since it was made. `announce` writes a new one to the log."""

    def __init__(
        self, announce: Callable[[str], None], clock: Callable[[], float] = time.monotonic
    ):
        self.announce = announce
        self.clock = clock
        self.code = ""
        # Wrong codes by address (`visitors.visitor`).
        self.failures: dict[str, int] = {}
        self.before = ""
        self.renewed = 0.0

    def renew(self, keep: bool = False) -> None:
        """A new code, logged; with `keep`, the one it replaces stays right for `STILL_RIGHT`."""
        self.before, self.renewed = (self.code, self.clock()) if keep else ("", 0.0)
        self.code = keys.random_code(LENGTH)
        self.failures = {}
        self.announce(self.shown)

    def used(self) -> None:
        """Setup is done: no code is right until the next one."""
        self.code = self.before = ""

    @property
    def shown(self) -> str:
        return f"{self.code[:5]}-{self.code[5:]}"

    def check(self, code: str, where: str = "") -> bool:
        """Whether `code` is right, from `where` (an address as a limit counts it)."""
        if not self.code:
            self.renew()
        # Any case, with or without the dash, as a recovery code is typed.
        typed = keys.plain(code).encode()
        if hmac.compare_digest(typed, self.code.encode()):
            return True
        recent = self.before and self.clock() - self.renewed < STILL_RIGHT
        if recent and hmac.compare_digest(typed, self.before.encode()):
            return True
        self.failures[where] = self.failures.get(where, 0) + 1
        if self.failures[where] >= RENEW_AFTER:
            self.renew(keep=True)
        return False
