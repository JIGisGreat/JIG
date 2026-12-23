"""Wait For: a value passed through once other steps are done, for putting steps in order where
no value connects them (docs/graph/execution/running.md#group-output-semantics), or after a while,
for polling loops and spacing steps out (docs/nodes/dates.md#waiting-a-while)."""

import asyncio
import time
from datetime import datetime
from typing import Any

from ...messages import Dated, Message
from ...node import Input, Node, Output, Property, TypeFrom, node
from ...operations.errors import Invalid
from ..common import instant, read_date
from .switch import SWITCHABLE

WAITS = [("done", "Until Done"), ("duration", "For a Duration"), ("time", "Until a Time")]


def until_text(until: float) -> Message:
    """When a wait ends, as the node's progress shows it: the time, and the day if not today."""
    when = datetime.fromtimestamp(until)
    if when.date() == datetime.now().date():
        return Message("Until {time}", time=f"{when:%H:%M:%S}")
    return Message("Until {date}", date=Dated(when))


@node(
    "logic.wait_for",
    label="Wait For",
    category="Logic",
    search=("after", "order", "sequence", "then", "delay", "sleep", "pause", "until"),
    cache=False,
)
class WaitFor(Node):
    """Pass Value through once every step linked into After has run, to put steps in order
    that no value connects: links are the only order. After's values are ignored, but if one
    of its steps fails, so does this. Wait chooses whether it then waits a while too: For a
    Duration, Duration seconds; Until a Time, until Time. A timed wait gives other runs its
    turn meanwhile. Type is the kind of value, which the sockets take."""

    data_type = Property(options=SWITCHABLE, default="string", name="Type")
    wait = Input(
        "enum",
        options=WAITS,
        default="done",
        description="Until Done: go on once After's steps have run; For a Duration and Until a "
        "Time wait a while after that",
    )
    duration = Input(
        float,
        default=1.0,
        min=0.0,
        usage_by_menu=("wait", "duration"),
        description="For a Duration: how many seconds to wait",
    )
    until = Input(
        str,
        name="Time",
        subtype="date",
        usage_by_menu=("wait", "time"),
        description="Until a Time: when to go on, a date (2026-10-19, its midnight) or a date and "
        "time (2026-10-19T09:30), with an offset (-04:00, Z) or without one for the engine's time "
        "zone. A time already past goes on at once",
    )
    value = Input(TypeFrom("data_type"), description="The value to pass on")
    after = Input(
        "any", multi=True, description="The steps to wait for: link each one's output here"
    )
    output = Output(TypeFrom("data_type"), id="value", name="Value")

    async def run(
        self,
        data_type: str,
        wait: str,
        duration: float,
        until: str,
        value: Any,
        after: list[Any],
    ) -> dict:
        if wait == "duration":
            end = time.time() + max(duration, 0.0)
        elif wait == "time":
            if not until.strip():
                raise Invalid("Until a Time needs a Time")
            end = instant(read_date(until)).timestamp()
        else:
            end = 0.0
        if end > time.time():
            try:
                ops = self.ctx.ops
            except RuntimeError:  # a run without the engine has no queue to lend its turn to
                await self.sleep(end)
            else:
                await ops.wait_aside(self.sleep(end), "time", self.ctx.cause)
        return {"value": value}

    async def sleep(self, end: float) -> None:
        """Until `end`, by the clock, its progress on the node about a hundred times on the way:
        at least once a second, and ten times a second at most."""
        start = time.time()
        message = until_text(end)
        step = min(1.0, max(0.1, (end - start) / 100))
        while (left := end - time.time()) > 0:
            self.ctx.progress(1 - left / (end - start), message)
            await asyncio.sleep(min(left, step))
        self.ctx.progress(1.0, message)
