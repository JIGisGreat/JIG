"""A sequence compiled into a recipe's filter graph (docs/nodes/sequences.md#as-media): each
video channel's strips end to end with clear gaps and cross-dissolves at their cuts, laid over
black from V1 up, and every audio channel's sound strips at their places and volumes, mixed."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from .reading import Invalid, input_path

if TYPE_CHECKING:
    from .graph import Graph, Part

# A sequence's size when it has no video or picture to take one from.
SIZE = (1920, 1080)
SAMPLE_RATE = 48000


def _window(seq: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The strips within the sequence's range, cut to it, and the cross-dissolves wholly
    inside it."""
    lo, hi = seq["start"], seq["end"]
    strips = []
    for s in seq["strips"]:
        start, end = max(s["start"], lo), min(s["start"] + s["length"], hi)
        if end > start:
            strips.append(
                {
                    **s,
                    "start": start,
                    "length": end - start,
                    "offset": s["offset"] + start - s["start"],
                }
            )
    inside = [
        t
        for t in seq["transitions"]
        if t["frame"] - t["before"] >= lo and t["frame"] + t["after"] <= hi
    ]
    return strips, inside


def _size(seq: dict[str, Any], strips: list[dict[str, Any]], infos: Any) -> tuple[int, int]:
    """The sequence's size, or else its lowest, earliest video's or picture's, made even."""
    w, h = seq["width"], seq["height"]
    if not (w and h):
        for s in sorted(strips, key=lambda s: (s["channel"], s["start"])):
            info = infos.get(s.get("source", ""), {})
            if s["kind"] in ("movie", "image") and info.get("width") and info.get("height"):
                w = w or info["width"] * (h / info["height"] if h else 1)
                h = h or info["height"] * (w / info["width"])
                break
        else:
            w, h = w or SIZE[0], h or SIZE[1]
    return max(2, round(w / 2) * 2), max(2, round(h / 2) * 2)


def compile_sequence(graph: Graph, seq: dict[str, Any], video: bool) -> Part:
    """A sequence as one stream of video and one of sound: each channel's strips end to end,
    with clear gaps between and cross-dissolves at their cuts, laid over black from the lowest
    channel up; and every sound strip at its place and volume, mixed at their own levels."""
    from .graph import Part, Stream

    rate = seq["frame_rate"]
    strips, transitions = _window(seq)
    duration = (seq["end"] - seq["start"]) / rate
    w, h = _size(seq, strips, graph.infos)
    into = {(t["audio"], t["channel"], t["frame"]): t for t in transitions}
    sounds = [s for s in strips if s["kind"] == "sound"]
    pictures = [s for s in strips if s["kind"] != "sound"]
    made = _Made(graph, seq["start"], rate, w, h)
    picture = None
    if video:
        picture = made.black(duration)
        for channel in sorted({s["channel"] for s in pictures}):
            layer = made.channel([s for s in pictures if s["channel"] == channel], into, seq["end"])
            out = graph.label("v")
            graph.chains.append(f"{picture}{layer}overlay=eof_action=pass:format=auto{out}")
            picture = out
    sound = None
    if graph.audio and sounds:
        heard = [made.sound(s, into) for s in sounds]
        sound = heard[0]
        if len(heard) > 1:
            sound = graph.label("a")
            graph.chains.append(
                f"{''.join(heard)}amix=inputs={len(heard)}:duration=longest:dropout_transition=0:"
                f"normalize=0{sound}"
            )
    return Part(
        Stream(picture) if picture else None,
        Stream(sound, [f"apad=whole_dur={duration:.6f}", f"atrim=duration={duration:.6f}"])
        if sound
        else None,
        duration,
        "sequence",
        w,
        h,
        rate,
        "yuv420p",
        SAMPLE_RATE,
    )


class _Made:
    """The streams a sequence is made of, added to a graph."""

    def __init__(self, graph: Graph, start: int, rate: float, w: int, h: int):
        self.graph, self.start, self.rate, self.w, self.h = graph, start, rate, w, h

    def secs(self, frames: float) -> str:
        return f"{frames / self.rate:.6f}"

    def black(self, duration: float) -> str:
        return self.graph.made(
            f"color=c=black:size={self.w}x{self.h}:rate={self.rate:g}:duration={duration:.6f}", "v"
        )

    def clear(self, frames: int) -> str:
        spec = f"color=c=black@0:size={self.w}x{self.h}:rate={self.rate:g}"
        return self.graph.made(f"{spec}:duration={self.secs(frames)},format=rgba", "v")

    def channel(self, strips: list[dict[str, Any]], into: dict[Any, Any], end: int) -> str:
        """A channel's pictures over its whole range: its runs of strips joined by
        cross-dissolves, clear between."""
        strips.sort(key=lambda s: s["start"])
        pieces, at, k = [], self.start, 0
        while k < len(strips):
            first = strips[k]
            if first["start"] > at:
                pieces.append(self.clear(first["start"] - at))
            # Each strip's part runs `lead` frames before it and `tail` after it, into its
            # cross-dissolves; a run's length so far, in frames, is where the next fade ends.
            run, length, lead = None, 0, 0
            while True:
                s = strips[k]
                t_out = into.get((s["kind"] == "sound", s["channel"], s["start"] + s["length"]))
                nxt = strips[k + 1] if k + 1 < len(strips) else None
                tail, following = 0, None
                if (
                    t_out is not None
                    and nxt is not None
                    and nxt["start"] == s["start"] + s["length"]
                ):
                    tail, following = t_out["after"], t_out["before"]
                part = self.picture(s, lead, tail)
                if run is None:
                    run, length = part, s["length"] + tail
                else:
                    t_in = into[(False, s["channel"], s["start"])]
                    fade = t_in["before"] + t_in["after"]
                    out = self.graph.label("v")
                    self.graph.chains.append(
                        f"{run}{part}xfade=transition=fade:duration={self.secs(fade)}:"
                        f"offset={self.secs(length - fade)}{out}"
                    )
                    run, length = out, length - fade + s["length"] + lead + tail
                k += 1
                at = s["start"] + s["length"]
                if following is None:
                    break
                lead = following
            pieces.append(run)
        if at < end:
            pieces.append(self.clear(end - at))
        if len(pieces) == 1:
            return pieces[0]
        out = self.graph.label("v")
        self.graph.chains.append(f"{''.join(pieces)}concat=n={len(pieces)}:v=1:a=0{out}")
        return out

    def picture(self, s: dict[str, Any], lead: int, tail: int) -> str:
        """A strip's frames, `lead` before it and `tail` after it as well for its
        cross-dissolves, fitted to the sequence's size with clear bars, as Blender's Scale to
        Fit; the file's first or last frame held where it hasn't enough."""
        frames = s["length"] + lead + tail
        dur = self.secs(frames)
        if s["kind"] == "colour":
            spec = f"color=c=0x{s['colour'][1:]}:size={self.w}x{self.h}:rate={self.rate:g}"
            return self.graph.made(f"{spec}:duration={dur},format=rgba", "v")
        n = len(self.graph.inputs)
        path = Path(s["source"])
        if s["kind"] == "image":
            self.graph.inputs.append(
                ["-loop", "1", "-framerate", f"{self.rate:g}", "-t", dur, "-i", input_path(path)]
            )
            hold = []
        else:
            if not self.graph.infos[s["source"]].get("video_codec"):
                raise Invalid("{name} has no video for a movie strip", name=path.name)
            first = s["offset"] - lead
            seek = ["-ss", self.secs(first)] if first > 0 else []
            self.graph.inputs.append([*seek, "-t", dur, "-i", input_path(path)])
            hold = (
                [f"tpad=start_mode=clone:start_duration={self.secs(-first)}"] if first < 0 else []
            )
            hold.append(f"tpad=stop_mode=clone:stop_duration={dur}")
        filters = [
            f"fps={self.rate:g}",
            f"scale={self.w}:{self.h}:force_original_aspect_ratio=decrease",
            "format=rgba",
            f"pad={self.w}:{self.h}:(ow-iw)/2:(oh-ih)/2:color=black@0",
            "setsar=1",
            *hold,
            f"trim=duration={dur}",
            "setpts=PTS-STARTPTS",
        ]
        out = self.graph.label("v")
        self.graph.chains.append(f"[{n}:V:0]{','.join(filters)}{out}")
        return out

    def sound(self, s: dict[str, Any], into: dict[Any, Any]) -> str:
        """A sound strip at its place: faded in and out over its cross-dissolves, which reach
        past its ends, and delayed to where it starts."""
        t_in = into.get((True, s["channel"], s["start"]))
        t_out = into.get((s["kind"] == "sound", s["channel"], s["start"] + s["length"]))
        lead = t_in["before"] if t_in else 0
        tail = t_out["after"] if t_out else 0
        path = Path(s["source"])
        if not self.graph.infos[s["source"]].get("audio_codec"):
            raise Invalid("{name} has no sound for a sound strip", name=path.name)
        frames = s["length"] + lead + tail
        first = s["offset"] - lead
        n = len(self.graph.inputs)
        seek = ["-ss", self.secs(first)] if first > 0 else []
        self.graph.inputs.append([*seek, "-t", self.secs(frames), "-i", input_path(path)])
        filters = [f"aformat=sample_rates={SAMPLE_RATE}:channel_layouts=stereo"]
        if first < 0:
            filters.append(f"adelay={round(-first / self.rate * 1000)}:all=1")
        filters += [f"apad=whole_dur={self.secs(frames)}", f"atrim=duration={self.secs(frames)}"]
        if s["volume"] != 1:
            filters.append(f"volume={s['volume']:.6g}")
        if t_in:
            fade = t_in["before"] + t_in["after"]
            filters.append(f"afade=t=in:st=0:d={self.secs(fade)}")
        if t_out:
            fade = t_out["before"] + t_out["after"]
            filters.append(f"afade=t=out:st={self.secs(frames - fade)}:d={self.secs(fade)}")
        at = s["start"] - lead - self.start
        if at > 0:
            filters.append(f"adelay={round(at / self.rate * 1000)}:all=1")
        out = self.graph.label("a")
        self.graph.chains.append(f"[{n}:a:0]{','.join(filters)}{out}")
        return out
