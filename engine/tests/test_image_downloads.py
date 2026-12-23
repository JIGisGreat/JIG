"""Image model files from a hub and from Civitai
(docs/ai/models/image-runtime.md#image-model-files): a Hugging Face repository's or link's files and
a Civitai model's listed with what each is and whether it fits, downloaded into their kinds'
folders, checked and continued, Civitai's key sent to Civitai alone. Both are served through
`web.TRANSPORT`."""

from __future__ import annotations

import asyncio
import hashlib
import json
import time

import httpx2 as httpx
import pytest
from helpers import make_ops
from model_hub import Hub
from test_image_files import VAE, Z_IMAGE, make_safetensors
from test_model_sources import GB, QWEN, make_gguf
from test_operations import client, one
from worker_headers import HEADERS

from jig import hardware, web
from jig.operations import Invalid, NotFound
from jig.runtimes import origins

# ── From a hub, and from Civitai ────────────────────────────────────────────

Z_FILE = make_safetensors(Z_IMAGE, data=5000)
VAE_FILE = make_safetensors(VAE, data=3000)
PHONON_FILE = make_safetensors(HEADERS["phonon"], data=2000)
WEIGHTS_FILE = make_safetensors({"model.norm.weight": ("F32", [64])}, data=2000)


class Civitai:
    """Civitai's API and its downloads, a version's file given only for `token` when it's for
    members, from storage on another host as Civitai's are; `model` and `version` more of what
    its API says of them."""

    def __init__(self, token: str = ""):
        self.token = token
        self.seen: list[httpx.Request] = []
        self.model: dict = {}
        self.version: dict = {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.seen.append(request)
        url = request.url
        sha = hashlib.sha256(Z_FILE).hexdigest().upper()
        version = {
            "id": 456,
            "modelId": 123,
            "name": "v2.0",
            "files": [
                {
                    "name": "zTurbo_v20.safetensors",
                    "sizeKB": len(Z_FILE) / 1024 + 0.3,  # Civitai's, near enough
                    "metadata": {"format": "SafeTensor"},
                    "hashes": {"SHA256": sha},
                    "downloadUrl": "https://civitai.com/api/download/models/456",
                },
                {"name": "training.zip", "sizeKB": 1, "metadata": {"format": "Other"}},
            ],
            **self.version,
        }
        if url.path == "/api/v1/models/123":
            said = {"name": "Z Turbo", "modelVersions": [version], **self.model}
            return httpx.Response(200, json=said)
        if url.path == "/api/v1/model-versions/456":
            return httpx.Response(200, json={**version, "model": {"name": "Z Turbo"}})
        if url.path == "/api/download/models/456":
            if self.token and request.headers.get("authorization") != f"Bearer {self.token}":
                return httpx.Response(401, json={"error": "Unauthorized"})
            return httpx.Response(
                307, headers={"location": "https://storage.example/z.safetensors"}
            )
        if url.host == "storage.example":
            start = 0
            if r := request.headers.get("range"):
                start = int(r.removeprefix("bytes=").rstrip("-"))
                return httpx.Response(206, content=Z_FILE[start:])
            return httpx.Response(200, content=Z_FILE)
        return httpx.Response(404)


def serve(monkeypatch, civitai: Civitai | None = None) -> tuple[Hub, Civitai]:
    hub = Hub(
        {
            "Comfy-Org/z_image_turbo": {
                "split_files/diffusion_models/z_image_turbo_bf16.safetensors": Z_FILE,
                "split_files/vae/ae.safetensors": VAE_FILE,
                "transformer/diffusion_pytorch_model-00001-of-00002.safetensors": Z_FILE,
                "README.md": b"# Z-Image",
            }
        }
    )
    hub.files |= {
        # Phonon's: its speech model's safetensors, and GGUFs llama.cpp doesn't run.
        "gradium/phonon-31m-en": {
            "model.safetensors": PHONON_FILE,
            "model.q8.gguf": make_gguf({"general.architecture": "phonon"}, 500),
        },
        # A language model's GGUF beside its own weights, which aren't a kind JIG knows.
        "o/qwen": {"model.safetensors": WEIGHTS_FILE, "qwen-Q4_K_M.gguf": make_gguf(QWEN, 500)},
        "o/both": {"ae.safetensors": VAE_FILE, "qwen-Q4_K_M.gguf": make_gguf(QWEN, 500)},
    }
    c = civitai or Civitai()

    def answer(request: httpx.Request) -> httpx.Response:
        on_civitai = request.url.host in ("civitai.com", "storage.example")
        return c(request) if on_civitai else hub(request)

    monkeypatch.setattr(web, "TRANSPORT", httpx.MockTransport(answer))
    monkeypatch.setattr(hardware, "gpus", lambda: [{"name": "GPU", "total": 24 * GB, "used": 0}])
    monkeypatch.setattr(hardware, "memory", lambda: {"total": 32 * GB, "available": 24 * GB})
    return hub, c


REPO = "hf.co/Comfy-Org/z_image_turbo"


def test_a_repositorys_image_files_are_listed_with_what_each_is(tmp_path, monkeypatch):
    serve(monkeypatch)
    ops = make_ops(tmp_path)
    got = asyncio.run(ops.browse_models(REPO))
    assert got["models"] == []
    # A sharded model's parts aren't offered: it isn't a file a loader takes.
    images = {i["name"]: i for i in got["images"]}
    assert sorted(images) == [
        "diffusion_models/z_image_turbo_bf16.safetensors",
        "vae/ae.safetensors",
    ]
    z = images["diffusion_models/z_image_turbo_bf16.safetensors"]
    assert (z["family"], z["size"], z["place"], z["have"]) == (
        "Z-Image",
        len(Z_FILE),
        {"where": "gpu"},
        False,
    )


def test_a_repository_with_both_lists_its_safetensors_and_gguf_llama_cpp_runs(
    tmp_path, monkeypatch
):
    """eb58: Phonon's GGUFs aren't a language model's, so only its safetensors are offered; a
    language model's own weights beside its GGUF aren't offered."""
    serve(monkeypatch)
    ops = make_ops(tmp_path)
    got = asyncio.run(ops.browse_models("hf.co/gradium/phonon-31m-en"))
    assert got["models"] == []
    assert [i["name"] for i in got["images"]] == ["speech_models/phonon-31m-en.safetensors"]
    asyncio.run(ops.pull_model("hf.co/gradium/phonon-31m-en"))
    assert (tmp_path / "data/models/speech_models/phonon-31m-en.safetensors").is_file()
    assert not (tmp_path / "data/models/llm").exists() or not any(
        (tmp_path / "data/models/llm").iterdir()
    )
    got = asyncio.run(ops.browse_models("hf.co/o/qwen"))
    assert ([m["name"] for m in got["models"]], got["images"]) == (["qwen-Q4_K_M"], [])
    # Both runnable: both listed, and which to download said.
    got = asyncio.run(ops.browse_models("hf.co/o/both"))
    assert [m["name"] for m in got["models"]] == ["qwen-Q4_K_M"]
    assert [i["name"] for i in got["images"]] == ["vae/ae.safetensors"]
    with pytest.raises(Invalid, match="say which"):
        asyncio.run(ops.start_model_download("hf.co/o/both"))
    asyncio.run(ops.pull_model("hf.co/o/both", "vae/ae.safetensors"))
    assert (tmp_path / "data/models/vae/ae.safetensors").read_bytes() == VAE_FILE


def test_a_link_to_an_image_file_downloads_into_its_kinds_folder(tmp_path, monkeypatch):
    hub, _ = serve(monkeypatch)
    ops = make_ops(tmp_path)
    link = f"https://{REPO}/blob/main/split_files/vae/ae.safetensors"
    got = asyncio.run(ops.browse_models(link))
    assert [i["name"] for i in got["images"]] == ["vae/ae.safetensors"]
    pulled = asyncio.run(ops.pull_model(link))
    assert pulled == {
        "name": "vae/ae.safetensors",
        "value": "jig:vae/ae.safetensors",
        "size": len(VAE_FILE),
    }
    assert (tmp_path / "data/models/vae/ae.safetensors").read_bytes() == VAE_FILE
    assert asyncio.run(ops.browse_models(link))["images"][0]["have"]
    with pytest.raises(Invalid, match="already an image model"):
        asyncio.run(ops.pull_model(link))
    # Checked against the hub's SHA-256: one that isn't what it has is discarded.
    hub.bad.add("split_files/diffusion_models/z_image_turbo_bf16.safetensors")
    with pytest.raises(Exception, match="checksum"):
        asyncio.run(ops.pull_model(REPO, "z_image_turbo_bf16.safetensors"))


def test_a_stopped_image_download_is_listed_and_goes_on(tmp_path, monkeypatch):
    serve(monkeypatch)
    folder = tmp_path / "data/models/diffusion_models"
    folder.mkdir(parents=True)
    (folder / "z_image_turbo_bf16.safetensors.part").write_bytes(Z_FILE[:1000])
    name = "diffusion_models/z_image_turbo_bf16.safetensors"
    note = {
        "name": name,
        "source": REPO,
        "hub": True,
        "files": [
            {
                "file": name,
                "url": f"https://huggingface.co/Comfy-Org/z_image_turbo/resolve/main/split_files/{name}",
                "size": len(Z_FILE),
                "sha256": hashlib.sha256(Z_FILE).hexdigest(),
            }
        ],
    }
    (folder / "z_image_turbo_bf16.safetensors.download.json").write_text(json.dumps(note))
    with client(tmp_path) as c:
        [d] = c.get("/api/store").json()["downloads"]
        assert (d["name"], d["done"], d["running"]) == (name, 1000, False)
        assert c.post(f"/api/store/downloads/{name}/resume").status_code == 200
        for _ in range(100):
            if not c.get("/api/store").json()["downloads"]:
                break
            time.sleep(0.02)
        assert (folder / "z_image_turbo_bf16.safetensors").read_bytes() == Z_FILE
        assert [m["name"] for m in c.get("/api/store").json()["images"]] == [name]


def test_a_civitai_models_file_is_listed_and_downloaded(tmp_path, monkeypatch):
    _, civitai = serve(monkeypatch)
    ops = make_ops(tmp_path)
    page = "https://civitai.com/models/123/z-turbo"
    got = asyncio.run(ops.browse_models(page))
    assert got["source"] == "Z Turbo · v2.0" and got["link"]
    # Its training data isn't offered; its size is the download's, not Civitai's kilobytes.
    [z] = got["images"]
    assert (z["name"], z["family"], z["size"]) == (
        "diffusion_models/zTurbo_v20.safetensors",
        "Z-Image",
        len(Z_FILE),
    )
    pulled = asyncio.run(ops.pull_model("https://civitai.com/models/123?modelVersionId=456"))
    assert pulled["value"] == "jig:diffusion_models/zTurbo_v20.safetensors"
    assert (tmp_path / "data/models/diffusion_models/zTurbo_v20.safetensors").read_bytes() == Z_FILE
    assert not any(r.headers.get("authorization") for r in civitai.seen)


def test_civitais_key_is_asked_for_and_sent_to_civitai_alone(tmp_path, monkeypatch):
    _, civitai = serve(monkeypatch, Civitai(token="k3y"))
    ops = make_ops(tmp_path)
    link = "https://civitai.com/api/download/models/456"
    [z] = asyncio.run(ops.browse_models(link))["images"]
    assert "CIVITAI_API_TOKEN" in z["error"] and z["place"] is None
    with pytest.raises(Invalid, match="CIVITAI_API_TOKEN"):
        asyncio.run(ops.pull_model(link))
    ops.environment.environ["CIVITAI_API_TOKEN"] = "k3y"
    asyncio.run(ops.pull_model(link))
    assert (tmp_path / "data/models/diffusion_models/zTurbo_v20.safetensors").is_file()
    sent = {r.url.host for r in civitai.seen if r.headers.get("authorization")}
    assert sent == {"civitai.com"}


def test_civitais_other_sites_links_are_civitai_coms(tmp_path, monkeypatch):
    _, civitai = serve(monkeypatch, Civitai(token="k3y"))
    ops = make_ops(tmp_path)
    ops.environment.environ["CIVITAI_API_TOKEN"] = "k3y"
    asyncio.run(ops.pull_model("https://civitai.red/models/123/z-turbo"))
    kept = origins.read(tmp_path / "data/models/diffusion_models/zTurbo_v20.safetensors")
    assert kept is not None
    assert kept["source"] == "civitai.com/models/123"
    assert kept["link"] == "https://civitai.red/models/123?modelVersionId=456"
    [z] = asyncio.run(ops.browse_models("https://www.civitai.green/api/download/models/456"))[
        "images"
    ]
    assert z["have"]
    # The API's asked on civitai.com, and the key sent to Civitai's own hosts alone.
    assert {r.url.host for r in civitai.seen} == {"civitai.com", "storage.example"}
    assert {r.url.host for r in civitai.seen if r.headers.get("authorization")} == {"civitai.com"}


def test_the_nodes_list_pull_and_delete_an_image_file(tmp_path, monkeypatch):
    serve(monkeypatch)
    with client(tmp_path) as c:
        names = one(c, "ai.model_files", {"source": REPO}, "names", "json")["outputs"]["r"]
        assert "vae/ae.safetensors" in names
        pulled = one(
            c, "ai.pull_model", {"source": REPO, "file": "ae.safetensors"}, "model", "model"
        )
        assert pulled["outputs"]["r"] == "jig:vae/ae.safetensors"
        gone = one(c, "ai.delete_model", {"model": "jig:vae/ae.safetensors"}, "deleted")
        assert gone["outputs"]["r"] == "vae/ae.safetensors"
        with pytest.raises(NotFound):
            asyncio.run(make_ops(tmp_path).delete_model("vae/ae.safetensors"))
