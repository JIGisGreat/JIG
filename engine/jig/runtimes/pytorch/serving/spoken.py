"""Text as it's said in English, for Speak Text (docs/ai/models/sound-and-3d.md#speaking): Phonon's
tokenizer tidies quotes, dashes and the first letter itself, but reads a digit as a digit, so
numbers, amounts, percentages, ordinals, years and times are spelled out here first, as Gradium's
own runtime does before its model sees the text."""

from __future__ import annotations

import re

ONES = [
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen",
    "nineteen",
]  # fmt: skip
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
SCALES = ("", "thousand", "million", "billion", "trillion")
# An ordinal's last word, where it isn't the cardinal's with "th".
ORDINAL = {
    "one": "first",
    "two": "second",
    "three": "third",
    "five": "fifth",
    "eight": "eighth",
    "nine": "ninth",
    "twelve": "twelfth",
}
# Each currency's unit and its hundredth, singular and plural.
MONEY = {
    "$": ("dollar", "dollars", "cent", "cents"),
    "£": ("pound", "pounds", "penny", "pence"),
    "€": ("euro", "euros", "cent", "cents"),
}
NUMBER = r"\d{1,3}(?:,\d{3})+|\d+"
AMOUNT = re.compile(
    rf"([$£€])\s?({NUMBER})(?:\.(\d+))?(\s+(?:thousand|million|billion|trillion)\b)?"
)
PERCENT = re.compile(rf"({NUMBER})(?:\.(\d+))?\s?%")
ORDINALS = re.compile(rf"\b({NUMBER})(st|nd|rd|th)\b", re.IGNORECASE)
TIME = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")
YEAR = re.compile(r"(?<!\d)(?<!\d[.,])(1[1-9]\d\d|20\d\d)(?!\d|[.,]\d)")
DECIMAL = re.compile(rf"({NUMBER})\.(\d+)")
NEGATIVE = re.compile(r"(?<![\w.])-(?=\d)")
DIGITS = re.compile(NUMBER)
# Where letters and digits meet (mp3, A4), spaced so each is said.
JOINED = re.compile(r"(?<=[^\W\d_])(?=\d)|(?<=\d)(?=[^\W\d_])")


def cardinal(n: int) -> str:
    """`n` in words (`1234`, "one thousand two hundred thirty-four"); past the trillions, its
    digits one by one."""
    if n < 0:
        return "minus " + cardinal(-n)
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("-" + ONES[n % 10] if n % 10 else "")
    if n < 1000:
        rest = n % 100
        return ONES[n // 100] + " hundred" + (" " + cardinal(rest) if rest else "")
    if n >= 1000 ** len(SCALES):
        return " ".join(ONES[int(d)] for d in str(n))
    words = []
    for scale in range(len(SCALES) - 1, -1, -1):
        part = n // 1000**scale % 1000
        if part:
            words.append(cardinal(part) + (" " + SCALES[scale] if scale else ""))
    return " ".join(words)


def ordinal(n: int) -> str:
    """`n` as an ordinal in words (`21`, "twenty-first")."""
    words = cardinal(n)
    head, sep, last = words.rpartition("-" if "-" in words.split(" ")[-1] else " ")
    if last in ORDINAL:
        last = ORDINAL[last]
    elif last.endswith("y"):
        last = last[:-1] + "ieth"
    else:
        last += "th"
    return head + sep + last


def year(n: int) -> str:
    """A year as it's said: 1984 "nineteen eighty-four", 1900 "nineteen hundred", 2005 "two
    thousand five", 2026 "twenty twenty-six"."""
    high, low = divmod(n, 100)
    if 2000 <= n < 2010:
        return cardinal(n)
    if low == 0:
        return cardinal(high) + " hundred"
    return cardinal(high) + (" oh " if low < 10 else " ") + cardinal(low)


def _whole(text: str) -> int:
    return int(text.replace(",", ""))


def _digits(text: str) -> str:
    return " ".join(ONES[int(d)] for d in text)


def _amount(m: re.Match[str]) -> str:
    one, many, cent, cents = MONEY[m[1]]
    whole, part, scale = _whole(m[2]), m[3], (m[4] or "").strip()
    if scale:
        number = cardinal(whole) + (" point " + _digits(part) if part else "")
        return f"{number} {scale} {many}"
    said = f"{cardinal(whole)} {one if whole == 1 else many}"
    if part:
        hundredths = int((part + "0")[:2])
        if hundredths:
            said += f" and {cardinal(hundredths)} {cent if hundredths == 1 else cents}"
    return said


def _time(m: re.Match[str]) -> str:
    hour, minute = int(m[1]), int(m[2])
    if minute == 0:
        return cardinal(hour) + " o'clock"
    return cardinal(hour) + (" oh " if minute < 10 else " ") + cardinal(minute)


def spoken(text: str) -> str:
    """`text` with its numbers spelled out as they're said."""
    text = re.sub(r"\s*&\s*", " and ", text)
    text = AMOUNT.sub(_amount, text)
    text = PERCENT.sub(
        lambda m: cardinal(_whole(m[1])) + (" point " + _digits(m[2]) if m[2] else "") + " percent",
        text,
    )
    text = ORDINALS.sub(lambda m: ordinal(_whole(m[1])), text)
    text = TIME.sub(_time, text)
    text = YEAR.sub(lambda m: year(int(m[1])), text)
    text = DECIMAL.sub(lambda m: f"{cardinal(_whole(m[1]))} point {_digits(m[2])}", text)
    text = NEGATIVE.sub("minus ", text)
    text = JOINED.sub(" ", text)
    return DIGITS.sub(lambda m: cardinal(_whole(m[0])), text)
