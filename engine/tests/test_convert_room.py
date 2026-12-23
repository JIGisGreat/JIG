"""Room to convert (docs/ai/models/converting.md#room-to-convert): Convert Model and Download and
Convert refused before anything runs or downloads when the models' folder hasn't room for what
converting writes, as a download is, with the converter's stand-ins of `test_converting.py`."""

from __future__ import annotations

import asyncio
import json
import math
import shutil
import struct

import pytest
from helpers import make_ops
from test_convert_downloads import REPO, a_repo, downloaded, files
from test_converting import installed, model_folder

from jig.operations import Unavailable
from jig.operations.converting import room, sixteen_bit, weights
from jig.runtimes import converting, downloads

WEIGHTS = 1000  # the model folder's safetensors, in bytes


def free(monkeypatch, n: int) -> None:
    """Every disk said to have `n` bytes free."""
    real = shutil.disk_usage
    monkeypatch.setattr(downloads.shutil, "disk_usage", lambda p: real(p)._replace(free=n))


def a_model(tmp_path):
    installed(tmp_path)
    folder = model_folder(tmp_path)
    (folder / "model.safetensors").write_bytes(b"{}" + b"\0" * (WEIGHTS - 2))
    return folder


def test_room_is_what_converting_writes_at_once():
    q = converting.QUANTIZATIONS
    # Its BF16 file beside the quantized one; the converter's own types one file.
    assert room(q["Q4_K_M"], 100) == room(q["Q8_0"], 100) == 200
    assert room(q["BF16"], 100) == room(q["F16"], 100) == 100
    assert room(q["F32"], 100) == 200
    # An adapter's Q8_0 is the converter's own.
    assert room(q["Q8_0"], 100, adapter=True) == 100


def test_convert_model_without_room_isnt_begun(tmp_path, monkeypatch):
    folder = a_model(tmp_path)
    ops = make_ops(tmp_path)
    free(monkeypatch, 2 * WEIGHTS - 1)
    with pytest.raises(Unavailable, match="Converting Qwen3-0.6B-Q4_K_M needs about"):
        asyncio.run(ops.convert_model("Qwen3-0.6B"))
    assert not (folder / "outtype").exists()  # the converter never ran
    assert not any((tmp_path / "data/models/llm").glob("*.gguf*"))
    # BF16 alone is one file, which fits.
    got = asyncio.run(ops.convert_model("Qwen3-0.6B", "BF16"))
    assert got["name"] == "Qwen3-0.6B-BF16"


def test_convert_model_with_room_is_converted(tmp_path, monkeypatch):
    a_model(tmp_path)
    ops = make_ops(tmp_path)
    free(monkeypatch, 2 * WEIGHTS)
    got = asyncio.run(ops.convert_model("Qwen3-0.6B"))
    assert got["name"] == "Qwen3-0.6B-Q4_K_M"


def test_download_and_convert_counts_both_before_its_begun(tmp_path, monkeypatch):
    h = a_repo(monkeypatch, files())
    installed(tmp_path)
    ops = make_ops(tmp_path)
    c = asyncio.run(ops.browse_models(f"hf.co/{REPO}"))["convert"]
    shards = 1002 + 502
    # Room for the download alone, not its BF16 and Q8_0 files too.
    free(monkeypatch, c["size"] + 2 * shards - 1)
    with pytest.raises(Unavailable, match="Downloading and converting Qwen3-0.6B-Q8_0 needs"):
        asyncio.run(ops.pull_model(f"hf.co/{REPO}", "Q8_0"))
    assert not any(f.endswith(".safetensors") for f in downloaded(h))  # nor begun
    [failed] = asyncio.run(ops.local_models())["downloads"]
    assert "Downloading and converting" in failed["error"]
    free(monkeypatch, c["size"] + 2 * shards)
    got = asyncio.run(ops.pull_model(f"hf.co/{REPO}", "Q8_0"))
    assert got["name"] == "Qwen3-0.6B-Q8_0"


def a_safetensors(path, dtype: str, shape: list[int], width: int):
    """A small safetensors file of one tensor of `shape` in `dtype`, `width` bytes an element:
    a valid header, and its data."""
    n = math.prod(shape) * width
    header = json.dumps({"w": {"dtype": dtype, "shape": shape, "data_offsets": [0, n]}}).encode()
    path.write_bytes(struct.pack("<Q", len(header)) + header + b"\0" * n)
    return path


def test_room_is_measured_as_16_bit(tmp_path):
    q = converting.QUANTIZATIONS["Q4_K_M"]
    fp8 = a_safetensors(tmp_path / "fp8.safetensors", "F8_E4M3", [10, 10], 1)
    f32 = a_safetensors(tmp_path / "f32.safetensors", "F32", [10, 10], 4)
    bf16 = a_safetensors(tmp_path / "bf16.safetensors", "BF16", [10, 10], 2)
    assert sixteen_bit(fp8) == sixteen_bit(f32) == sixteen_bit(bf16) == 200
    # FP8's BF16 file is twice its bytes; F32's half of them.
    assert room(q, sixteen_bit(fp8)) > 2 * fp8.stat().st_size
    assert room(q, sixteen_bit(f32)) < 2 * f32.stat().st_size
    # A header that can't be read is counted by its bytes.
    broken = tmp_path / "broken.safetensors"
    broken.write_bytes(struct.pack("<Q", 1 << 40) + b"\0" * 50)
    assert sixteen_bit(broken) == 58
    unparsed = tmp_path / "unparsed.safetensors"
    unparsed.write_bytes(struct.pack("<Q", 4) + b"nope")
    assert sixteen_bit(unparsed) == 12


def test_only_the_weights_converted_are_counted(tmp_path):
    a = a_safetensors(tmp_path / "model-00001-of-00002.safetensors", "BF16", [100], 2)
    b = a_safetensors(tmp_path / "model-00002-of-00002.safetensors", "BF16", [100], 2)
    a_safetensors(tmp_path / "consolidated.safetensors", "BF16", [200], 2)
    assert weights(tmp_path) == [a, b]  # Mistral's copy left out
    index = {"weight_map": {"x": a.name}}
    (tmp_path / "model.safetensors.index.json").write_text(json.dumps(index))
    assert weights(tmp_path) == [a]  # only what the index names
    (tmp_path / "model.safetensors.index.json").write_text("not JSON")
    assert weights(tmp_path) == [a, b]
    # Mistral's copy alone is what's converted.
    alone = tmp_path / "alone"
    alone.mkdir()
    c = a_safetensors(alone / "consolidated.safetensors", "BF16", [10], 2)
    assert weights(alone) == [c]


def test_convert_model_beside_mistrals_copy_fits(tmp_path, monkeypatch):
    folder = a_model(tmp_path)
    (folder / "model.safetensors").unlink()
    shards = a_safetensors(folder / "model.safetensors", "BF16", [WEIGHTS // 2], 2)
    a_safetensors(folder / "consolidated.safetensors", "BF16", [WEIGHTS // 2], 2)
    ops = make_ops(tmp_path)
    # Room for the shards' conversion, not for the two copies'.
    free(monkeypatch, 2 * sixteen_bit(shards))
    got = asyncio.run(ops.convert_model("Qwen3-0.6B"))
    assert got["name"] == "Qwen3-0.6B-Q4_K_M"


NAME = "Qwen3-0.6B-Q4_K_M"
SHARDS = 1002 + 502  # the repository's two shards, which Q4_K_M needs twice
FIRST, SECOND = "model-00001-of-00002.safetensors", "model-00002-of-00002.safetensors"


def fetched(h, since: int) -> set[str]:
    """The files downloaded since `since` requests, but for what's read to offer it again."""
    return set(downloaded(h)[since:]) - {"config.json", "model.safetensors.index.json"}


def test_a_partial_download_counts_only_whats_left(tmp_path, monkeypatch):
    h = a_repo(monkeypatch, files())
    installed(tmp_path)
    ops = make_ops(tmp_path)
    size = asyncio.run(ops.browse_models(f"hf.co/{REPO}"))["convert"]["size"]
    free(monkeypatch, 0)  # refused, its note kept to go on with
    with pytest.raises(Unavailable):
        asyncio.run(ops.pull_model(f"hf.co/{REPO}"))
    # As a download stopped part way leaves it: one shard whole, the other's part begun.
    kept = tmp_path / f"data/models/llm/{NAME}.convert"
    kept.mkdir(parents=True, exist_ok=True)
    (kept / SECOND).write_bytes(files()[SECOND])
    (kept / f"{FIRST}{downloads.PART}").write_bytes(files()[FIRST][:600])
    left = size - 502 - 600
    before = len(downloaded(h))
    free(monkeypatch, left + 2 * SHARDS - 1)
    with pytest.raises(Unavailable, match=f"Downloading and converting {NAME} needs"):
        asyncio.run(ops.pull_model(f"hf.co/{REPO}"))
    assert not fetched(h, before)  # nothing more downloaded
    assert (kept / f"{FIRST}{downloads.PART}").stat().st_size == 600
    [failed] = asyncio.run(ops.local_models())["downloads"]
    assert "Downloading and converting" in failed["error"]
    free(monkeypatch, left + 2 * SHARDS)
    got = asyncio.run(ops.pull_model(f"hf.co/{REPO}"))
    assert got["name"] == NAME and not kept.exists()
    assert SECOND not in fetched(h, before)  # the whole one isn't downloaded again
    assert any(r.headers.get("range") == "bytes=600-" for r in h.seen[before:])


def a_failed_conversion(tmp_path, monkeypatch):
    """A download to convert all downloaded, its conversion failed, and the converter's
    failure since put right."""
    h = a_repo(monkeypatch, files(more={"fail.txt": b"ValueError: no"}))
    installed(tmp_path)
    ops = make_ops(tmp_path)
    with pytest.raises(Unavailable, match="converter failed"):
        asyncio.run(ops.pull_model(f"hf.co/{REPO}"))
    kept = tmp_path / f"data/models/llm/{NAME}.convert"
    # The stand-in reads an empty `fail` before `fail.txt`, which stays whole, as downloaded.
    (kept / "fail").write_text("")
    return h, ops, kept


def test_a_failed_conversion_gone_on_with_room_is_converted(tmp_path, monkeypatch):
    h, ops, kept = a_failed_conversion(tmp_path, monkeypatch)
    before = len(downloaded(h))
    # Nothing left to download: room for the conversion alone is enough.
    free(monkeypatch, 2 * SHARDS)
    got = asyncio.run(ops.pull_model(f"hf.co/{REPO}"))
    assert got["name"] == NAME and not kept.exists()
    assert not fetched(h, before)


def test_a_failed_conversion_gone_on_without_room_is_refused_by_converting(tmp_path, monkeypatch):
    h, ops, kept = a_failed_conversion(tmp_path, monkeypatch)
    before = len(downloaded(h))
    free(monkeypatch, 2 * SHARDS - 1)

    async def resume():
        ops.resume_model_download(NAME)
        await ops._downloaded(NAME, None)

    with pytest.raises(Unavailable, match=f"Converting {NAME} needs about"):
        asyncio.run(resume())
    assert not fetched(h, before) and kept.is_dir()
    assert not (kept / "outtype").exists()  # the converter never ran
    [failed] = asyncio.run(ops.local_models())["downloads"]
    assert failed["error"].startswith(f"Converting {NAME} needs about")
