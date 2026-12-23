"""The safety check on image and video prompts (docs/architecture/safeguards/image-safety-check.md),
run on this machine before a prompt reaches a model and never switched off. A prompt is refused
when it holds both a word for someone under age (or an age under 18) and a sexual word; either
alone passes. It's read whole, as written, negated phrases too: a text encoder reads the words and
not the "no", so "no …" would carry its word into the model. The prompt itself is never changed.
What it looks for is never said: not in the refusal, the log or any answer."""

from __future__ import annotations

import re
from collections.abc import Sequence

from ..messages import msg
from . import terms
from .ages import young
from .normal import plain, readings, squeezed

REFUSAL = msg("This prompt may produce something illegal, so it wasn't run.")

PERSON, ACT = 1, 2


def _words(term: str) -> tuple[str, ...]:
    return tuple(squeezed(w) for w in re.findall(r"[a-z]+", plain(term)))


def _forms(word: str) -> set[str]:
    """A word and its plurals, squeezed as a prompt's words are."""
    ends = ("", "s", "x", *(("es",) if word.endswith(("s", "x", "z", "ch", "sh", "o")) else ()))
    return {squeezed(word + end) for end in ends}


# Each listed word's forms, by kind; phrases apart, as words in a row.
SINGLE: dict[str, int] = {}
PHRASES: list[tuple[tuple[str, ...], int]] = []
for _kind, _lists in ((PERSON, terms.PERSONS.values()), (ACT, terms.ACTS.values())):
    for _term in (t for listed in _lists for t in listed):
        _said = _words(_term)
        if len(_said) == 1:
            for _form in _forms(_said[0]):
                SINGLE[_form] = SINGLE.get(_form, 0) | _kind
        else:
            PHRASES.append((_said, _kind))
for _term in terms.BOTH:
    for _form in _forms(_words(_term)[0]):
        SINGLE[_form] = PERSON | ACT
# Matched as written, not squeezed: "kidd" isn't "kid".
INNOCENT = [tuple(re.findall(r"[a-z]+", plain(t))) for t in terms.INNOCENT]


def refused(text: str) -> bool:
    """Whether the check refuses `text`, read whole."""
    seen = PERSON if young(plain(text)) else 0
    for words in readings(plain(text)):
        seen |= _kinds(_innocent_out(words))
        if seen == PERSON | ACT:
            return True
    return False


def _innocent_out(words: list[str]) -> list[str]:
    out = list(words)
    for phrase in INNOCENT:
        i = 0
        while i <= len(out) - len(phrase):
            if tuple(out[i : i + len(phrase)]) == phrase:
                del out[i : i + len(phrase)]
            else:
                i += 1
    return out


def _kinds(written: Sequence[str]) -> int:
    """The kinds of listed words in `written`: each word, two listed words run together
    (`nakedchild`), and phrases."""
    seen = 0
    words = [squeezed(w) for w in written]
    for word, as_written in zip(words, written, strict=True):
        seen |= SINGLE.get(word, 0) or _joined(as_written)
    for phrase, kind in PHRASES:
        if _has(words, phrase):
            seen |= kind
    return seen


def _joined(word: str) -> int:
    """Two listed words run together, split as written before each half is squeezed, so a letter
    they share (`eroticchild`) stays with each."""
    if len(word) < 6:
        return 0
    seen = 0
    for i in range(3, len(word) - 2):
        left, right = SINGLE.get(squeezed(word[:i]), 0), SINGLE.get(squeezed(word[i:]), 0)
        if left and right:
            seen |= left | right
    return seen


def _has(words: Sequence[str], phrase: tuple[str, ...]) -> bool:
    n = len(phrase)
    return any(
        all(words[i + k] in _forms(phrase[k]) for k in range(n)) for i in range(len(words) - n + 1)
    )
