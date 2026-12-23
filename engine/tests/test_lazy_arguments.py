"""What a node with lazy inputs is called with, and what's logged when that goes wrong
(docs/graph/execution/running.md#lazy-inputs)."""

from __future__ import annotations

import asyncio

import pytest
from helpers import link, node
from test_lazy import RAN, REG, compile_, mark

from jig import Input, Node, Output
from jig import node as node_decorator
from jig.executor import Executor, NodeError


@node_decorator("test.lazy_menu")
class LazyMenu(Node):
    """A lazy menu it pulls only when asked to."""

    use = Input(bool)
    mode = Input(str, options=[("loud", "Loud"), ("soft", "Soft")], lazy=True)
    out = Output(str)

    def needs(self, use: bool, mode) -> list:
        return ["mode"] if use else []

    def run(self, use: bool, mode) -> dict:
        return {"out": mode or "none"}


REG.register(LazyMenu)


@pytest.fixture(autouse=True)
def _clear():
    RAN.clear()


def run(plan, records: list[dict] | None = None) -> dict:
    record = records.append if records is not None else None
    return asyncio.run(Executor(plan, lambda e: None, record=record).run())


def menu(use: bool, mode: str):
    return compile_(
        [mark("m", mode), node("n", "test.lazy_menu", values={"use": use})],
        [link("m", "out", "n", "mode"), link("n", "out", "out", "r")],
    )


def test_a_lazy_menu_not_pulled_is_not_checked_against_its_options():
    assert run(menu(False, "shout")) == {"r": "none"} and RAN == []
    assert run(menu(True, "soft")) == {"r": "soft"}


def test_a_lazy_menu_pulled_is_checked():
    with pytest.raises(NodeError, match="is not one of its options"):
        run(menu(True, "shout"))


def test_an_error_in_needs_is_logged():
    plan = compile_(
        [mark("a"), node("n", "test.bad_needs")],
        [link("a", "out", "n", "a"), link("n", "out", "out", "r")],
    )
    records: list[dict] = []
    with pytest.raises(NodeError):
        run(plan, records)
    [rec] = records
    assert rec["node"] == "n" and "can't decide" in rec["error"] and rec["inputs"] == {"a": None}


def test_an_input_failing_its_options_is_logged():
    records: list[dict] = []
    with pytest.raises(NodeError):
        run(menu(True, "shout"), records)
    assert [(r["node"], "options" in r.get("error", "")) for r in records] == [
        ("m", False),
        ("n", True),
    ]
