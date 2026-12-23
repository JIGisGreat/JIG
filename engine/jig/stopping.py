"""Work in a thread that stops when the task awaiting it is cancelled
(docs/graph/execution/caching-and-live-runs.md#live-runs). A running thread can't be killed, so the
work says where it may stop (`check`, between its steps) and stops there once the task that started
it is cancelled; the task waits for it to stop before it ends, so a run's slot is held until its
threads are done and a replaced live run's work never runs on beside the run that replaced it.
Work split over a pool's threads goes through `spread`, which gives them the stop."""

from __future__ import annotations

import asyncio
import contextvars
import functools
import os
import threading
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import Any

# Set in a thread `threaded` started when the task awaiting it is cancelled.
_STOP: contextvars.ContextVar[threading.Event | None] = contextvars.ContextVar("stop", default=None)


class Stopped(Exception):
    """Work in a thread stopped at a step, as the task awaiting it was cancelled."""


def check() -> None:
    """Stop here if the task awaiting this thread's work was cancelled: between the steps of
    work in a thread. Outside one, nothing."""
    stop = _STOP.get()
    if stop is not None and stop.is_set():
        raise Stopped


def checked[T](value: T) -> T:
    """`value`, made by one step, unless the next is stopped (`check`)."""
    check()
    return value


def spread[P](work: Callable[[P], Any], parts: Sequence[P]) -> None:
    """`work` for each of `parts`, on a pool's threads when there are several, each part in a
    copy of this thread's context so the stop it was given reaches the pool's threads (which
    start with none), and checked before each part: a stopped search ends within one part."""
    if len(parts) == 1:
        check()
        work(parts[0])
    elif parts:

        def part(each: tuple[contextvars.Context, P]) -> None:
            each[0].run(checked_work, each[1])

        def checked_work(p: P) -> None:
            check()
            work(p)

        with ThreadPoolExecutor(min(len(parts), os.cpu_count() or 1)) as pool:
            list(pool.map(part, [(contextvars.copy_context(), p) for p in parts]))


async def threaded[T](work: Callable[..., T], *args: Any) -> T:
    """What `work` gives, done in a thread with this task's context, as `asyncio.to_thread`
    does. Cancelled, the work is told to stop at its next `check` (not started, it never is),
    and this waits for it to end before the cancel goes on."""
    stop = threading.Event()
    context = contextvars.copy_context()
    context.run(_STOP.set, stop)

    def guarded() -> T:
        check()
        return work(*args)

    loop = asyncio.get_running_loop()
    future = loop.run_in_executor(None, functools.partial(context.run, guarded))
    try:
        return await asyncio.shield(future)
    except asyncio.CancelledError:
        stop.set()
        future.add_done_callback(_retrieved)
        await asyncio.wait({future})  # cancelled again (the engine stopping), it goes on
        raise


def _retrieved(future: asyncio.Future) -> None:
    """An ended thread's error, seen so it isn't reported as never retrieved."""
    if not future.cancelled():
        future.exception()
