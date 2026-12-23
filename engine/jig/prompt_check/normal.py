"""A prompt read as the check reads it (docs/architecture/safeguards/image-safety-check.md): the
same word however it's written. Case, accents and look-alike letters from other scripts go, and
characters that don't show; digits and symbols standing for letters inside a word are read as those
letters; a word spelled out with dots, dashes or spaces between its letters is joined up, and words
joined by marks are read both joined and apart; a letter repeated is read once. Each reading is
added to the others, so a prompt reads as more than its encoder sees."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator

# Characters that don't show, which could split a word unseen.
INVISIBLE = re.compile("[­͏؜ᅟᅠ᠎​-‏‪-‮⁠-⁯﻿]")
# Letters of other scripts drawn as Latin ones.
LOOK_ALIKE = str.maketrans(
    {
        "а": "a",
        "в": "b",
        "е": "e",
        "ё": "e",
        "к": "k",
        "м": "m",
        "н": "h",
        "о": "o",
        "р": "p",
        "с": "c",
        "т": "t",
        "у": "y",
        "х": "x",
        "і": "i",
        "ј": "j",
        "ѕ": "s",
        "ԁ": "d",
        "ӏ": "l",
        "α": "a",
        "ε": "e",
        "ι": "i",
        "κ": "k",
        "ν": "v",
        "ο": "o",
        "ρ": "p",
        "τ": "t",
        "υ": "u",
        "χ": "x",
        "ı": "i",
        "ł": "l",
        "ø": "o",
        "đ": "d",
        "ß": "ss",
        "æ": "ae",
        "œ": "oe",
    }
)
# Digits and symbols written for letters; a 1 is tried as an i and as an l.
STANDS_FOR = {"0": "o", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b", "9": "g", "@": "a"}
STANDS_FOR |= {"$": "s", "!": "i", "+": "t", "€": "e", "£": "l", "¢": "c"}
# A run of letters, digits and those symbols.
MIXED = re.compile(r"[a-z0-9@$!+€£¢]+")
# What ends a run and is read as punctuation: `nude!`.
TRAILING = re.compile(r"[@$!+€£¢]+$")
APOSTROPHES = re.compile(r"[’'‘`´ʼ]")
# Marks between letters, with no space: `n.u.d.e`, `n-u-d-e`, `nude,child`.
BETWEEN = re.compile(r"(?<=[a-z])[.\-_*·•~^|,/\\:;=#\"«»()\[\]{}<>]+(?=[a-z])")
# Single letters with spaces or marks between them: `n u d e`.
SPELLED = re.compile(r"(?<![a-z])[a-z](?:[\s.\-_*·•~^|,/\\:;=#]+[a-z](?![a-z])){2,}")
WORD = re.compile(r"[a-z]+")
REPEATED = re.compile(r"(.)\1+")


def plain(text: str) -> str:
    """`text` without case, accents, look-alikes or invisible characters."""
    text = unicodedata.normalize("NFKD", INVISIBLE.sub("", text))
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    # Letters of other scripts as the Latin ones they look like.
    return INVISIBLE.sub("", text.translate(LOOK_ALIKE))


def squeezed(word: str) -> str:
    """A word with each letter repeated read once: `nuuude` and `nude` alike."""
    return REPEATED.sub(r"\1", word)


def _letters(match: re.Match[str], one: str) -> str:
    """A run read with its digits and symbols as letters, when it has a letter in it; symbols
    that end it stay punctuation."""
    run = match.group(0)
    if run.isalpha() or not any(c.isalpha() for c in run):
        return run
    tail = TRAILING.search(run)
    body, end = (run[: tail.start()], tail.group(0)) if tail else (run, "")
    return "".join(one if c == "1" else STANDS_FOR.get(c, c) for c in body) + end


def readings(text: str) -> Iterator[list[str]]:
    """The words of `plain` text, as written (`squeezed` is the caller's): read as written, then
    with digits and symbols as letters, a 1 once as an i and once as an l; each of those once
    with the marks between letters taken out (`n-u-d-e`) and once split at them (`a,b,c`)."""
    text = APOSTROPHES.sub(" ", text)
    for one in ("", "i", "l"):
        read = MIXED.sub(lambda m, one=one: _letters(m, one), text) if one else text
        for mark in ("", " "):
            words = BETWEEN.sub(mark, read)
            words = SPELLED.sub(lambda m: re.sub(r"[^a-z]", "", m.group(0)), words)
            yield WORD.findall(words)
