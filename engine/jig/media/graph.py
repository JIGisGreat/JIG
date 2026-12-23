"""A recipe as FFmpeg's inputs and one filter graph (docs/nodes/media/README.md): a file each,
the trims before what changes timing as each one's seek, and the other steps as filters."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import effects, generators
from .filters import _fit, _picture, _window, atempo
from .reading import Invalid, MediaError, input_path
from .recipes import TIMELESS
from .sequence_graph import compile_sequence


@dataclass
class Stream:
    """A video or sound stream on its way through FFmpeg's filter graph: an input's stream
    (`0:V:0`) or a filter's output (`[v3]`), and the filters still to add to it."""

    label: str
    filters: list[str] = field(default_factory=list)

    @property
    def untouched(self) -> bool:
        """An input's stream as it is, which Copy can keep."""
        return not self.filters and not self.label.startswith("[")


@dataclass
class Part:
    """A recipe compiled: its streams, and what's known of them for the steps after."""

    video: Stream | None
    audio: Stream | None
    duration: float  # seconds; 0 when it isn't known
    name: str  # its first file's, for messages
    width: int = 0
    height: int = 0
    rate: float = 0.0
    pixels: str = ""
    sample_rate: int = 0


class Graph:
    """A recipe as FFmpeg's inputs and one filter graph. Each file read is an input of its own,
    with the trims before anything that changes timing as its seek; the other steps are filters,
    added to a stream until a filter that joins streams (concat, amix) needs it by name. Only
    the streams wanted are made, since FFmpeg refuses a filter's output that goes nowhere."""

    def __init__(self, infos: Mapping[str, dict[str, Any]], video: bool, audio: bool):
        self.infos = infos
        self.video = video
        self.audio = audio
        self.inputs: list[list[str]] = []
        self.chains: list[str] = []
        self.sequences: list[tuple[int, list[str], float]] = []  # input, pictures, frame rate
        self.count = 0

    def label(self, kind: str) -> str:
        self.count += 1
        return f"[{kind}{self.count}]"

    def flush(self, stream: Stream, kind: str) -> str:
        """A stream's name in the graph, its filters added."""
        named = stream.label if stream.label.startswith("[") else f"[{stream.label}]"
        if not stream.filters:
            return named
        out = self.label(kind)
        self.chains.append(f"{named}{','.join(stream.filters)}{out}")
        stream.label, stream.filters = out, []
        return out

    def made(self, spec: str, kind: str) -> str:
        """A stream FFmpeg makes (black, silence), by name."""
        out = self.label(kind)
        self.chains.append(f"{spec}{out}")
        return out

    def compile(self, media: dict[str, Any]) -> Part:
        # Every recipe after those inside it, with a stack, however deep. Only sound is wanted
        # from the Media a sound comes from, so its video isn't made to go nowhere.
        order, todo = [], [(media, self.video)]
        while todo:
            r, video = todo.pop()
            order.append((r, video))
            todo += [(p, video) for p in r.get("concat") or []]
            todo += [(s["media"], False) for s in r["steps"] if "media" in s]
        parts: dict[int, Part] = {}
        for r, video in reversed(order):
            part, steps = self._start(r, parts, video)
            for s in steps:
                self._apply(part, s, parts)
            parts[id(r)] = part
        return parts[id(media)]

    def _start(
        self, r: dict[str, Any], parts: dict[int, Part], wanted: bool
    ) -> tuple[Part, list[dict[str, Any]]]:
        """What a recipe starts from, and the steps left to take."""
        if "concat" in r:
            return self._concat([parts[id(p)] for p in r["concat"]]), r["steps"]
        if "sequence" in r:
            return compile_sequence(self, r["sequence"], wanted), r["steps"]
        if "generate" in r:
            g = r["generate"]
            sound = Stream(self.made(generators.source(g), "a")) if self.audio else None
            part = Part(None, sound, g["duration"], generators.title(g))
            part.sample_rate = generators.RATE
            return part, r["steps"]
        n = len(self.inputs)
        if "images" in r:
            pics, rate = r["images"], r["frame_rate"]
            info = self.infos[pics[0]]
            w, h = info["width"], info["height"]
            # Every picture fitted to the first's size, each a frame; -reinit_filter 0 keeps
            # the graph as it is when one differs, which would otherwise lose frames.
            self.inputs.append(["-reinit_filter", "0", "-f", "concat", "-safe", "0", "-i", ""])
            self.sequences.append((n, pics, rate))
            filters = [*(_fit(w, h) if w and h else []), "setsar=1", f"fps={rate:g}"]
            filters.append(f"trim=end_frame={len(pics)}")
            video = Stream(f"{n}:v:0", filters) if wanted else None
            part = Part(video, None, len(pics) / rate, Path(pics[0]).name, w, h, rate)
            part.pixels = info["pixel_format"]
            return part, r["steps"]
        path = Path(r["source"])
        info = self.infos[r["source"]]
        steps = r["steps"]
        # The trims before anything but Speed changes timing, in the source's time (Speed only
        # scales it), as the input's seek.
        k, scale, cuts = 0, 1.0, []
        while k < len(steps) and steps[k]["op"] in TIMELESS | {"trim", "speed"}:
            s = steps[k]
            if s["op"] == "speed":
                scale *= s["factor"]
            elif s["op"] == "trim":
                end = None if s["end"] is None else s["end"] * scale
                cuts.append({"op": "trim", "start": s["start"] * scale, "end": end})
            k += 1
        start, end = _window(cuts)
        duration = (wanted and info.get("video_duration")) or info["duration"]
        if duration and start >= duration:
            raise Invalid(
                "Trim starts at {start} s, after the end of {name} ({duration} s)",
                start=f"{start:g}",
                name=path.name,
                duration=f"{duration:g}",
            )
        stop = duration if end is None else min(end, duration) if duration else end
        seek = ["-ss", f"{start:.6f}"] if start else []
        if end is not None:
            seek += ["-t", f"{max(0.0, end - start):.6f}"]
        self.inputs.append([*seek, "-i", input_path(path)])
        part = Part(
            Stream(f"{n}:V:0") if wanted and info["video_codec"] else None,
            Stream(f"{n}:a:0") if self.audio and info["audio_codec"] else None,
            max(0.0, stop - start),
            path.name,
            info["width"],
            info["height"],
            info["frame_rate"],
            info["pixel_format"],
            info["sample_rate"],
        )
        return part, [s for s in steps[:k] if s["op"] != "trim"] + steps[k:]

    def _length(self, part: Part, what: str) -> float:
        if not part.duration:
            raise Invalid(
                "{name} has no {what} and how long it is isn't known, so it can't be concatenated "
                "with Media that has",
                name=part.name,
                what=what,
            )
        return part.duration

    def _concat(self, parts: list[Part]) -> Part:
        """Parts end to end: each fitted to the first video's size and frame rate, black for a
        part with no video and silence for one with no sound."""
        if len(parts) == 1:
            return parts[0]
        first = next((p for p in parts if p.video), None)
        heard = next((p for p in parts if p.audio), None)
        known = all(p.duration for p in parts)
        total = sum(p.duration for p in parts) if known else 0.0
        if not first and not heard:  # nothing wanted of it
            return Part(None, None, total, parts[0].name)
        w, h = (first.width, first.height) if first else (0, 0)
        rate = (first.rate if first else 0) or 25.0
        sample_rate = (heard.sample_rate if heard else 0) or 48000
        joined: list[str] = []
        for p in parts:
            if first:
                if p.video:
                    if w and h and (p.width, p.height) != (w, h):
                        p.video.filters += _fit(w, h)
                    p.video.filters.append("setsar=1")
                    if p.rate != rate:
                        p.video.filters.append(f"fps={rate:g}")
                    joined.append(self.flush(p.video, "v"))
                else:
                    length = self._length(p, "video")
                    spec = f"color=black:size={w}x{h}:rate={rate:g}:duration={length:.6f}"
                    joined.append(self.made(spec, "v"))
            if heard:
                if p.audio:
                    if first and p.duration:
                        # As long as the part's video, so the next part's starts on time.
                        p.audio.filters += ["apad", f"atrim=duration={p.duration:.6f}"]
                    joined.append(self.flush(p.audio, "a"))
                else:
                    length = self._length(p, "sound")
                    spec = f"anullsrc=channel_layout=stereo:sample_rate={sample_rate}"
                    joined.append(self.made(f"{spec},atrim=duration={length:.6f}", "a"))
        video = self.label("v") if first else ""
        audio = self.label("a") if heard else ""
        self.chains.append(
            f"{''.join(joined)}concat=n={len(parts)}:v={int(bool(first))}:a={int(bool(heard))}"
            f"{video}{audio}"
        )
        return Part(
            Stream(video) if video else None,
            Stream(audio) if audio else None,
            total,
            parts[0].name,
            w,
            h,
            rate,
            first.pixels if first else "",
            sample_rate,
        )

    def _apply(self, part: Part, s: dict[str, Any], parts: dict[int, Part]) -> None:
        op = s["op"]
        video, audio = part.video, part.audio
        if op in ("scale", "crop", "rotate", "flip"):
            if video:
                filters, part.width, part.height = _picture(s, part.width, part.height)
                video.filters += filters
        elif op == "trim":
            start, end, length = s["start"], s["end"], part.duration
            if length and start >= length:
                raise Invalid(
                    "Trim starts at {start} s, after the end of {name} there ({length} s)",
                    start=f"{start:g}",
                    name=part.name,
                    length=f"{length:g}",
                )
            window = f"start={start:.6f}" + ("" if end is None else f":end={end:.6f}")
            if video:
                video.filters += [f"trim={window}", "setpts=PTS-STARTPTS"]
            if audio:
                audio.filters += [f"atrim={window}", "asetpts=PTS-STARTPTS"]
            stop = length if end is None else min(end, length) if length else end
            part.duration = max(0.0, stop - start) if stop else 0.0
        elif op == "speed":
            factor = s["factor"]
            if video:
                # Back to its frame rate at once, so the steps after have fewer frames.
                video.filters.append(f"setpts=PTS/{factor:.6g}")
                if part.rate:
                    video.filters.append(f"fps={part.rate:g}")
            if audio:
                audio.filters += atempo(factor)
            part.duration /= factor
        elif op in ("volume", "mute"):
            if audio:
                audio.filters.append(f"volume={s['volume']:.6g}" if op == "volume" else "volume=0")
        elif op == "normalize":
            if audio:
                # EBU R128 in one pass, which works at 192 kHz: back to the rate it had.
                audio.filters += [
                    f"loudnorm=I={s['loudness']:g}:TP=-1.5:LRA=11",
                    f"aresample={part.sample_rate or 48000}",
                ]
        elif op == "fade":
            if audio and s["in"]:
                audio.filters.append(f"afade=t=in:st=0:d={s['in']:.6f}")
            if audio and s["out"]:
                if not part.duration:
                    raise Invalid(
                        "Fade Out needs to know where {name} ends: it isn't known", name=part.name
                    )
                start = max(0.0, part.duration - s["out"])
                audio.filters.append(f"afade=t=out:st={start:.6f}:d={s['out']:.6f}")
        elif op == "filter":
            if video and s["video"]:
                video.filters.append(s["video"])
            if audio and s["audio"]:
                audio.filters.append(s["audio"])
        elif op in effects.OPS:
            effects.apply(self, part, s, parts)
        elif op in ("mix_audio", "replace_audio"):
            other = parts[id(s["media"])]
            sound = other.audio
            if not sound:
                if op == "replace_audio":
                    part.audio = None
                return
            if op == "mix_audio" and s["volume"] != 1:
                sound.filters.append(f"volume={s['volume']:.6g}")
            if s["start"]:
                sound.filters.append(f"adelay={round(s['start'] * 1000)}:all=1")
            if op == "mix_audio" and audio:
                # The sound mixed in at its own level, for as long as the Media lasts.
                mixed = self.label("a")
                self.chains.append(
                    f"{self.flush(audio, 'a')}{self.flush(sound, 'a')}"
                    f"amix=inputs=2:duration=first:dropout_transition=0:normalize=0{mixed}"
                )
                part.audio = Stream(mixed)
                return
            # In place of the Media's own sound, or of none: as long as the Media, when that's
            # known, cut to it and, for a mix, made up to it with silence.
            if part.duration:
                pad = ["apad"] if op == "mix_audio" else []
                sound.filters += [*pad, f"atrim=end={part.duration:.6f}"]
            part.audio = sound
            part.sample_rate = other.sample_rate


def written(graph: Graph) -> tuple[list[str], list[Path]]:
    """A graph's inputs and filter graph as FFmpeg's arguments, writing the files it reads
    them from: each sequence's list of pictures (FFmpeg's concat demuxer, a picture a frame and
    the last given twice so it's shown), and a filter graph too long for a command line."""
    scratch: list[Path] = []

    def write(suffix: str, text: str) -> Path:
        fd, name = tempfile.mkstemp(prefix="jig-media.", suffix=suffix)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        scratch.append(Path(name))
        return Path(name)

    try:
        for n, pics, rate in graph.sequences:
            lines = ["ffconcat version 1.0"]
            for pic in [*pics, pics[-1]]:
                lines.append("file " + "'" + input_path(Path(pic)).replace("'", "'\\''") + "'")
                lines.append(f"duration {1 / rate:.9f}")
            graph.inputs[n][-1] = input_path(write(".ffconcat", "\n".join(lines[:-1]) + "\n"))
        args = [a for given in graph.inputs for a in given]
        text = ";".join(graph.chains)
        if len(text) > 30_000:
            args += ["-filter_complex_script", str(write(".ffgraph", text))]
        elif text:
            args += ["-filter_complex", text]
    except OSError as e:
        for path in scratch:
            path.unlink(missing_ok=True)
        raise MediaError("FFmpeg's lists couldn't be written: {error}", error=e) from e
    return args, scratch


def mapped(graph: Graph, stream: Stream, kind: str) -> list[str]:
    return ["-map", stream.label if stream.untouched else graph.flush(stream, kind)]
