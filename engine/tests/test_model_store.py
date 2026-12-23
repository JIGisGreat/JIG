"""The model store (docs/ai/models/model-store.md): a repository's models listed with whether
each fits, downloads checked and continued, files added and uploaded, and models deleted. A hub
that answers Hugging Face's API is served through `web.TRANSPORT`."""

from __future__ import annotations

import asyncio
import contextlib
import errno
import hashlib
import json
import shutil
from pathlib import Path

import httpx2 as httpx
import pytest
from helpers import make_ops
from model_hub import PROJECTOR, REPO, Hub, a_hub
from test_model_sources import GB, QWEN, make_gguf
from test_operations import client, one

from jig import hardware, web
from jig.operations import Invalid, NotFound, Unavailable
from jig.runtimes import downloads, embedding

SPLIT = len(make_gguf(QWEN, 6000)) + 5000 + len(PROJECTOR)  # BF16's parts and its projector


def test_a_repository_lists_its_models_with_whether_each_fits(tmp_path, monkeypatch):
    h = a_hub(monkeypatch)
    ops = make_ops(tmp_path)
    got = asyncio.run(ops.browse_models("hf.co/unsloth/Qwen3-8B-GGUF"))
    assert got["source"] == "hf.co/unsloth/Qwen3-8B-GGUF"
    assert [(m["name"], m["quantization"]) for m in got["models"]] == [
        ("Qwen3-8B-Q4_K_M", "Q4_K_M"),
        ("Qwen3-8B-Q8_0", "Q8_0"),
        ("Qwen3-8B-BF16", "BF16"),
    ]
    split = got["models"][2]
    assert len(split["files"]) == 2 and split["size"] == SPLIT
    assert got["model"]["family"] == "qwen3" and got["model"]["kv_per_token"] == 36 * 8 * 512
    place = got["models"][0]["place"]
    assert place["where"] == "gpu" and place["context"] == 40960 and place["whole"]
    # One header read, of the smallest, not every file.
    assert sum("/resolve/" in str(r.url) for r in h.seen) == 1


def test_a_loaded_model_that_could_be_unloaded_doesnt_stop_another_fitting(tmp_path, monkeypatch):
    from jig.providers.demand import Demand

    a_hub(monkeypatch)
    monkeypatch.setattr(
        hardware, "gpus", lambda: [{"name": "GPU", "total": 24 * GB, "used": 24 * GB}]
    )

    async def held(self, value):
        return 24 * GB, 24 * GB

    monkeypatch.setattr(Demand, "held", held)
    ops = make_ops(tmp_path)
    place = asyncio.run(ops.browse_models(REPO))["models"][0]["place"]
    assert place["where"] == "gpu" and place["whole"] and not place["limited"]
    # The GPU full of other programs' memory: it fits with the GPU to itself, and says so.
    monkeypatch.setattr(Demand, "held", lambda self, value: asyncio.sleep(0, (0, 0)))
    place = asyncio.run(ops.browse_models(REPO))["models"][0]["place"]
    assert place["where"] == "partly" and place["limited"] and place["alone"]["where"] == "gpu"


def test_a_gated_repository_says_to_set_a_token(tmp_path, monkeypatch):
    a_hub(monkeypatch, gated={"unsloth/Qwen3-8B-GGUF"}, token="t0ken")
    ops = make_ops(tmp_path)
    # Its files are listed; what they are, and the files themselves, need the token.
    got = asyncio.run(ops.browse_models(REPO))
    assert got["models"] and got["model"] is None and "is gated" in got["header_error"]
    # Its message's id and values beside the English, for the editor to translate.
    assert got["header_error_said"] == {
        "id": "{name} is gated: accept its terms on its page, then set HF_TOKEN under "
        "Preferences › Environment to an access token of yours",
        "values": {"name": "Qwen3-8B-Q4_K_M.gguf"},
    }
    with pytest.raises(Unavailable, match="gated.*HF_TOKEN"):
        asyncio.run(ops.pull_model(REPO, "Q4_K_M"))
    ops.environment.environ["HF_TOKEN"] = "t0ken"
    assert asyncio.run(ops.browse_models(REPO))["model"]["family"] == "qwen3"
    assert asyncio.run(ops.pull_model(REPO, "Q4_K_M"))["name"] == "Qwen3-8B-Q4_K_M"
    ops.environment.environ["HF_TOKEN"] = "wrong"
    with pytest.raises(Unavailable, match="refused the token"):
        asyncio.run(ops.pull_model(REPO, "Q8_0"))


def test_the_token_goes_to_the_hub_only(tmp_path, monkeypatch):
    h = a_hub(monkeypatch)
    ops = make_ops(tmp_path)
    ops.environment.environ["HF_TOKEN"] = "t0ken"
    asyncio.run(ops.browse_models(REPO))
    for text in ("https://example.com/some/page", "https://example.com/tiny.gguf"):
        with contextlib.suppress(Unavailable):
            asyncio.run(ops.browse_models(text))
    asyncio.run(ops.pull_model("https://example.com/tiny.gguf"))
    sent = {(r.url.host, "authorization" in r.headers) for r in h.seen}
    assert sent == {("huggingface.co", True), ("example.com", False)}


def test_a_repository_without_gguf_files_or_a_page_says_so(tmp_path, monkeypatch):
    a_hub(monkeypatch)
    ops = make_ops(tmp_path)
    with pytest.raises(NotFound, match="no GGUF or safetensors files"):
        asyncio.run(ops.browse_models("o/empty"))
    with pytest.raises(Unavailable, match="no repository"):
        asyncio.run(ops.browse_models("o/missing"))
    with pytest.raises(Unavailable, match="isn't a model hub"):
        asyncio.run(ops.browse_models("https://example.com/some/page"))


def test_a_link_to_a_file_is_one_model(tmp_path, monkeypatch):
    a_hub(monkeypatch)
    ops = make_ops(tmp_path)
    got = asyncio.run(ops.browse_models("https://example.com/tiny.gguf"))
    assert got["link"] and [m["name"] for m in got["models"]] == ["tiny"]
    assert got["models"][0]["size"] == len(make_gguf(QWEN, 100))
    pulled = asyncio.run(ops.pull_model("https://example.com/tiny.gguf"))
    assert pulled["value"] == "jig:tiny"
    # One that answers with a page rather than the model isn't kept.
    with pytest.raises(Unavailable, match="page.gguf isn't a GGUF file"):
        asyncio.run(ops.pull_model("https://example.com/page.gguf"))
    assert not list((tmp_path / "data/models/llm").glob("page.gguf*"))


def test_the_same_name_in_two_folders_is_two_models(tmp_path, monkeypatch):
    a_hub(monkeypatch)
    ops = make_ops(tmp_path)
    got = asyncio.run(ops.browse_models("o/two"))
    assert [(m["name"], m["files"]) for m in got["models"]] == [
        ("a-m", ["a/m.gguf"]),
        ("b-m", ["b/m.gguf"]),
    ]
    assert asyncio.run(ops.pull_model("o/two", "b-m"))["value"] == "jig:b-m"
    assert [m["name"] for m in ops.runtime.models()] == ["b-m"]


# ── Downloading ──────────────────────────────────────────────────────────────


def test_a_download_is_checked_and_put_in_place(tmp_path, monkeypatch):
    a_hub(monkeypatch)
    ops = make_ops(tmp_path)
    seen: list[dict] = []
    ops.listeners.add(seen.append)
    got = asyncio.run(ops.pull_model(REPO, "Q4_K_M"))
    assert got == {
        "name": "Qwen3-8B-Q4_K_M",
        "value": "jig:Qwen3-8B-Q4_K_M",
        "size": len(make_gguf(QWEN, 3000)) + len(PROJECTOR),
    }
    models = tmp_path / "data/models/llm"
    # With its projector (test_vision.py) and where it came from (test_model_origins.py).
    assert len(list(models.iterdir())) == 3
    # Its last says it finished, for the window's sound (docs/editors/window/tray.md#sounds).
    last = {"type": "changed", "what": "models", "finished": "download"}
    assert any("download" in e for e in seen) and seen[-1] == last
    listed = asyncio.run(ops.local_models())
    assert listed["downloads"] == []
    [m] = listed["models"]
    assert (m["name"], m["kind"], m["quantization"], m["context_length"]) == (
        "Qwen3-8B-Q4_K_M",
        "chat",
        "Q4_K_M",
        40960,
    )
    # Its connection lists it, with what it's for.
    assert [x["value"] for x in asyncio.run(ops.list_models("jig"))] == ["jig:Qwen3-8B-Q4_K_M"]
    with pytest.raises(Invalid, match="already"):
        asyncio.run(ops.pull_model(REPO, "Q4_K_M"))


def test_a_downloads_pieces_are_written_off_the_event_loop(tmp_path, monkeypatch):
    """Each piece of a model is written in a thread (H123)."""
    from helpers import written_on_loop

    a_hub(monkeypatch)
    on_loop = written_on_loop(monkeypatch)
    asyncio.run(make_ops(tmp_path).pull_model(REPO, "Q4_K_M"))
    assert on_loop and not any(on_loop)


def test_a_repository_of_several_asks_which(tmp_path, monkeypatch):
    a_hub(monkeypatch)
    ops = make_ops(tmp_path)
    with pytest.raises(Invalid, match="say which"):
        asyncio.run(ops.pull_model(REPO))
    with pytest.raises(NotFound, match="has no 'Q2_K'"):
        asyncio.run(ops.pull_model(REPO, "Q2_K"))
    # A tag in what's pasted chooses, as Ollama's hf.co/…:Q8_0 does.
    assert asyncio.run(ops.pull_model(f"{REPO}:Q8_0"))["name"] == "Qwen3-8B-Q8_0"


def test_a_split_model_downloads_its_parts_and_is_one_model(tmp_path, monkeypatch):
    a_hub(monkeypatch)
    ops = make_ops(tmp_path)
    got = asyncio.run(ops.pull_model(REPO, "BF16"))
    assert got["name"] == "Qwen3-8B-BF16" and got["size"] == SPLIT
    assert [m["name"] for m in ops.runtime.models()] == ["Qwen3-8B-BF16"]
    asyncio.run(ops.delete_model("jig:Qwen3-8B-BF16"))
    assert list((tmp_path / "data/models/llm").iterdir()) == []


def test_a_download_goes_on_from_where_it_stopped(tmp_path, monkeypatch):
    h = a_hub(monkeypatch)
    ops = make_ops(tmp_path)
    models = tmp_path / "data/models/llm"
    data = h.files["unsloth/Qwen3-8B-GGUF"]["Qwen3-8B-Q8_0.gguf"]
    # Stopped part way, the engine since restarted: its note and part are there.
    (models / "Qwen3-8B-Q8_0.gguf.part").write_bytes(data[:2500])
    note = {
        "name": "Qwen3-8B-Q8_0",
        "source": REPO,
        "hub": True,
        "files": [
            {
                "file": "Qwen3-8B-Q8_0.gguf",
                "url": "https://huggingface.co/unsloth/Qwen3-8B-GGUF/resolve/main/Qwen3-8B-Q8_0.gguf",
                "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        ],
    }
    (models / "Qwen3-8B-Q8_0.download.json").write_text(json.dumps(note))
    [waiting] = asyncio.run(ops.local_models())["downloads"]
    assert waiting["done"] == 2500 and not waiting["running"]

    async def go():
        ops.resume_model_download("Qwen3-8B-Q8_0")
        await ops._downloads["Qwen3-8B-Q8_0"].task

    asyncio.run(go())
    assert (models / "Qwen3-8B-Q8_0.gguf").read_bytes() == data
    assert h.seen[-1].headers["range"] == "bytes=2500-"
    assert sorted(p.name for p in models.glob("Qwen3*")) == [
        "Qwen3-8B-Q8_0.gguf",
        "Qwen3-8B-Q8_0.gguf.origin.json",
    ]


def test_a_download_that_isnt_what_the_hub_has_is_discarded(tmp_path, monkeypatch):
    h = a_hub(monkeypatch)
    h.bad.add("Qwen3-8B-Q4_K_M.gguf")
    ops = make_ops(tmp_path)
    with pytest.raises(Unavailable, match="checksum"):
        asyncio.run(ops.pull_model(REPO, "Q4_K_M"))
    [failed] = asyncio.run(ops.local_models())["downloads"]
    assert "checksum" in failed["error"] and failed["done"] == 0
    asyncio.run(ops.discard_model_download("Qwen3-8B-Q4_K_M"))
    assert list((tmp_path / "data/models/llm").iterdir()) == []


def test_a_download_without_room_isnt_begun(tmp_path, monkeypatch):
    a_hub(monkeypatch)
    ops = make_ops(tmp_path)
    monkeypatch.setattr(downloads.shutil, "disk_usage", lambda _: shutil._ntuple_diskusage(9, 9, 9))
    with pytest.raises(Unavailable, match="GB more free"):
        asyncio.run(ops.pull_model(REPO, "Q4_K_M"))
    [failed] = asyncio.run(ops.local_models())["downloads"]
    assert "GB more free" in failed["error"]


def test_a_disk_error_while_downloading_is_said(tmp_path, monkeypatch):
    a_hub(monkeypatch)
    ops = make_ops(tmp_path)

    async def full(*_):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(downloads, "_one", full)
    with pytest.raises(Unavailable, match="No space left"):
        asyncio.run(ops.pull_model(REPO, "Q4_K_M"))
    [failed] = asyncio.run(ops.local_models())["downloads"]
    assert failed["error"] == "Couldn't download Qwen3-8B-Q4_K_M: No space left on device"


# ── Adding a file, uploading and deleting ────────────────────────────────────


def test_a_file_from_the_files_folder_is_linked_in(tmp_path, monkeypatch):
    ops = make_ops(tmp_path)
    files = ops.paths.files
    files.mkdir(parents=True, exist_ok=True)
    (files / "mine.gguf").write_bytes(make_gguf(QWEN))
    (files / "notes.gguf").write_text("not a model")
    got = asyncio.run(ops.import_model("mine.gguf"))
    assert got["value"] == "jig:mine"
    added = tmp_path / "data/models/llm/mine.gguf"
    assert added.read_bytes() == make_gguf(QWEN)
    assert added.stat().st_nlink == 2  # the same file, taking no more room
    with pytest.raises(Invalid, match="already"):
        asyncio.run(ops.import_model("mine.gguf"))
    with pytest.raises(Invalid, match="isn't a GGUF file"):
        asyncio.run(ops.import_model("notes.gguf"))
    added = sorted(p.name for p in (tmp_path / "data/models/llm").iterdir())
    assert added == ["mine.gguf", "mine.gguf.origin.json"]


def test_the_endpoints_upload_list_and_delete(tmp_path, monkeypatch):
    monkeypatch.setattr(hardware, "gpus", lambda: [])
    with client(tmp_path) as c:
        up = c.put("/api/store/upload?name=uploaded.gguf", content=make_gguf(QWEN, 50_000))
        assert up.json()["value"] == "jig:uploaded"
        bad = c.put("/api/store/upload?name=bad.gguf", content=b"nope")
        assert bad.status_code == 400 and "isn't a GGUF" in bad.json()["detail"]
        assert c.put("/api/store/upload?name=x.bin", content=b"GGUF").status_code == 400
        listed = c.get("/api/store").json()
        assert [m["name"] for m in listed["models"]] == ["uploaded"]
        assert c.delete("/api/store/models/uploaded").json()["name"] == "uploaded"
        assert c.delete("/api/store/models/uploaded").status_code == 404
        # Another connection's model isn't JIG's to delete, from the endpoint as the node.
        other = c.delete("/api/store/models/ollama:qwen3:8b")
        assert other.status_code == 400 and "ollama rm" in other.json()["detail"]
        assert sorted(Path(tmp_path, "data/models/llm").iterdir()) == []


def test_the_nodes_list_pull_and_delete(tmp_path, monkeypatch):
    a_hub(monkeypatch)
    with client(tmp_path) as c:
        names = one(c, "ai.model_files", {"source": REPO}, "names", "json")
        assert names["outputs"]["r"] == ["Qwen3-8B-Q4_K_M", "Qwen3-8B-Q8_0", "Qwen3-8B-BF16"]
        pulled = one(c, "ai.pull_model", {"source": REPO, "file": "Q4_K_M"}, "model", "model")
        assert pulled["outputs"]["r"] == "jig:Qwen3-8B-Q4_K_M"
        gone = one(c, "ai.delete_model", {"model": "jig:Qwen3-8B-Q4_K_M"}, "deleted")
        assert gone["outputs"]["r"] == "Qwen3-8B-Q4_K_M"
        assert c.get("/api/store").json()["models"] == []
        a_hub(monkeypatch).bad.add("Qwen3-8B-Q8_0.gguf")
        one(c, "ai.pull_model", {"source": REPO, "file": "Q8_0"}, "model", "model")
        assert c.get("/api/store").json()["downloads"]
        gone = one(c, "ai.discard_download", {"name": "Qwen3-8B-Q8_0"}, "discarded")
        assert gone["outputs"]["r"] == "Qwen3-8B-Q8_0"
        assert c.get("/api/store").json()["downloads"] == []
        assert list((tmp_path / "data/models/llm").iterdir()) == []


def test_the_embedding_model_jig_ships_is_downloaded_the_first_time(tmp_path, monkeypatch):
    from test_workers import installed

    monkeypatch.setattr(hardware, "gpu_processes", lambda: {})
    data = make_gguf({"general.architecture": "nomic-bert", "nomic-bert.pooling_type": 1})
    hub = Hub({embedding.REPO: {embedding.FILE: data}})
    monkeypatch.setattr(web, "TRANSPORT", httpx.MockTransport(hub))
    monkeypatch.setattr(embedding, "SIZE", len(data))
    monkeypatch.setattr(embedding, "SHA256", hashlib.sha256(data).hexdigest())
    ops = make_ops(tmp_path)

    async def go():
        with pytest.raises(Unavailable, match="install llama.cpp"):
            await ops.embed("", "text")
        installed(tmp_path)
        seen: list[dict] = []
        # No default embedding model: JIG's own, fetched from the commit it's pinned to.
        assert await ops.embed("", "text", seen.append) == [4.0, 512.0, 4096.0]
        assert [r.url.path for r in hub.seen] == [
            f"/{embedding.REPO}/resolve/{embedding.REVISION}/{embedding.FILE}"
        ]
        assert seen and ops.runtime.model("nomic-embed-text") is not None
        assert await ops.embed("", "again") == [5.0, 512.0, 4096.0]
        assert len(hub.seen) == 1
        await ops.runtime.workers.stop_all()

    asyncio.run(go())


def test_a_download_is_named_as_its_model_and_discarded_only_in_its_folder(tmp_path):
    ops = make_ops(tmp_path)
    for name in ("../x", "llm/../../x", "notakind/x.safetensors", "vae/..", "vae/"):
        with pytest.raises(Invalid, match="isn't a download's name"):
            asyncio.run(ops.discard_model_download(name))
    with pytest.raises(Invalid):
        ops.resume_model_download("../x")
    # A note naming files elsewhere has only its own folder's parts removed.
    models = tmp_path / "data/models/llm"
    outside = tmp_path / "data/keep.part"
    outside.write_text("mine")
    (models / "a.part").write_text("part")
    note = {
        "name": "a",
        "files": [{"file": "../../keep"}, {"file": str(tmp_path / "data/keep")}, {"file": "a"}],
    }
    downloads.write_note(models, "a", note)
    asyncio.run(ops.discard_model_download("a"))
    assert outside.read_text() == "mine" and list(models.iterdir()) == []
