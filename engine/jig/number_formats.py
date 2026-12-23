"""Excel's number formats, for showing a cell as its file has it
(docs/editors/spreadsheet.md#styles): a value as Read Spreadsheet gives it (a number, or a date as
ISO text) put through a format's code (`#,##0.00`, `0%`, `yyyy-mm-dd`, `[Red]-0.0`), giving the
text a cell shows and the colour a section names. Up to four sections, for positive numbers,
negative ones, zero and text, and conditions (`[>=100]`); placeholders, thousands and scaling,
percentages, exponents, fractions, dates and times and elapsed time. Numbers keep `.` and `,` as
written; months and days are in English, as the format codes are."""

from __future__ import annotations

import math
import re
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from functools import lru_cache
from typing import Any

# The formats Excel numbers rather than writes (ECMA-376 18.8.30); 14 and 22, a locale's short
# date, as Canada's.
BUILTIN = {
    0: "General", 1: "0", 2: "0.00", 3: "#,##0", 4: "#,##0.00",
    5: '"$"#,##0_);("$"#,##0)', 6: '"$"#,##0_);[Red]("$"#,##0)',
    7: '"$"#,##0.00_);("$"#,##0.00)', 8: '"$"#,##0.00_);[Red]("$"#,##0.00)',
    9: "0%", 10: "0.00%", 11: "0.00E+00", 12: "# ?/?", 13: "# ??/??",
    14: "yyyy-mm-dd", 15: "d-mmm-yy", 16: "d-mmm", 17: "mmm-yy", 18: "h:mm AM/PM",
    19: "h:mm:ss AM/PM", 20: "h:mm", 21: "h:mm:ss", 22: "yyyy-mm-dd h:mm",
    37: "#,##0 ;(#,##0)", 38: "#,##0 ;[Red](#,##0)", 39: "#,##0.00;(#,##0.00)",
    40: "#,##0.00;[Red](#,##0.00)", 45: "mm:ss", 46: "[h]:mm:ss", 47: "mm:ss.0",
    48: "##0.0E+0", 49: "@",
}  # fmt: skip

COLOURS = {
    "black": "#000000", "blue": "#0000ff", "cyan": "#00ffff", "green": "#00ff00",
    "magenta": "#ff00ff", "red": "#ff0000", "white": "#ffffff", "yellow": "#ffff00",
}  # fmt: skip

MONTHS = "January February March April May June July August September October November December"
DAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday"
_MONTHS, _DAYS = MONTHS.split(), DAYS.split()
_EPOCH = datetime(1899, 12, 30)

_TOKEN = re.compile(
    r'"[^"]*"|\\.|_.|\*.|\[[^\]]*\]|am/pm|a/p|general|e[+-]|y+|m+|d+|h+|s+|[0#?]|.', re.I | re.S
)
_CONDITION = re.compile(r"\[(<=|>=|<>|<|>|=)(-?[\d.]+)\]")
_HOURS = re.compile(r"(-?)(\d+):(\d\d):(\d\d(?:\.\d+)?)")


def _split(code: str) -> list[str]:
    """A code's sections, split at `;` outside quotes and brackets and not escaped (`\\;`)."""
    parts, at, quoted, bracket, escaped = [], 0, False, False, False
    for i, ch in enumerate(code):
        if escaped:
            escaped = False
        elif ch == "\\" and not quoted:
            escaped = True
        elif ch == '"' and not bracket:
            quoted = not quoted
        elif ch == "[" and not quoted:
            bracket = True
        elif ch == "]" and not quoted:
            bracket = False
        elif ch == ";" and not quoted and not bracket:
            parts.append(code[at:i])
            at = i + 1
    return [*parts, code[at:]]


class _Section:
    """One section, read into tokens: `(kind, text)`."""

    def __init__(self, code: str) -> None:
        self.colour: str | None = None
        self.condition: tuple[str, float] | None = None
        self.tokens: list[tuple[str, str]] = []
        for raw in _TOKEN.findall(code):
            low = raw.lower()
            if raw.startswith('"'):
                self.tokens.append(("lit", raw[1:-1]))
            elif raw[0] == "\\" or (raw[0] in "$-+()/:!^&'~{}<>= " and len(raw) == 1):
                self.tokens.append(("lit", raw[-1]))
            elif raw[0] == "_":
                self.tokens.append(("lit", " "))
            elif raw[0] == "*":
                continue  # a fill to the cell's width
            elif raw.startswith("["):
                self._bracket(raw[1:-1])
            elif low in ("am/pm", "a/p"):
                self.tokens.append(("ampm", raw))
            elif low == "general":
                self.tokens.append(("general", raw))
            elif low in ("e+", "e-"):
                self.tokens.append(("exp", raw[1]))
            elif low[0] in "ymdhs":
                self.tokens.append(("date", low))
            elif raw in "0#?":
                self.tokens.append(("digit", raw))
            elif raw in ".,%@":
                self.tokens.append((raw, raw))
            else:
                self.tokens.append(("lit", raw))
        kinds = {k for k, _ in self.tokens}
        self.dated = bool(kinds & {"date", "elapsed", "ampm"})
        self.text = "@" in kinds

    def _bracket(self, inside: str) -> None:
        low = inside.lower()
        if low in COLOURS:
            self.colour = COLOURS[low]
        elif low and low[0] in "hms" and set(low) == {low[0]}:
            self.tokens.append(("elapsed", low))
        elif found := _CONDITION.fullmatch(f"[{inside}]"):
            self.condition = (found[1], float(found[2]))
        elif inside.startswith("$"):
            self.tokens.append(("lit", inside[1:].split("-")[0]))

    def holds(self, x: float) -> bool:
        if not self.condition:
            return True
        op, n = self.condition
        return {
            "<": x < n, ">": x > n, "=": x == n, "<=": x <= n, ">=": x >= n, "<>": x != n
        }[op]  # fmt: skip


@lru_cache(maxsize=512)
def _sections(code: str) -> list[_Section]:
    return [_Section(s) for s in _split(code)][:4]


def is_general(code: str | None) -> bool:
    return not code or code.strip().lower() == "general"


def format_value(code: str | None, value: Any) -> tuple[str, str | None] | None:
    """`value` as `code` shows it, and the colour its section names; None when it shows as it
    is (General, a boolean, an empty cell, or text the code has no section for)."""
    if is_general(code) or value is None or isinstance(value, bool):
        return None
    sections = _sections(code or "")
    if isinstance(value, str):
        moment = _moment(value)
        if moment is not None and any(s.dated for s in sections):
            return _numeric(sections, moment)
        text = sections[3] if len(sections) == 4 else next((s for s in sections if s.text), None)
        if not text:
            return None
        return "".join(
            value if k == "@" else t for k, t in text.tokens if k == "lit" or k == "@"
        ), text.colour
    return _numeric(sections, float(value))


def _moment(text: str) -> float | datetime | timedelta | None:
    """A date, a time or a duration as Read Spreadsheet gives one, back as what it was."""
    if found := _HOURS.fullmatch(text):
        sign = -1 if found[1] else 1
        return timedelta(hours=int(found[2]), minutes=int(found[3]), seconds=float(found[4])) * sign
    if len(text) < 8 or not text[0].isdigit() or text[4:5] != "-":
        return None
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _pick(sections: list[_Section], x: float) -> tuple[_Section, bool]:
    """The section for `x`, and whether it shows the sign (a section of its own doesn't)."""
    if any(s.condition for s in sections[:2]):
        for s in sections[:2]:
            if s.condition and s.holds(x):
                return s, x < 0 and s.condition[1] >= 0
        rest = [s for s in sections[:3] if not s.condition]
        return (rest[0] if rest else sections[-1]), x < 0
    numeric = [s for s in sections if not (s.text and len(sections) == 4 and s is sections[3])]
    if x < 0 and len(numeric) >= 2:
        return numeric[1], False
    if x == 0 and len(numeric) >= 3:
        return numeric[2], False
    return numeric[0], x < 0


def _numeric(
    sections: list[_Section], value: float | datetime | timedelta
) -> tuple[str, str | None] | None:
    if isinstance(value, datetime):
        serial = (value - _EPOCH) / timedelta(days=1)
    elif isinstance(value, timedelta):
        serial = value / timedelta(days=1)
    else:
        serial = value
    section, signed = _pick(sections, serial)
    if section.text and not any(k in ("digit", "general") for k, _ in section.tokens):
        return None  # a number in a text format shows as it is
    if section.dated:
        moment = value if isinstance(value, datetime) else None
        return _dated(section, serial, moment), section.colour
    if not isinstance(value, int | float):
        value = serial
    text = _number(section, abs(value) if signed or len(sections) > 1 else value)
    # A negative keeps its sign though it rounds to zero, as Excel shows it (`-0.0`).
    return ("-" + text if signed else text), section.colour


def _round(x: float, places: int) -> str:
    return str(Decimal(repr(x)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def _whole(digits: str, holders: list[str], grouped: bool) -> str:
    """The whole part, padded as its placeholders say and grouped by thousands."""
    if digits == "0" and "0" not in holders:
        digits = ""
    zeros = sum(1 for h in holders if h == "0")
    spaces = sum(1 for h in holders if h == "?")
    digits = digits.rjust(zeros, "0")
    if grouped and len(digits) > 3:
        head = len(digits) % 3 or 3
        digits = ",".join(
            [digits[:head]] + [digits[i : i + 3] for i in range(head, len(digits), 3)]
        )
    return digits.rjust(zeros + spaces, " ") if spaces else digits


def _number(section: _Section, x: float) -> str:
    tokens = section.tokens
    if not any(k in ("digit", "general") for k, _ in tokens):
        out = "".join(t for k, t in tokens if k in ("lit", "%"))
        return ("-" if x < 0 else "") + out
    kinds = [k for k, _ in tokens]
    negative = x < 0
    x = abs(x) * 100 ** kinds.count("%")
    slashed = "/" in [t for k, t in tokens if k == "lit"] and "exp" not in kinds
    if slashed and (fraction := _fraction(section, x)):
        return ("-" if negative else "") + fraction
    dot = kinds.index(".") if "." in kinds else None
    exp = kinds.index("exp") if "exp" in kinds else None
    end = min(i for i in (dot, exp, len(tokens)) if i is not None)
    whole = [t for k, t in tokens[:end] if k == "digit"]
    places = (
        [t for k, t in tokens[end : exp or len(tokens)] if k == "digit"] if dot is not None else []
    )
    later = [t for k, t in tokens[exp:] if k == "digit"] if exp is not None else []
    stop = exp or len(tokens)
    last = max((i for i, k in enumerate(kinds[:stop]) if k == "digit"), default=-1)
    last_whole = max((i for i, k in enumerate(kinds[:end]) if k == "digit"), default=-1)
    grouped = any(k == "," and i < last_whole for i, k in enumerate(kinds))
    # A comma after the whole part's placeholders, or after all of them, divides by a thousand.
    scale = sum(
        1 for i, k in enumerate(kinds[:stop]) if k == "," and (last_whole < i < end or i > last)
    )
    x /= 1000**scale
    power = 0
    if exp is not None and x:
        power = math.floor(math.log10(x))
        if len(whole) > 1 and "#" in whole:
            power -= power % len(whole)
        else:
            power -= max(len(whole) - 1, 0)
        x /= 10.0**power
        if float(_round(x, len(places))) >= 10 ** max(len(whole), 1):
            x, power = x / 10, power + 1
    rounded = _round(x, len(places))
    digits, _, decimals = rounded.partition(".")
    decimals = list(decimals)
    for i in range(len(places) - 1, -1, -1):
        if decimals[i] != "0" or places[i] == "0":
            break
        decimals[i] = " " if places[i] == "?" else ""
    parts = {"whole": _whole(digits, whole, grouped), "places": "".join(decimals)}
    if exp is not None:
        sign = "-" if power < 0 else ("+" if tokens[exp][1] == "+" else "")
        parts["exp"] = sign + str(abs(power)).rjust(sum(1 for h in later if h == "0"), "0")
    # Placeholders with text between (`000-0000`) take the whole part's digits from the right.
    holders = [i for i, k in enumerate(kinds[:end]) if k == "digit"]
    spread = (
        any(kinds[i] not in ("digit", ",") for i in range(holders[0], holders[-1]))
        if holders
        else False
    )
    chars = parts["whole"].replace(",", "")
    out, done = [], set()
    for i, (kind, text) in enumerate(tokens):
        if kind == "digit" or kind == "general":
            part = "whole" if i < end else "places" if exp is None or i < exp else "exp"
            if kind == "general":
                out.append(f"{x:.12g}".upper())
            elif part == "whole" and spread:
                j, n = holders.index(i), len(holders)
                at = len(chars) - (n - j)
                out.append(chars[: max(at + 1, 0)] if j == 0 else chars[at] if at >= 0 else "")
            elif part not in done:
                done.add(part)
                out.append(parts[part])
        elif kind == "exp":
            out.append("E")
        elif kind in ("lit", ".", "%"):
            out.append(text)
    return ("-" if negative else "") + "".join(out)


def _fraction(section: _Section, x: float) -> str | None:
    """`# ?/?` and its kind: a whole part, if it has one, then the rest as a fraction with
    as many digits below as it has placeholders, or over the number it names (`# ?/16`)."""
    tokens = section.tokens
    slash = next(i for i, (k, t) in enumerate(tokens) if k == "lit" and t == "/")
    top = slash
    while top > 0 and tokens[top - 1][0] == "digit":
        top -= 1
    below = tokens[slash + 1 :]
    # A denominator named (`/16`, `/10`, its 0 read as a placeholder), else placeholders (`/??`).
    fixed = ""
    for _, t in below:
        if not t.isdigit():
            break
        fixed += t
    fixed = fixed if fixed.lstrip("0") else ""
    under = [] if fixed else [t for k, t in below if k == "digit"]
    if top == slash or not (under or fixed):
        return None
    has_whole = any(k == "digit" for k, _ in tokens[:top])
    whole = math.floor(x) if has_whole else 0
    rest = Fraction(repr(x)) - whole  # as written, so 0.35 is 7/20 and not just under
    # Over a named denominator, unreduced: 24/100, not 6/25.
    over = math.floor(rest * int(fixed) + Fraction(1, 2)) if fixed else None
    if over is not None:
        rest = Fraction(over, int(fixed))
    else:
        rest = rest.limit_denominator(10 ** len(under) - 1)
    if rest == 1:
        whole, rest, over = whole + 1, Fraction(0), 0
    upper = str(over if over is not None else rest.numerator)
    lower = fixed or str(rest.denominator)
    if has_whole and rest == 0:
        return str(whole)
    lead = f"{whole} " if has_whole and whole else ""
    return f"{lead}{upper}/{lower}"


def _dated(section: _Section, serial: float, moment: datetime | None) -> str:
    """A date or time, `serial` days from Excel's epoch."""
    tokens = section.tokens
    twelve = any(k == "ampm" for k, _ in tokens)
    tenths = 0
    for i, (k, _) in enumerate(tokens):
        if k == "." and i + 1 < len(tokens) and tokens[i + 1][0] == "digit":
            tenths = max(tenths, sum(1 for kk, _ in tokens[i + 1 : i + 4] if kk == "digit"))
    seconds = round(serial * 86400, tenths)
    when = moment if moment and not tenths else _EPOCH + timedelta(seconds=seconds)
    if moment and not tenths and moment.microsecond >= 500_000:
        when = moment.replace(microsecond=0) + timedelta(seconds=1)
    out: list[str] = []
    for i, (kind, text) in enumerate(tokens):
        if kind == "date":
            out.append(_part(text, when, tokens, i, twelve))
        elif kind == "elapsed":
            unit = {"h": 3600, "m": 60, "s": 1}[text[0]]
            out.append(str(int(abs(seconds) // unit)).rjust(len(text), "0"))
        elif kind == "ampm":
            pm = when.hour >= 12
            out.append(("PM" if pm else "AM") if len(text) > 3 else ("P" if pm else "A"))
        elif kind == "." and i + 1 < len(tokens) and tokens[i + 1][0] == "digit":
            n = sum(1 for kk, _ in tokens[i + 1 : i + 4] if kk == "digit")
            out.append("." + f"{when.microsecond / 1e6:.{n}f}"[2:])
        elif kind == "digit" and i and tokens[i - 1][0] in (".", "digit"):
            continue
        elif kind in ("lit", ".", ","):
            out.append(text)
    return "".join(out)


def _minutes(tokens: list[tuple[str, str]], i: int) -> bool:
    """Whether the `m` at `i` is minutes: after hours, or before seconds."""
    for k, t in reversed(tokens[:i]):
        if k in ("date", "elapsed"):
            if t[0] == "h":
                return True
            break
    for k, t in tokens[i + 1 :]:
        if k in ("date", "elapsed"):
            return t[0] == "s"
    return False


def _part(text: str, when: datetime, tokens: list[tuple[str, str]], i: int, twelve: bool) -> str:
    n, c = len(text), text[0]
    if c == "y":
        return f"{when.year % 100:02}" if n <= 2 else f"{when.year:04}"
    if c == "m" and (n <= 2 and _minutes(tokens, i)):
        return f"{when.minute:0{n}}"
    if c == "m":
        name = _MONTHS[when.month - 1]
        return [f"{when.month}", f"{when.month:02}", name[:3], name, name[0]][min(n, 5) - 1]
    if c == "d":
        name = _DAYS[when.weekday()]
        return [f"{when.day}", f"{when.day:02}", name[:3], name][min(n, 4) - 1]
    if c == "h":
        hour = (when.hour % 12 or 12) if twelve else when.hour
        return f"{hour:0{min(n, 2)}}"
    return f"{when.second:0{min(n, 2)}}"
