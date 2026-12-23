"""A PyTorch `.pth` file's tensors, named with their types and shapes as a safetensors header
names them (docs/ai/models/editing-images.md#upscaling), so an upscale model kept as one, as many
are, is told apart as a safetensors file is. A `.pth` is a zip holding a pickle of the state dict
beside each tensor's bytes; only the pickle is read, by an unpickler that knows the few names a
state dict's pickle uses and refuses any other, so nothing in the file runs, and the bytes aren't
read at all. A file of PyTorch's format before 1.6 (GFPGAN's and RetinaFace's are), not a zip, is a
few pickles one after another, the state dict's third, read as one in a zip is."""

from __future__ import annotations

import io
import pickle
import zipfile
from pathlib import Path
from typing import Any

from ...messages import Message, Said, msg

# The most of a pickle that's read: a line or so per tensor.
MAX_PICKLE = 64 * 1024 * 1024
# What the format before 1.6 starts with, as a pickle, and its protocol's version.
LEGACY_MAGIC = 0x1950A86A20F9469CFC6C
LEGACY_PROTOCOL = 1001
# Each storage's type as safetensors names it, and its bytes an element.
STORAGES = {
    "DoubleStorage": ("F64", 8),
    "FloatStorage": ("F32", 4),
    "HalfStorage": ("F16", 2),
    "BFloat16Storage": ("BF16", 2),
    "LongStorage": ("I64", 8),
    "IntStorage": ("I32", 4),
    "ShortStorage": ("I16", 2),
    "CharStorage": ("I8", 1),
    "ByteStorage": ("U8", 1),
    "BoolStorage": ("BOOL", 1),
}
# Where a state dict may be inside what was saved, and the names before its tensors' names that
# say nothing, as Spandrel unwraps them (its `canonicalize_state_dict`).
WRAPPERS = ("model_state_dict", "state_dict", "params_ema", "params-ema", "params", "model", "net")
PREFIXES = ("module.", "netG.")


class NotPth(Said, ValueError):
    """A file that isn't a `.pth` JIG reads, and `why`, which `of` says of a file by its name."""

    def __init__(self, why: str, **values: object):
        self.why = Message(why, **values)
        super().__init__(msg("It isn't a PyTorch file JIG reads: {why}"), why=self.why)

    def of(self, file: str) -> Message:
        return Message("{file} isn't a PyTorch file JIG reads: {why}", file=file, why=self.why)


class _Storage:
    def __init__(self, name: str):
        self.dtype, self.size = STORAGES[name]


class _Tensor(dict):
    """A tensor as a safetensors header describes it."""


def _tensor(storage: Any, offset: Any, size: Any, *rest: Any) -> _Tensor:
    if not isinstance(storage, _Storage) or not isinstance(size, tuple):
        raise pickle.UnpicklingError("a tensor that isn't one")
    n = 1
    for s in size:
        n *= int(s)
    return _Tensor(
        dtype=storage.dtype, shape=[int(s) for s in size], data_offsets=[0, n * storage.size]
    )


def _parameter(data: Any, *rest: Any) -> Any:
    return data


class _Ordered(dict):
    """An OrderedDict, as a state dict is, which keeps the attributes it's given (its
    `_metadata`)."""


def _ordered(*args: Any) -> dict:
    return _Ordered(*args)


class _Unpickler(pickle.Unpickler):
    def find_class(self, module: str, name: str) -> Any:
        if module == "collections" and name == "OrderedDict":
            return _ordered
        if module == "torch._utils" and name == "_rebuild_tensor_v2":
            return _tensor
        if module == "torch._utils" and name == "_rebuild_parameter":
            return _parameter
        if module == "torch" and name in STORAGES:
            return name
        raise pickle.UnpicklingError(f"{module}.{name}")

    def persistent_load(self, pid: Any) -> Any:
        if not (isinstance(pid, tuple) and len(pid) >= 2 and pid[0] == "storage"):
            raise pickle.UnpicklingError("storage")
        if not isinstance(pid[1], str) or pid[1] not in STORAGES:
            raise pickle.UnpicklingError("storage")
        return _Storage(pid[1])


def read_file(path: Path) -> dict[str, Any]:
    """A `.pth` file's tensors as a safetensors header names them (`{dtype, shape,
    data_offsets}` by name, `data_offsets` giving only the bytes each takes), its state dict
    found where Spandrel finds it; a NotPth when it can't be read so."""
    try:
        if not zipfile.is_zipfile(path):
            return _state_dict(_legacy(path))
        with zipfile.ZipFile(path) as z:
            pickles = [i for i in z.infolist() if i.filename.endswith("/data.pkl")]
            if len(pickles) != 1:
                raise NotPth("it has no state dict")
            if pickles[0].file_size > MAX_PICKLE:
                raise NotPth("its state dict is too long")
            with z.open(pickles[0]) as f:
                got = _Unpickler(f).load()
    except NotPth:
        raise
    except zipfile.BadZipFile as e:
        raise NotPth("it's a zip without a state dict") from e
    except (pickle.UnpicklingError, EOFError, ValueError, TypeError, AttributeError) as e:
        raise NotPth("it holds more than a model's weights") from e
    return _state_dict(got)


def _legacy(path: Path) -> Any:
    """What a file of the format before 1.6 saved: its magic number, its protocol's version and
    what it was saved on, then the pickle itself, each read by the same unpickler; a NotPth when
    it doesn't start so."""
    with path.open("rb") as f:
        data = io.BytesIO(f.read(MAX_PICKLE))
    try:
        magic, protocol = _Unpickler(data).load(), _Unpickler(data).load()
    except (pickle.UnpicklingError, EOFError, ValueError, TypeError, AttributeError) as e:
        raise NotPth("it isn't a zip or a pickle") from e
    if magic != LEGACY_MAGIC or protocol != LEGACY_PROTOCOL:
        raise NotPth("it isn't a zip or a pickle of PyTorch's")
    _Unpickler(data).load()
    return _Unpickler(data).load()


def _state_dict(got: Any) -> dict[str, Any]:
    if not isinstance(got, dict):
        raise NotPth("it holds no state dict")
    for key in WRAPPERS:
        if isinstance(got.get(key), dict):
            got = got[key]
            break
    if len(got) == 1 and isinstance(only := next(iter(got.values())), dict):
        got = only
    tensors = {str(k): v for k, v in got.items() if isinstance(v, _Tensor)}
    for prefix in PREFIXES:
        if tensors and all(k.startswith(prefix) for k in tensors):
            tensors = {k.removeprefix(prefix): v for k, v in tensors.items()}
    if not tensors:
        raise NotPth("it holds no tensors")
    return {k: dict(v) for k, v in tensors.items()}
