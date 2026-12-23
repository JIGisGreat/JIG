"""The mark itself (docs/architecture/safeguards/generated-media.md): `Made`, what a model made or
edited and with which model files, its words, and the list of names it carries, written so a name
with a comma in it stays one name."""

from __future__ import annotations

import csv
import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from ..version import VERSION

IPTC = "http://cv.iptc.org/newscodes/digitalsourcetype/"
TYPES = {"made": "trainedAlgorithmicMedia", "edited": "compositeWithTrainedAlgorithmicMedia"}
KIND = {v: k for k, v in TYPES.items()}
_WORDS = {"made": "Made by a model", "edited": "Edited by a model"}
_SAID = re.compile(r"(Made|Edited) by a model with JIG[^:]*?(?:: (.*))?$", re.S)
SOFTWARE = f"JIG {VERSION}"


@dataclass(frozen=True)
class Made:
    """A model's mark: `kind` is `made` or `edited`; `models` the model files' names. `packet` is
    another program's XMP, read from a file it marked, carried as it was written rather than as
    JIG's (`foreign`); JIG's own words aren't added to it, since JIG didn't make it."""

    kind: str = "made"
    models: tuple[str, ...] = ()
    packet: str | None = field(default=None, compare=False)

    @property
    def foreign(self) -> bool:
        return self.packet is not None

    @property
    def source_type(self) -> str:
        return IPTC + TYPES[self.kind]

    @property
    def words(self) -> str:
        """ "Made by a model with JIG 0.8.0: z-image.safetensors"."""
        tail = f": {listed(self.models)}" if self.models else ""
        return f"{_WORDS[self.kind]} with JIG {VERSION}{tail}"

    def then(self, other: Made) -> Made:
        """This mark after `other`, a model's edit of what it made: still made by a model when
        it was, edited otherwise, with both's models."""
        kind = "made" if "made" in (self.kind, other.kind) else "edited"
        return Made(kind, unique([*other.models, *self.models]))


def model_name(file: str) -> str:
    """A model's file as the mark names it: its name without its folder or a checkpoint's part
    (`diffusion_models/z.safetensors` is `z.safetensors`)."""
    return file.split("#", 1)[0].rsplit("/", 1)[-1]


def unique(names: Iterable[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(n for n in names if n))


def listed(names: Iterable[str]) -> str:
    """Names joined by ", ", one with a comma or a quote in it quoted as CSV quotes it, so
    `names` reads them back as they were."""

    def one(n: str) -> str:
        return '"' + n.replace('"', '""') + '"' if ("," in n or '"' in n) else n

    return ", ".join(one(n) for n in names)


def names(text: str) -> tuple[str, ...]:
    """The names `listed` wrote (another program's plain list too)."""
    if not text.strip():
        return ()
    try:
        found = next(csv.reader([text.replace("\n", " ")], skipinitialspace=True), [])
    except csv.Error:
        found = text.split(",")
    return unique(n.strip() for n in found)


def kind_of(source_type: str) -> str | None:
    """`made` or `edited` for IPTC's digital source type, by its code or its address."""
    return KIND.get(source_type.strip().rsplit("/", 1)[-1])


def joined(marks: Iterable[Made | None]) -> Made | None:
    """What a picture or video made of several carries: none when none of them has one, made by
    a model when all that do were and nothing else went in, edited otherwise."""
    found = list(marks)
    some = [m for m in found if m is not None]
    if not some:
        return None
    whole = len(some) == len(found) and all(m.kind == "made" for m in some)
    return Made("made" if whole else "edited", unique(n for m in some for n in m.models))


def from_words(text: str | None) -> Made | None:
    """The mark in its words ("Made by a model with JIG 0.8.0: a, b"), as a format that keeps only
    a comment has it."""
    found = _SAID.match((text or "").strip())
    if not found:
        return None
    return Made("made" if found[1] == "Made" else "edited", names(found[2] or ""))


def ours(key: str, value: str) -> bool:
    """Whether a text field of a file (PNG's, a WAV's, an EXR's) is JIG's mark, which it may
    write again, rather than a person's or another program's, which it never replaces."""
    key = key.lower()
    if key in ("comment", "comments", "icmt"):
        return from_words(value) is not None
    if key in ("software", "isft"):
        return value.startswith("JIG ")
    if key == "xml:com.adobe.xmp":
        return 'xmp:CreatorTool="JIG ' in value
    return False
