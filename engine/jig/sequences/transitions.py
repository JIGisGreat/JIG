"""A sequence's cross-dissolves (docs/nodes/sequences.md#editing): added at the cut where one
strip ends and the next starts in a channel, changed (how long, and how much of it each side of
the cut) and removed, each on a `Sequence` held whole and checked after (`model.check`)."""

from __future__ import annotations

from typing import Any

from .edits import _known, _whole
from .model import Invalid, Sequence, Transition, check, meets

TRANSITION_CHANGES = ("length", "before", "after")


def add_transition(seq: Sequence, given: list[str], length: int) -> Transition:
    """A cross-dissolve at the cut between two strips of a channel, centred on it."""
    if len(given) != 2:
        raise Invalid("A cross-dissolve joins two strips: give their two ids")
    a, b = sorted((seq.strip(given[0]), seq.strip(given[1])), key=lambda s: s.start)
    if a.picture != b.picture:
        raise Invalid("A cross-dissolve joins two pictures or two sounds, not one of each")
    if a.channel != b.channel or a.end != b.start:
        raise Invalid(
            "A cross-dissolve is at a cut: {b} has to start where {a} ends, in its channel",
            a=a.name or a.id,
            b=b.name or b.id,
        )
    if length < 1 or length // 2 > a.length or length - length // 2 > b.length:
        raise Invalid("The cross-dissolve's Length is 1 frame or more, within both strips")
    seq.transitions = [t for t in seq.transitions if t.a != a.id]
    t = Transition(seq.new_id("transition"), a.id, b.id, length // 2, length - length // 2)
    seq.transitions.append(t)
    check(seq)
    return t


def transition(seq: Sequence, tid: str) -> Transition:
    for t in seq.transitions:
        if t.id == tid:
            return t
    raise Invalid("The sequence has no transition {id}: Sequence Info lists them", id=repr(tid))


def change_transitions(seq: Sequence, given: list[str], changes: dict[str, Any]) -> None:
    """Each transition's Length, centred on its cut as one added is, then its Before (frames
    before the cut) and After (frames after it); refused when it would reach past either
    strip's end, or last no frames."""
    _known(changes, TRANSITION_CHANGES, "Changes")
    for tid in given:
        t = transition(seq, tid)
        if "length" in changes:
            length = _whole(changes["length"], "Length")
            t.before, t.after = length // 2, length - length // 2
        if "before" in changes:
            t.before = _whole(changes["before"], "Before")
        if "after" in changes:
            t.after = _whole(changes["after"], "After")
        if t.before < 0 or t.after < 0 or t.length < 1:
            raise Invalid("A cross-dissolve lasts 1 frame or more, none of it less than 0")
        strips = {s.id: s for s in seq.strips}
        if not meets(strips.get(t.a), strips.get(t.b), t):
            raise Invalid("The cross-dissolve's frames are within both strips it joins")
    check(seq)


def remove_transitions(seq: Sequence, given: list[str]) -> int:
    before = len(seq.transitions)
    seq.transitions = [t for t in seq.transitions if t.id not in set(given)]
    return before - len(seq.transitions)
