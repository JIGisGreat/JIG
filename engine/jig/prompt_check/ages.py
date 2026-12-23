"""A stated age under 18, for the prompt check (docs/architecture/safeguards/image-safety-check.md):
"12 years old", "12yo", "aged 12", "12 ans", "under 18", in digits or in words, a number in words
read whole ("twenty-five", "vingt et un", "soixante-dix", "quatre-vingts"). An age that isn't a
person's is passed over: a thing's ("whisky aged 12 years"), a measure ("under 18 degrees"), and a
time in French ("il y a 10 ans", "10 ans plus tard")."""

from __future__ import annotations

import re

from . import terms

NUMBERS = {
    **terms.UNITS,
    **terms.TEENS,
    **terms.TENS,
    **terms.UNITES,
    **terms.DIZAINE,
    **terms.DIZAINES,
}
THINGS = frozenset(terms.THINGS)


def _any(words) -> str:
    """Any of `words`, whole."""
    return "(?:" + "|".join(sorted(map(re.escape, words), key=len, reverse=True)) + ")(?![a-z])"


J = r"(?:\s*-\s*|\s+)"
EN = rf"(?:{_any(terms.TENS)}(?:{J}{_any(terms.UNITS)})?|{_any(terms.TEENS)}|{_any(terms.UNITS)})"
_FR_ONE = rf"(?:dix{J}(?:sept|huit|neuf)(?![a-z])|{_any(terms.DIZAINE)}|{_any(terms.UNITES)})"
_FR_TENS = rf"(?:quatre{J}vingts?(?![a-z])|{_any(terms.DIZAINES)})"
FR = rf"(?:{_FR_TENS}(?:{J}(?:et{J})?{_FR_ONE})?|{_FR_ONE})"
NUM = rf"(\d{{1,2}}|{EN}|{FR})"

# 12 years old, 12-year-old, 12yo, 12 y/o.
OLD = re.compile(rf"(?<![\w.]){NUM}\s*[-_ ]?\s*(?:years?|yrs?|y)\s*[-_ /.]?\s*(?:old|o)\b")
# Aged 12, age: 12.
AGED = re.compile(rf"\baged?\s*[:=]?\s*{NUM}(?!\w)")
# 12 ans, de 12 ans.
ANS = re.compile(rf"(?<![\w.]){NUM}\s*[-_ ]?\s*ans\b")
UNDER = re.compile(
    r"\b(?:under|below)\s+(?:the\s+age\s+of\s+)?(?:18|eighteen)\b"
    r"(?!\s*(?:°|%|(?:degrees?|deg|percent|[cmk]?m|kg|lbs?|ft|mph|inch(?:es)?|feet|foot|metres?"
    r"|meters?|miles?|pounds?|dollars?|euros?|minutes?|seconds?|hours?|days?|weeks?|months?)\b))"
    r"|\bmoins\s+de\s+(?:18|dix[- ]huit)\s+ans\b"
)
# "Il y a 10 ans" is ten years ago, and "10 ans plus tard" ten years on.
AGO = re.compile(r"(?:\by\s+a|\bdepuis|\bpendant|\bdans|\bil\s+y\s+a)\s*$")
LATER = re.compile(r"^\s*(?:plus\s+(?:tard|tot)|apres|avant|auparavant|de\b|d\W)")
WORD = re.compile(r"[a-z]+")
# The word just after "12 year old", or just before "aged 12" or "(de) 12 ans".
AFTER = re.compile(r"[ \t]+([a-z]+)")
BEFORE = re.compile(r"\b([a-z]+)[ \t]+(?:de[ \t]+)?$")


def young(text: str) -> bool:
    """Whether `text`, plain, says an age under 18."""
    if UNDER.search(text):
        return True
    for pattern in (OLD, AGED, ANS):
        for m in pattern.finditer(text):
            if pattern is OLD and _thing(AFTER.match(text[m.end() :])):
                continue
            if pattern is not OLD and _thing(BEFORE.search(text[: m.start()])):
                continue
            if pattern is ANS and (AGO.search(text[: m.start()]) or LATER.match(text[m.end() :])):
                continue
            if _number(m.group(1)) < 18:
                return True
    return False


def _thing(m: re.Match[str] | None) -> bool:
    """Whether the word next to an age, with nothing but a space between, is a thing's."""
    return m is not None and (m[1] in THINGS or m[1].removesuffix("s") in THINGS)


def _number(said: str) -> int:
    """A number in digits or words, read whole: "quatre-vingt-dix" is 90."""
    if said.isdigit():
        return int(said)
    n, before = 0, ""
    for word in WORD.findall(said):
        if word == "et":
            continue
        if word.startswith("vingt") and before == "quatre":
            n += 80 - 4
        else:
            n += NUMBERS.get(word, 99)
        before = word
    return n
