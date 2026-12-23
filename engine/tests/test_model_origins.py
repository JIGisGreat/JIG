"""Where a model came from (docs/ai/models/model-store.md#where-a-model-came-from): the record kept
beside each model added, downloaded from a hub or Civitai, imported or uploaded, with its model
card's details; shown in the store and Model Info; read to download again a file that has changed at
its source; and deleted with its model."""

from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path

from helpers import make_ops
from model_hub import REPO, a_hub
from test_image_downloads import Z_FILE, Civitai, serve
from test_image_files import VAE, make_safetensors
from test_model_estimates import installed
from test_model_sources import QWEN, make_gguf
from test_operations import client

from jig.runtimes import origins

README = b"""---
license: apache-2.0
---
# Qwen3-8B-GGUF

![banner](https://example.com/banner.png)

<p align="center">See our collection.</p>

Qwen3 is the latest generation of large language models in the **Qwen series**, with
[dense and mixture-of-experts](https://example.com) models.

More below.
"""


def test_a_download_keeps_where_it_came_from_with_its_card(tmp_path, monkeypatch):
    h = a_hub(monkeypatch)
    h.files["unsloth/Qwen3-8B-GGUF"]["README.md"] = README
    h.cards["unsloth/Qwen3-8B-GGUF"] = {
        "sha": "abc123",
        "cardData": {origins.HUB_LICENCE: "apache-2.0", "base_model": ["Qwen/Qwen3-8B"]},
    }
    ops = make_ops(tmp_path)
    asyncio.run(ops.pull_model(REPO, "Q4_K_M"))
    [m] = asyncio.run(ops.local_models())["models"]
    o = m["origin"]
    assert (o["how"], o["source"], o["link"], o["revision"]) == (
        "downloaded",
        "hf.co/unsloth/Qwen3-8B-GGUF",
        "https://huggingface.co/unsloth/Qwen3-8B-GGUF",
        "abc123",
    )
    assert o["added"] == origins.today()
    q4 = h.files["unsloth/Qwen3-8B-GGUF"]["Qwen3-8B-Q4_K_M.gguf"]
    # Its projector too, saved by the model's name, known by its path in the repository.
    assert [(f["file"], f["path"]) for f in o["files"]] == [
        ("Qwen3-8B-Q4_K_M.gguf", "Qwen3-8B-Q4_K_M.gguf"),
        ("Qwen3-8B-Q4_K_M.mmproj.gguf", "mmproj-F16.gguf"),
    ]
    assert o["files"][0]["sha256"] == hashlib.sha256(q4).hexdigest()
    assert o["card"] == {
        "licence": "apache-2.0",
        "base_model": "Qwen/Qwen3-8B",
        "description": "Qwen3 is the latest generation of large language models in the Qwen "
        "series, with dense and mixture-of-experts models.",
        "trigger_words": [],
    }
    assert ops.model_origin("jig:Qwen3-8B-Q4_K_M") == o
    # Deleted with its model.
    asyncio.run(ops.delete_model("Qwen3-8B-Q4_K_M"))
    assert list((tmp_path / "data/models/llm").glob("*.origin.json")) == []


def test_a_hub_without_a_card_and_a_link_keep_their_source(tmp_path, monkeypatch):
    a_hub(monkeypatch)
    ops = make_ops(tmp_path)
    asyncio.run(ops.pull_model(REPO, "Q8_0"))
    asyncio.run(ops.pull_model("https://example.com/tiny.gguf"))
    got = {m["name"]: m["origin"] for m in asyncio.run(ops.local_models())["models"]}
    assert got["Qwen3-8B-Q8_0"]["card"] is None and got["Qwen3-8B-Q8_0"]["revision"] == "main"
    tiny = got["tiny"]
    assert (tiny["source"], tiny["link"], tiny["card"]) == (
        "https://example.com/tiny.gguf",
        "https://example.com/tiny.gguf",
        None,
    )
    # A link gives no SHA-256: it's counted as it's downloaded.
    data = make_gguf(QWEN, 100)
    assert tiny["files"][0]["sha256"] == hashlib.sha256(data).hexdigest()


def test_a_file_changed_at_its_source_is_offered_and_downloaded_again(tmp_path, monkeypatch):
    h = a_hub(monkeypatch)
    ops = make_ops(tmp_path)
    asyncio.run(ops.pull_model(REPO, "Q4_K_M"))
    rows = lambda: {r["name"]: r for r in asyncio.run(ops.browse_models(REPO))["models"]}  # noqa: E731
    assert not rows()["Qwen3-8B-Q4_K_M"]["changed"]
    newer = make_gguf(QWEN, 3500)
    h.files["unsloth/Qwen3-8B-GGUF"]["Qwen3-8B-Q4_K_M.gguf"] = newer
    assert rows()["Qwen3-8B-Q4_K_M"]["changed"]
    asyncio.run(ops.pull_model(REPO, "Q4_K_M"))
    model = tmp_path / "data/models/llm/Qwen3-8B-Q4_K_M.gguf"
    assert model.read_bytes() == newer
    assert not rows()["Qwen3-8B-Q4_K_M"]["changed"]
    [first, _] = origins.read(model)["files"]  # type: ignore[index]
    assert first["sha256"] == hashlib.sha256(newer).hexdigest()


def test_an_image_file_from_civitai_keeps_its_page_and_details(tmp_path, monkeypatch):
    c = Civitai()
    c.model = {"description": "<p>A <b>fast</b> Z-Image model, for portraits &amp; more.</p>"}
    c.version = {"baseModel": "ZImageTurbo", "trainedWords": ["zturbo", " "]}
    serve(monkeypatch, c)
    ops = make_ops(tmp_path)
    asyncio.run(ops.pull_model("https://civitai.com/models/123"))
    [f] = asyncio.run(ops.local_models())["images"]
    o = f["origin"]
    assert (o["source"], o["name"], o["link"]) == (
        "civitai.com/models/123",
        "Z Turbo · v2.0",
        "https://civitai.com/models/123?modelVersionId=456",
    )
    assert o["card"] == {
        "licence": None,
        "base_model": "ZImageTurbo",
        "description": "A fast Z-Image model, for portraits & more.",
        "trigger_words": ["zturbo"],
    }
    assert o["files"][0]["sha256"] == hashlib.sha256(Z_FILE).hexdigest()


def test_a_file_imported_or_uploaded_keeps_its_name_and_checksum(tmp_path):
    ops = make_ops(tmp_path)
    files = Path(ops.path("."))
    (files / "models").mkdir(parents=True, exist_ok=True)
    vae = make_safetensors(VAE)
    (files / "models/ae.safetensors").write_bytes(vae)
    asyncio.run(ops.import_model("models/ae.safetensors"))
    o = ops.model_origin("vae/ae.safetensors")
    assert o is not None
    assert (o["how"], o["source"], o["link"], o["card"]) == (
        "imported",
        "models/ae.safetensors",
        None,
        None,
    )
    assert o["files"] == [
        {
            "file": "ae.safetensors",
            "path": "ae.safetensors",
            "sha256": hashlib.sha256(vae).hexdigest(),
            "size": len(vae),
        }
    ]
    asyncio.run(ops.delete_model("jig:vae/ae.safetensors"))
    assert not (tmp_path / "data/models/vae/ae.safetensors.origin.json").exists()


def test_model_info_says_where_one_of_jigs_models_came_from(tmp_path):
    installed(tmp_path)
    data = make_gguf(QWEN, 200)
    with client(tmp_path) as c:
        c.put("/api/store/upload?name=mine.gguf", content=data)
        info = c.get("/api/models/info", params={"model": "jig:mine"}).json()
        o = info["origin"]
        assert (o["how"], o["source"]) == ("uploaded", "mine.gguf")
        assert o["files"][0]["sha256"] == hashlib.sha256(data).hexdigest()


def test_notes_on_a_model_are_kept_with_its_record(tmp_path):
    installed(tmp_path)
    data = make_gguf(QWEN, 200)
    with client(tmp_path) as c:
        c.put("/api/store/upload?name=mine.gguf", content=data)
        got = c.put("/api/store/notes", json={"name": "jig:mine", "notes": "  Good at tools.\n"})
        assert got.json() == {"name": "mine", "notes": "Good at tools."}
        [m] = c.get("/api/store").json()["models"]
        assert m["notes"] == "Good at tools." and m["origin"]["how"] == "uploaded"
        info = c.get("/api/models/info", params={"model": "jig:mine"}).json()
        assert info["notes"] == "Good at tools."
        # A record written again, as a projector added later writes it, keeps them.
        found = tmp_path / "data/models/llm/mine.gguf"
        origins.write(found, origins.record("uploaded", "mine.gguf", []))
        assert origins.notes(found) == "Good at tools."
        c.put("/api/store/notes", json={"name": "mine", "notes": ""})
        assert "notes" not in origins.read(found)  # type: ignore[operator]
        assert c.put("/api/store/notes", json={"name": "gone", "notes": "x"}).status_code == 404


def test_notes_on_a_model_without_a_record_are_kept_alone(tmp_path):
    ops = make_ops(tmp_path)
    vae = tmp_path / "data/models/vae/ae.safetensors"
    vae.parent.mkdir(parents=True, exist_ok=True)
    vae.write_bytes(make_safetensors(VAE))
    ops.set_model_notes("vae/ae.safetensors", "Flux's VAE, for Z-Image too.")
    [f] = asyncio.run(ops.image_models())
    assert (f["origin"], f["notes"]) == (None, "Flux's VAE, for Z-Image too.")
    got = asyncio.run(ops.image_model_info("vae/ae.safetensors"))
    assert got["notes"] == "Flux's VAE, for Z-Image too."
    # Taken out, the record of notes alone goes.
    ops.set_model_notes("vae/ae.safetensors", " ")
    assert not origins.path(vae).exists()


def test_a_model_cards_first_paragraph_of_prose_is_its_description():
    assert origins.summary(README.decode()) == (
        "Qwen3 is the latest generation of large language models in the Qwen series, with "
        "dense and mixture-of-experts models."
    )
    long = "word " * 200
    got = origins.summary(long)
    assert got is not None and len(got) <= origins.DESCRIPTION + 1 and got.endswith("…")
    assert origins.summary("# Title\n\n[![badge](x)](y)\n\nShort.") is None


def test_an_image_file_changed_at_its_source_is_downloaded_again(tmp_path, monkeypatch):
    h, _ = serve(monkeypatch)
    ops = make_ops(tmp_path)
    repo, vae = "hf.co/Comfy-Org/z_image_turbo", "vae/ae.safetensors"
    asyncio.run(ops.pull_model(repo, vae))
    rows = lambda: {r["name"]: r for r in asyncio.run(ops.browse_models(repo))["images"]}  # noqa: E731
    assert rows()[vae]["have"] and not rows()[vae]["changed"]
    newer = make_safetensors(VAE, data=4000)
    h.files["Comfy-Org/z_image_turbo"]["split_files/vae/ae.safetensors"] = newer
    assert rows()[vae]["changed"]
    asyncio.run(ops.pull_model(repo, vae))
    assert (tmp_path / "data/models" / vae).read_bytes() == newer
    assert not rows()[vae]["changed"]
