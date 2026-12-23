"""The editor's search, for what the engine filters as the editor does (the task filter,
docs/editors/window/area-header.md#search-and-filter): each word of the query, ignoring case and in
any order, is found in one of the fields, closely or fuzzily. The twin of the editor's
`utils/search.ts`, tested against it; change both together."""

from __future__ import annotations

import re
from collections.abc import Callable
from functools import lru_cache

WHOLE = 100
START = 90
INSIDE = 70
INITIALS = 60
TYPO = 50
LETTERS = 30
# A field after the first (a description, tags) counts for less.
LATER = 0.6

WORD = re.compile(r"[^\W_]+")


def query_words(query: str) -> list[str]:
    return query.lower().split()


def score(query: str, *fields: str | None) -> float:
    """How closely the query matches the fields, 0 when it doesn't; an empty query scores 1."""
    words = query_words(query)
    if not words:
        return 1
    texts = [f.lower() for f in fields if f]
    if not texts:
        return 0
    # Split into words only if a fuzzy step needs them: most words are found without.
    split: dict[int, list[str]] = {}

    def words_of(i: int) -> list[str]:
        if i not in split:
            split[i] = WORD.findall(texts[i])
        return split[i]

    total = 0.0
    first = True
    for w in words:
        best = _word_score(w, texts[0], lambda: words_of(0))
        if not best:
            first = False
        for i in range(1, len(texts)):
            if best >= WHOLE:
                break
            best = max(best, _word_score(w, texts[i], lambda i=i: words_of(i)) * LATER)
        if not best:
            return 0
        total += best
    # Of those found in the first field alike, the shorter field is the closer.
    tight = 10 * len(" ".join(words)) / max(len(texts[0]), 1) if first else 0
    return total / len(words) + tight


def matches(query: str, *fields: str | None) -> bool:
    """Whether the query matches the fields at all, as `score` > 0 would say but cheaper: each
    word is looked for in every field as it's typed before any field is searched fuzzily."""
    words = query_words(query)
    if not words:
        return True
    texts = [f.lower() for f in fields if f]
    split: dict[int, list[str]] = {}

    def words_of(i: int) -> list[str]:
        if i not in split:
            split[i] = WORD.findall(texts[i])
        return split[i]

    return all(
        any(w in t for t in texts)
        or any(_fuzzy(w, t, lambda i=i: words_of(i)) for i, t in enumerate(texts))
        for w in words
    )


def _in_word(text: str, at: int) -> bool:
    return 0 <= at < len(text) and WORD.match(text[at]) is not None


def _word_score(w: str, text: str, words_of: Callable[[], list[str]]) -> float:
    found = False
    start = False
    at = text.find(w)
    while at >= 0:
        found = True
        if not _in_word(text, at - 1):
            if not _in_word(text, at + len(w)):
                return WHOLE
            start = True
        at = text.find(w, at + 1)
    if start:
        return START
    if found:
        return INSIDE
    return _fuzzy(w, text, words_of)


def _fuzzy(w: str, text: str, words_of: Callable[[], list[str]]) -> float:
    """How closely a word not found as it's typed is found fuzzily."""
    if len(w) < 2:
        return 0
    # A quick no: each letter the text lacks is a typo, and the starts of words and the
    # letters in order want none.
    missing = sum(c not in text for c in w)
    if missing > _typos_allowed(w):
        return 0
    words = words_of()
    if not missing and _initials(w, words):
        return INITIALS
    typo = _typos(w, words)
    if typo or missing:
        return typo
    return _letters(w, text)


def _initials(w: str, words: list[str]) -> bool:
    """The query word is the starts of several words in order: "ctc", "cltemp"."""

    def go(qi: int, wi: int, ci: int) -> bool:
        if qi == len(w):
            return True
        c = w[qi]
        if ci < len(words[wi]) and words[wi][ci] == c and go(qi + 1, wi, ci + 1):
            return True
        # The next word or one shortly after, so a long text doesn't match by chance.
        later = range(wi + 1, min(len(words), wi + 4))
        return any(words[j][0] == c and go(qi + 1, j, 1) for j in later)

    return any(x[0] == w[0] and go(1, i, 1) for i, x in enumerate(words))


def _typos_allowed(w: str) -> int:
    return 2 if len(w) >= 9 else 1 if len(w) >= 5 else 0


def _typos(w: str, words: list[str]) -> float:
    """A word, or its start, as the query word with a typo or two: one from five letters, two
    from nine."""
    allowed = _typos_allowed(w)
    if not allowed:
        return 0
    best = allowed + 1
    for x in words:
        best = min(best, _nearest(w, x, allowed))
        if best == 1:
            break
    return TYPO - 10 * best if best <= allowed else 0


@lru_cache(maxsize=65536)
def _nearest(w: str, x: str, allowed: int) -> int:
    """The fewest typos between the query word and a word or its start, past `allowed` when
    it's further. Kept for words met again, as a search over many things meets the same words
    in many of them, and typing meets them again."""
    # One typo leaves the first letter, or moves the second there: the rest can't be near.
    if allowed == 1 and w[0] not in x[:2] and w[1] not in x[:2]:
        return allowed + 1
    best = allowed + 1
    # The word, or as much of it as was typed, give or take a letter.
    for n in (len(w) - 1, len(w), len(w) + 1):
        if n < len(w) - allowed or n > len(x):
            continue
        best = min(best, _distance(w, x[:n], allowed))
    return best


def _distance(a: str, b: str, most: int) -> int:
    """Edits from one to the other (Damerau's: a swap of two letters is one), stopping past
    `most`."""
    rows = [list(range(len(b) + 1))]
    for i in range(1, len(a) + 1):
        row = [i]
        low = i
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            d = min(rows[i - 1][j] + 1, row[j - 1] + 1, rows[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d = min(d, rows[i - 2][j - 2] + 1)
            row.append(d)
            low = min(low, d)
        if low > most:
            return most + 1
        rows.append(row)
    return rows[len(a)][len(b)]


def _letters(w: str, text: str) -> float:
    """The query word's letters in order from a word's start, close together: "svtxt" in
    "save text"."""
    most = len(w) * 2
    best = 0.0
    s = text.find(w[0])
    while s >= 0:
        if not _in_word(text, s - 1):
            at = s
            i = 1
            while i < len(w):
                at = text.find(w[i], at + 1)
                if at < 0 or at - s >= most:
                    break
                i += 1
            if i == len(w):
                best = max(best, LETTERS * len(w) / (at - s + 1))
        s = text.find(w[0], s + 1)
    return best
