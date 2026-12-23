"""Media's recipes (docs/nodes/media/README.md): what they start from and their steps, checked as
a model or a link gives them, and the nodes' steps made."""

from __future__ import annotations

import contextlib
import json
import os
import re
from pathlib import Path
from typing import Any

from .. import files
from . import effects, generators, user_filters
from .reading import Invalid, number

TRANSFORMS = [("scale", "Scale"), ("crop", "Crop"), ("rotate", "Rotate"), ("flip", "Flip")]
# Blender's Flip node's axes.
FLIP_AXES = [("x", "Flip X"), ("y", "Flip Y"), ("xy", "Flip X & Y")]


# ── Recipes ────────────────────────────────────────────────────────────────────

# Steps that don't change timing, so a trim after them can become the input's seek.
# The widest or tallest a scaled picture may be: H.264's and HEVC's encoders take up to 16384.
MOST_PIXELS = 16384
TIMELESS = {"scale", "crop", "rotate", "flip", "volume", "mute"}
STEPS = (
    "trim, scale, crop, rotate, flip, speed, volume, normalize, fade, mute, filter, mix_audio, "
    "replace_audio, equalize, dynamics, echo, modulate or pitch"
)
AUDIO_OPERATIONS = [
    ("volume", "Volume"),
    ("normalize", "Normalize"),
    ("fade", "Fade"),
    ("mute", "Mute"),
]
# Normalize's default loudness, in LUFS: what podcasts and most streaming services aim for.
LOUDNESS = -16.0
# Blender's default frame rate.
FRAME_RATE = 24.0
# Pictures Images to Video takes from a folder, and Extract Frames' kinds of file.
PICTURES = {"png", "jpg", "jpeg", "webp", "bmp", "tif", "tiff", "tga", "exr", "dpx"}
FRAME_FORMATS = [("png", "PNG"), ("jpg", "JPEG"), ("webp", "WebP")]
FRAME_MODES = [("one", "One Frame"), ("every", "Every Nth Frame"), ("rate", "At a Rate")]


def source(base: Path, path: str | os.PathLike[str]) -> Path:
    """A media file's path (relative to `base`, the files folder), an error when there's no
    file there."""
    try:
        found = files.resolve(base, path)
    except ValueError as e:
        raise Invalid(str(e)) from e
    if found.is_file():
        return found
    if found.is_dir():
        raise Invalid("{found} is a folder, not a media file", found=found)
    message = f"there's no file {str(found)!r}"
    parts = [p.strip(" \"'") for p in str(path).strip().strip("[]").split(",")]
    if len(parts) > 1 and all(p and _is_file(base, p) for p in parts):
        # A model that writes the Media to join as text rather than a list.
        message += f": to join Media end to end, give a list of them, {json.dumps(parts)}"
    raise Invalid(message)


def _is_file(base: Path, path: str) -> bool:
    with contextlib.suppress(ValueError):
        return files.resolve(base, path).is_file()
    return False


def _unwrapped(value: Any) -> Any:
    """Media as a model may write it: as JSON text, or wrapped as the tool result that gave it,
    {"Media": …}."""
    if isinstance(value, str) and value.strip()[:1] in ("{", "["):
        with contextlib.suppress(ValueError):
            value = json.loads(value)
    if isinstance(value, dict) and value.keys() == {"Media"}:
        value = value["Media"]
    return value


def recipe(value: Any, base: Path) -> dict[str, Any]:
    """A Media value made sound: a path (relative to `base`, the files folder) as a recipe with
    no steps, and a recipe's files and steps checked, since a model can write one, as an object
    or as JSON text, or wrapped as the tool result that gave it, {"Media": …}; a list of Media
    is them joined end to end, so a model can join Media without Concatenate, whose multi-input
    socket keeps it from being a tool. A recipe starts from a file (`source`), a sequence of
    pictures (`images`, `frame_rate`), recipes joined end to end (`concat`), a sequence or
    sound made (`generate`), and Mix Audio's
    and Replace Audio's steps hold the recipe their sound comes from; those inside are checked
    the same way, with a stack rather than recursion, however deep."""
    out: dict[str, Any] = {}
    todo: list[tuple[Any, Any, Any]] = [(value, out, "media")]
    while todo:
        given, into, key = todo.pop()
        into[key], inside = _recipe(_unwrapped(given), base)
        todo += inside
    return out["media"]


def _recipe(value: Any, base: Path) -> tuple[dict[str, Any], list[tuple[Any, Any, Any]]]:
    """One recipe checked, and the recipes inside it still to check, with where each goes."""
    if isinstance(value, str | os.PathLike):
        if not str(value).strip():
            raise Invalid("Media is empty: link Load Media, or give a media file's path")
        if str(value).strip() == "Media" and not (base / "Media").exists():
            # A model that names the output it means rather than giving its value.
            raise Invalid(
                "'Media' is the output's name: give its value, the media:<id> reference the "
                "tool gave, as it is"
            )
        return {"source": str(source(base, value)), "steps": []}, []
    if isinstance(value, list):
        value = {"concat": value}
    if not isinstance(value, dict) or not (
        isinstance(value.get("source"), str)
        or "images" in value
        or "concat" in value
        or "sequence" in value
        or "generate" in value
    ):
        raise Invalid("Media is a media file's path, or Load Media's Media")
    _unknown(value, RECIPE, "Media")
    steps = value.get("steps") or []
    if not isinstance(steps, list):
        raise Invalid("Media's steps are a list")
    out: dict[str, Any] = {}
    inside: list[tuple[Any, Any, Any]] = []
    if "concat" in value:
        parts = value["concat"]
        if not isinstance(parts, list) or not parts:
            raise Invalid("Concatenate's parts are a list of Media, one at least")
        out["concat"] = [None] * len(parts)
        inside += [(part, out["concat"], i) for i, part in enumerate(parts)]
    elif "sequence" in value:
        from .sequences import checked

        out["sequence"] = checked(value["sequence"], base)
    elif "generate" in value:
        out["generate"] = generators.checked(value["generate"])
    elif "images" in value:
        out["images"] = pictures(value["images"], base)
        out["frame_rate"] = frame_rate(value.get("frame_rate", FRAME_RATE))
    else:
        out["source"] = str(source(base, value["source"]))
    out["steps"] = [_step(s) for s in steps]
    inside += [(s["media"], s, "media") for s in out["steps"] if "media" in s]
    return out, inside


def pictures(paths: Any, base: Path) -> list[str]:
    """Images to Video's pictures: each a file there with a picture's extension."""
    if isinstance(paths, str | os.PathLike):
        paths = [paths]
    if not isinstance(paths, list) or not paths:
        raise Invalid("Images to Video needs pictures: a list of their paths, or a folder of them")
    found = []
    for path in paths:
        if not isinstance(path, str | os.PathLike) or not str(path).strip():
            raise Invalid("each of the pictures is a file's path")
        file = source(base, path)
        if files.extension(file.name).lower() not in PICTURES:
            kinds = ", ".join(f".{e}" for e in sorted(PICTURES))
            raise Invalid(
                "{name} isn't a picture Images to Video takes: {kinds}", name=file.name, kinds=kinds
            )
        if "\n" in str(file) or "\r" in str(file):
            raise Invalid(
                "{file} can't be in a sequence: its name has a line break", file=repr(str(file))
            )
        found.append(str(file))
    return found


def _natural(name: str) -> list[Any]:
    """A name's sort key with its numbers as numbers, so frame2 comes before frame10."""
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", name)]


def folder_pictures(folder: Path) -> list[str]:
    """The pictures in a folder, by name, numbers as numbers."""
    if not folder.is_dir():
        raise Invalid("there's no folder {folder}", folder=repr(str(folder)))
    found = [
        p for p in folder.iterdir() if p.is_file() and files.extension(p.name).lower() in PICTURES
    ]
    if not found:
        raise Invalid("{folder} has no pictures", folder=folder)
    return [str(p) for p in sorted(found, key=lambda p: _natural(p.name))]


def frame_rate(value: Any) -> float:
    rate = float(number(value))
    if not 0 < rate <= 1000:
        raise Invalid(
            "Frame Rate is frames a second, more than 0 and at most 1000, not {rate}",
            rate=f"{rate:g}",
        )
    return rate


# What each step takes besides its op. Anything else is refused rather than left out, so a
# step a model retyped wrongly (`{"op": "fade", "fade": {"out": 0.5}}`) fails, saying what it
# takes, instead of doing nothing.
FIELDS: dict[str, tuple[str, ...]] = {
    "trim": ("start", "end"),
    "scale": ("width", "height"),
    "crop": ("x", "y", "width", "height"),
    "rotate": ("angle",),
    "flip": ("axis",),
    "speed": ("factor",),
    "volume": ("volume",),
    "normalize": ("loudness",),
    "fade": ("in", "out"),
    "mute": (),
    "filter": ("video", "audio"),
    "mix_audio": ("media", "start", "volume"),
    "replace_audio": ("media", "start"),
    **effects.FIELDS,
}
# What a recipe holds (docs/nodes/media/README.md).
RECIPE = ("source", "images", "frame_rate", "concat", "sequence", "generate", "steps")


def _unknown(given: dict[str, Any], known: tuple[str, ...], what: str) -> None:
    extra = [k for k in given if k not in known]
    if extra:
        takes = ", ".join(known) if known else "nothing else"
        raise Invalid(
            "{what} has {extra}, which it doesn't take: it takes {takes}. Give Media as the tool "
            "gave it",
            what=what,
            extra=", ".join(map(repr, extra)),
            takes=takes,
        )


def _step(step: Any) -> dict[str, Any]:
    if not isinstance(step, dict):
        raise Invalid("each of Media's steps is an object with an op")
    op = step.get("op")
    if op in FIELDS:
        _unknown({k: v for k, v in step.items() if k != "op"}, FIELDS[op], f"Media's {op} step")
    num = lambda k, d=0.0: float(number(step.get(k, d)))  # noqa: E731
    whole = lambda k: int(number(step.get(k, 0), int))  # noqa: E731
    if op in effects.OPS:
        return effects.checked(step)
    if op == "trim":
        end = step.get("end")
        return {"op": "trim", "start": num("start"), "end": None if end is None else num("end")}
    if op == "scale":
        width, height = whole("width"), whole("height")
        if max(width, height) > MOST_PIXELS:
            # Past every encoder's largest picture, which FFmpeg only finds as it encodes.
            raise Invalid(
                "Scale's width and height are at most {most} pixels, not {width} by {height}",
                most=MOST_PIXELS,
                width=width,
                height=height,
            )
        return {"op": "scale", "width": width, "height": height}
    if op == "crop":
        return {"op": "crop", **{k: whole(k) for k in ("x", "y", "width", "height")}}
    if op == "rotate":
        return {"op": "rotate", "angle": num("angle")}
    if op == "flip":
        axis = step.get("axis", "x")
        if axis not in dict(FLIP_AXES):
            raise Invalid("Flip's axis is x, y or xy, not {axis}", axis=repr(axis))
        return {"op": "flip", "axis": axis}
    if op == "speed":
        factor = num("factor", 1.0)
        if not 0 < factor <= 100:
            raise Invalid(
                "Speed's Factor is more than 0 and at most 100, not {factor}", factor=f"{factor:g}"
            )
        return {"op": "speed", "factor": factor}
    if op == "volume":
        volume = num("volume", 1.0)
        if volume < 0:
            raise Invalid("Volume is 0 (silent) or more, not {volume}", volume=f"{volume:g}")
        return {"op": "volume", "volume": volume}
    if op == "normalize":
        loudness = num("loudness", LOUDNESS)
        if not -70 <= loudness <= -5:
            raise Invalid(
                "Loudness is from -70 to -5 LUFS, not {loudness}", loudness=f"{loudness:g}"
            )
        return {"op": "normalize", "loudness": loudness}
    if op == "fade":
        fade_in, fade_out = num("in"), num("out")
        if fade_in < 0 or fade_out < 0:
            raise Invalid("Fade In and Fade Out are seconds, 0 or more")
        return {"op": "fade", "in": fade_in, "out": fade_out}
    if op == "mute":
        return {"op": "mute"}
    if op == "filter":
        chains = {k: step.get(k) or "" for k in ("video", "audio")}
        for k, text in chains.items():
            if not isinstance(text, str):
                raise Invalid("Filter's {name} is FFmpeg's filters as text", name=k.title())
            user_filters.check_chain(text, k.title())
        return {"op": "filter", **{k: text.strip() for k, text in chains.items()}}
    if op in ("mix_audio", "replace_audio"):
        name = "Mix Audio" if op == "mix_audio" else "Replace Audio"
        if step.get("media") is None:
            raise Invalid("{name}'s step needs the Media its sound comes from", name=name)
        start = num("start")
        if start < 0:
            raise Invalid("{name}'s Start is seconds from the start, 0 or more", name=name)
        out = {"op": op, "media": step["media"], "start": start}
        if op == "mix_audio":
            volume = num("volume", 1.0)
            if volume < 0:
                raise Invalid("Volume is 0 (silent) or more, not {volume}", volume=f"{volume:g}")
            out["volume"] = volume
        return out
    raise Invalid("{op} isn't a step Media has: {steps}", op=repr(op), steps=STEPS)


def with_step(media: dict[str, Any], step: dict[str, Any]) -> dict[str, Any]:
    return {**media, "steps": [*media["steps"], _step(step)]}


def trim(start: float, end: float) -> dict[str, Any]:
    """Trim's step: from `start` to `end` seconds of what comes in, 0 being to its end."""
    if start < 0 or end < 0:
        raise Invalid("Start and End are seconds from the start, 0 or more")
    if end and end <= start:
        raise Invalid(
            "End ({end} s) is before Start ({start} s): give a later one, or 0",
            end=f"{end:g}",
            start=f"{start:g}",
        )
    return {"op": "trim", "start": start, "end": end or None}


def concatenate(parts: list[dict[str, Any]]) -> dict[str, Any]:
    """Recipes end to end, as one; a part that's itself only parts joined adds its parts."""
    if not parts:
        raise Invalid("Concatenate needs Media linked: the parts, in order")
    joined: list[dict[str, Any]] = []
    for part in parts:
        if "concat" in part and not part["steps"]:
            joined += part["concat"]
        else:
            joined.append(part)
    return {"concat": joined, "steps": []}


def leaves(media: dict[str, Any]) -> list[str]:
    """The files a recipe reads that FFprobe tells about, in order: each source, each
    picture sequence's first picture, and each file a sequence's strips show."""
    found: list[str] = []
    todo = [media]
    while todo:
        r = todo.pop()
        if "source" in r:
            found.append(r["source"])
        elif "images" in r:
            found.append(r["images"][0])
        elif "sequence" in r:
            found += [s["source"] for s in r["sequence"]["strips"] if "source" in s]
        todo += reversed([s["media"] for s in r["steps"] if "media" in s])
        todo += reversed(r.get("concat") or [])
    return list(dict.fromkeys(found))


def files_read(media: dict[str, Any]) -> list[str]:
    """Every file a recipe reads, in order: `leaves`, and each picture of a sequence of them,
    not only its first, so none is read that `_keep_out` hasn't seen."""
    found = leaves(media)
    todo = [media]
    while todo:
        r = todo.pop()
        found += r.get("images") or []
        todo += [s["media"] for s in r["steps"] if "media" in s]
        todo += r.get("concat") or []
    return list(dict.fromkeys(found))


def title(media: dict[str, Any]) -> str:
    """What a recipe is called in messages: a sequence's file's name, its first file's name,
    the sound it makes, or a sequence of colour strips'."""
    named = (media.get("sequence") or {}).get("name")
    if named:
        return str(named)
    found = leaves(media)
    if found:
        return Path(found[0]).name
    return generators.title(media["generate"]) if "generate" in media else "the sequence"
