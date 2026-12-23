"""A conditioning's file as the engine reads and writes it
(docs/ai/models/controlnets.md#controlnets): a safetensors file the worker wrote (`tensors.py`), its
metadata naming the text encoder that made it (`encoder`) and the ControlNets applied to it
(`controlnets`, JSON). Apply ControlNet adds one without the worker: the file's tensors are kept as
they are and the picture's file is added as one more, a tensor of its bytes (`hint.<n>`), which the
worker opens when Sample runs. Wan VACE to Video adds what the worker made of its control frames as
one more (`vace`), its Strength in the metadata (docs/ai/models/video.md#wan-vace). What the safety
check made of its prompt is in the metadata too (`checked`), carried through both, but what Sample
believes is the engine's own record of it (`Record`), by the file's contents
(docs/architecture/safeguards/image-safety-check.md#where-its-made)."""

from __future__ import annotations

import json
import struct
from collections import OrderedDict
from pathlib import Path
from typing import Any

from .references import content_id

CHECKED, PASSED, REFUSED = "checked", "passed", "refused"
# The most conditionings the record keeps, the one made longest ago forgotten first.
RECORD_KEPT = 10_000


class Record:
    """What the safety check made of each conditioning the engine made, by its file's content
    id, in the engine's memory only: a file written by anything else, or changed after, isn't
    in it, whatever its metadata says. Forgotten when the engine stops, as the cache is."""

    def __init__(self) -> None:
        self.kept: OrderedDict[str, str] = OrderedDict()

    def keep(self, made: str, verdict: str) -> None:
        self.kept[made] = verdict
        self.kept.move_to_end(made)
        while len(self.kept) > RECORD_KEPT:
            self.kept.popitem(last=False)

    def of(self, data: bytes) -> str:
        """The check's verdict on a conditioning's file: `PASSED`, `REFUSED`, or empty for one
        the engine didn't make."""
        return self.kept.get(content_id(data), "")

    def carry(self, source: bytes, made: str) -> None:
        """A conditioning made from another's file (a ControlNet or VACE's frames added) has its
        verdict, or none."""
        if verdict := self.of(source):
            self.keep(made, verdict)


class NotConditioning(ValueError):
    """A file that isn't a conditioning's."""


def _split(data: bytes) -> tuple[dict[str, Any], bytes]:
    """A safetensors file's header and its tensors' bytes."""
    try:
        (n,) = struct.unpack("<Q", data[:8])
        header = json.loads(data[8 : 8 + n])
    except (struct.error, ValueError) as e:
        raise NotConditioning("its header can't be read") from e
    if not isinstance(header, dict) or "conditioning" not in header:
        raise NotConditioning("it has no conditioning")
    end = max(int(t["data_offsets"][1]) for k, t in header.items() if k != "__metadata__")
    return header, data[8 + n : 8 + n + end]


def head(path: Path) -> bytes:
    """A conditioning's file up to the end of its header, which `described` and `vace` read
    without its tensors (Wan VACE's may be a hundred megabytes)."""
    with path.open("rb") as f:
        start = f.read(8)
        n = struct.unpack("<Q", start)[0] if len(start) == 8 else 0
        return start + f.read(n)


def described(data: bytes) -> tuple[str, list[dict[str, Any]]]:
    """The text encoder a conditioning is from, and the ControlNets applied to it, each `{file,
    family, strength, start, end, hint}`."""
    meta = _split(data)[0].get("__metadata__") or {}
    return str(meta.get("encoder") or ""), list(json.loads(meta.get("controlnets") or "[]"))


def vace(data: bytes) -> dict[str, Any] | None:
    """The Wan VACE control frames a conditioning carries, `{strength, tensor}`; None for none."""
    meta = _split(data)[0].get("__metadata__") or {}
    return json.loads(meta["vace"]) if meta.get("vace") else None


def checked(data: bytes) -> str:
    """What the safety check made of a conditioning's prompt: `PASSED`, `REFUSED`, or empty for
    one it never saw."""
    meta = _split(data)[0].get("__metadata__") or {}
    return str(meta.get(CHECKED) or "")


def with_checked(data: bytes, verdict: str) -> bytes:
    """Conditioning `data` with what the safety check made of its prompt."""
    header, body = _split(data)
    meta = {**(header.pop("__metadata__", None) or {}), CHECKED: verdict}
    return _written(meta, header, body)


def with_control(data: bytes, control: dict[str, Any], picture: bytes) -> bytes:
    """Conditioning `data` with ControlNet `control` applied after any it has, its picture the
    file `picture`."""
    header, body = _split(data)
    meta = dict(header.pop("__metadata__", None) or {})
    controls = json.loads(meta.get("controlnets") or "[]")
    hint = f"hint.{len(controls)}"
    meta["controlnets"] = json.dumps([*controls, {**control, "hint": hint}])
    return _joined(meta, header, body, hint, "U8", [len(picture)], picture)


def with_vace(data: bytes, strength: float, context: bytes) -> bytes:
    """Conditioning `data` carrying Wan VACE's control frames at `strength`: `context` is the
    worker's file of what VACE's blocks see of them, its tensor `context`, kept as `vace`."""
    header, body = _split(data)
    meta = dict(header.pop("__metadata__", None) or {})
    (n,) = struct.unpack("<Q", context[:8])
    found = json.loads(context[8 : 8 + n])["context"]
    start, end = (8 + n + int(o) for o in found["data_offsets"])
    meta["vace"] = json.dumps({"strength": float(strength), "tensor": "vace"})
    return _joined(meta, header, body, "vace", found["dtype"], found["shape"], context[start:end])


def _joined(
    meta: dict[str, str],
    header: dict[str, Any],
    body: bytes,
    name: str,
    dtype: str,
    shape: list[int],
    tensor: bytes,
) -> bytes:
    """A safetensors file of `header`'s tensors (their bytes `body`) and one more, `name`, of
    `tensor`'s bytes, with metadata `meta`."""
    at = len(body)
    header[name] = {"dtype": dtype, "shape": shape, "data_offsets": [at, at + len(tensor)]}
    return _written(meta, header, body + tensor)


def _written(meta: dict[str, str], header: dict[str, Any], body: bytes) -> bytes:
    """A safetensors file of `header`'s tensors, their bytes `body`, with metadata `meta`."""
    text = json.dumps({"__metadata__": meta, **header}).encode()
    # The tensors' bytes start on a multiple of 8, as safetensors writes them.
    text += b" " * (-len(text) % 8)
    return struct.pack("<Q", len(text)) + text + body
