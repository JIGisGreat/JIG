"""The model value (docs/ai/models/connections.md#the-model-value): what a value names, every
connection's models by kind, the default of each kind, and their endpoints and nodes; on mock
transports."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx2 as httpx
import pytest
from image_worker import parts
from test_image_files import SD15, make_safetensors
from test_operations import client, one
from test_projects import make

from jig.environment import Environment
from jig.log import EngineLog
from jig.migrate import migrate
from jig.operations import Invalid, NotFound, Operations, Unavailable
from jig.paths import Paths
from jig.providers import ollama, service
from jig.settings import Settings

SETTINGS = Settings(ollama_host="http://ollama.test:11434")

# What each Ollama server has: its models and their capabilities, by host.
SERVERS = {
    "ollama.test": {"a:1b": ["completion", "tools"], "nomic-embed-text:latest": ["embedding"]},
    "lab.test": {"b:7b": ["completion", "vision"]},
}


@pytest.fixture
def asked(monkeypatch) -> list[str]:
    """Ollama at ollama.test and lab.test, as SERVERS has them; down.test can't be reached. The
    requests are kept, as `host path`."""
    requests: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        host, path = request.url.host, request.url.path
        requests.append(f"{host} {path}")
        if host not in SERVERS:
            raise httpx.ConnectError("refused", request=request)
        models = SERVERS[host]
        if path == "/api/tags":
            return httpx.Response(
                200, json={"models": [{"name": n, "digest": f"{host}/{n}"} for n in models]}
            )
        if path == "/api/show":
            name = json.loads(request.content)["model"]
            return httpx.Response(200, json={"capabilities": models[name]})
        if path == "/api/embed":
            return httpx.Response(200, json={"embeddings": [[0.5, 0.25]]})
        if path == "/api/ps" and host == "ollama.test":
            loaded = {"name": "a:1b", "size": 2, "size_vram": 2, "context_length": 4096}
            return httpx.Response(200, json={"models": [loaded]})
        return httpx.Response(404, json={"error": "not found"})

    monkeypatch.setattr(ollama, "TRANSPORT", httpx.MockTransport(handle))
    monkeypatch.setattr(ollama, "KINDS", {})
    return requests


def make_ops(tmp_path, environ: dict[str, str] | None = None) -> Operations:
    paths = Paths.under(tmp_path)
    paths.prepare()
    env = Environment(paths.settings, environ or {})
    return Operations(paths, env, EngineLog(), lambda: SETTINGS)


def resolve(ops: Operations, value: str, kind: str = "chat") -> tuple[str, str]:
    chosen = asyncio.run(ops.model(value, kind))
    return chosen.connection.id, chosen.name


def test_a_value_names_its_connection_or_is_matched_or_is_the_default(tmp_path, asked):
    ops = make_ops(tmp_path)
    # The only connection serves a bare name without being asked.
    assert resolve(ops, "qwen3:8b") == ("ollama", "qwen3:8b")
    assert resolve(ops, "ollama:qwen3:8b") == ("ollama", "qwen3:8b")
    assert asked == []

    with pytest.raises(Invalid, match="Choose a model, or set a default chat model in Pref"):
        resolve(ops, " ")
    ops.set_default_model("chat", "ollama:a:1b")
    assert resolve(ops, "") == ("ollama", "a:1b")

    # With more than one, a bare name is whichever has it, each list kept for a while.
    ops.add_connection("ollama", "Lab", "http://lab.test:11434")
    ops.add_connection("ollama", "Down", "http://down.test:11434")
    assert resolve(ops, "b:7b") == ("lab", "b:7b")
    assert resolve(ops, "a:1b") == ("ollama", "a:1b")
    assert resolve(ops, "nomic-embed-text", "embedding") == ("ollama", "nomic-embed-text:latest")
    assert asked.count("ollama.test /api/tags") == 1
    with pytest.raises(NotFound, match=r"No connection has a model 'c' \(Down couldn't be asked\)"):
        resolve(ops, "c")
    # A prefix that isn't a connection's id is part of the name.
    with pytest.raises(NotFound, match="'hf.co/x:Q4'"):
        resolve(ops, "hf.co/x:Q4")


def test_a_values_connection_is_found_as_a_run_finds_it(tmp_path, asked):
    """What the editor dims a node's options by (docs/ai/models/nodes.md#options): one way to find
    it."""
    ops = make_ops(tmp_path)
    ops.add_connection("ollama", "Lab", "http://lab.test:11434")
    ops.add_connection("anthropic")

    def on(value: str, kind: str = "chat") -> str | None:
        found = asyncio.run(ops.model_connection(value, kind))
        return f"{found['id']} {found['kind']} {found['label']}" if found else None

    assert on("anthropic:claude-x") == "anthropic anthropic Anthropic"
    assert on("b:7b") == "lab ollama Ollama"
    assert on("nomic-embed-text", "embedding") == "ollama ollama Ollama"
    # None has it, or there's nothing to find: none, rather than an error.
    assert on("c") is None and on("") is None
    ops.set_default_model("chat", "lab:b:7b")
    assert on(" ") == "lab ollama Ollama"

    c = client(tmp_path / "api")
    c.app.state.ops.settings = lambda: SETTINGS  # type: ignore[attr-defined]
    got = c.get("/api/models/connection", params={"model": "ollama:a:1b"}).json()
    assert got == {
        "connection": {"id": "ollama", "name": "Ollama", "kind": "ollama", "label": "Ollama"}
    }
    assert c.get("/api/models/connection", params={"model": ""}).json() == {"connection": None}

    # Model Connection gives the same, of any kind; none found is no error.
    c.put("/api/models/defaults/chat", json={"model": "ollama:a:1b"})
    for kind in ("chat", "embedding"):
        said = c.get("/api/models/connection", params={"model": "", "kind": kind}).json()
        got = one(c, "ai.model_connection", {"kind": kind}, "connection", "json")
        assert said["connection"] and got["outputs"]["r"] == said["connection"]
    assert one(c, "ai.model_connection", {}, "id")["outputs"]["r"] == "ollama"
    unknown = {"model": "", "kind": "vision"}
    assert one(c, "ai.model_connection", unknown, "found", "bool")["outputs"]["r"] is False
    assert one(c, "ai.model_connection", unknown, "connection", "json")["outputs"]["r"] == {}


def test_the_catalogue_groups_models_by_connection_and_offers_a_kind(tmp_path, asked):
    ops = make_ops(tmp_path)
    ops.add_connection("ollama", "Lab", "http://lab.test:11434")
    ops.add_connection("anthropic")

    def listed(kind: str) -> list[tuple[str, list[str], str | None]]:
        groups = asyncio.run(ops.model_catalogue(kind))
        return [
            (g["connection"], [m["value"] for m in g["models"]], g.get("error")) for g in groups
        ]

    # JIG's own first, listed before it has a model, so the picker can say where to add one.
    assert listed("chat") == [
        ("jig", [], None),
        ("ollama", ["ollama:a:1b"], None),
        ("lab", ["lab:b:7b"], None),
        ("anthropic", [], "Its key's variable, ANTHROPIC_API_KEY, isn't set (Preferences › AI)"),
    ]
    assert [g[1] for g in listed("embedding")][1:3] == [["ollama:nomic-embed-text:latest"], []]
    assert [g[1] for g in listed("vision")][1:3] == [[], ["lab:b:7b"]]
    # What each model is for is asked once per version.
    assert asked.count("ollama.test /api/show") == 2
    with pytest.raises(Invalid, match="no kind of model 'sound'"):
        listed("sound")

    # JIG's image models are files, which no model value names: its group says so; no other
    # kind's says it.
    image = asyncio.run(ops.model_catalogue("image"))
    assert [(g["connection"], g.get("files")) for g in image][:2] == [
        ("jig", True),
        ("ollama", None),
    ]
    assert not any(g.get("files") for g in asyncio.run(ops.model_catalogue("chat")))


def test_a_services_models_are_offered_by_what_it_says_or_their_names(tmp_path, monkeypatch):
    answers = {
        "/v1/models": {"data": [{"id": "claude-x"}], "has_more": False},
        "/v1beta/models": {
            "models": [
                {"name": "models/gemini-x", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/text-embedding-x", "supportedGenerationMethods": ["embedContent"]},
            ]
        },
        "/v1/models/openai": {"data": [{"id": "gpt-x"}, {"id": "text-embedding-3-small"}]},
    }

    def handle(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.url.host == "openai.test":
            path += "/openai"
        return httpx.Response(200, json=answers[path])

    monkeypatch.setattr(service, "TRANSPORT", httpx.MockTransport(handle))
    ops = make_ops(
        tmp_path, {"ANTHROPIC_API_KEY": "a", "GEMINI_API_KEY": "g", "OPENAI_API_KEY": "o"}
    )
    ops.remove_connection("ollama")
    for kind in ("anthropic", "google"):
        ops.add_connection(kind)
    ops.add_connection("openai", url="https://openai.test/v1")

    def values(kind: str) -> list[str]:
        return [m["value"] for g in asyncio.run(ops.model_catalogue(kind)) for m in g["models"]]

    assert values("chat") == ["anthropic:claude-x", "google:gemini-x", "openai:gpt-x"]
    assert values("vision") == ["anthropic:claude-x", "google:gemini-x"]
    assert values("embedding") == ["google:text-embedding-x", "openai:text-embedding-3-small"]


def test_defaults_are_saved_beside_the_connections_and_cleared_with_them(tmp_path):
    ops = make_ops(tmp_path)
    ops.set_default_model("embedding", " ollama:nomic-embed-text ")
    assert ops.default_models() == {
        "chat": "",
        "embedding": "ollama:nomic-embed-text",
        "vision": "",
        "image": "",
        "speech": "",
        "voice": "",
        "text_encoder": "",
        "vae": "",
    }
    saved = json.loads(Paths.under(tmp_path).settings.read_text())
    assert saved["default_models"] == {"embedding": "ollama:nomic-embed-text"}
    assert make_ops(tmp_path).default_models()["embedding"] == "ollama:nomic-embed-text"
    ops.set_default_model("embedding", "")
    assert ops.default_models()["embedding"] == ""
    with pytest.raises(Invalid, match="no kind of model 'sound'"):
        ops.set_default_model("sound", "x")
    ops.set_default_model("chat", "ollama:a:1b")
    ops.connections.reset()
    assert ops.default_models()["chat"] == ""


def test_embed_left_empty_uses_the_default_embedding_model(tmp_path, asked):
    ops = make_ops(tmp_path)
    ops.set_default_model("embedding", "ollama:nomic-embed-text")
    assert asyncio.run(ops.embed("", "hi")) == [0.5, 0.25]
    assert asked == ["ollama.test /api/embed"]


def test_an_embed_node_saved_at_the_old_default_keeps_it():
    doc: dict[str, Any] = {
        "version": 8,
        "groups": {
            "root": {
                "nodes": [
                    {"id": "e", "type": "ollama.embed", "values": {}},
                    {"id": "f", "type": "ollama.embed", "values": {"model": "x"}},
                ]
            }
        },
    }
    nodes = migrate(doc)["groups"]["root"]["nodes"]
    assert [n["values"]["model"] for n in nodes] == ["nomic-embed-text", "x"]
    assert [n["type"] for n in nodes] == ["ai.embed", "ai.embed"]


def test_models_and_defaults_have_endpoints_and_nodes(tmp_path, asked):
    c = client(tmp_path)
    c.app.state.ops.settings = lambda: SETTINGS  # type: ignore[attr-defined]
    put = c.put("/api/models/defaults/chat", json={"model": "ollama:a:1b"})
    assert put.json()["defaults"]["chat"] == "ollama:a:1b"
    body = c.get("/api/models", params={"kind": "embedding"}).json()
    assert body["defaults"]["chat"] == "ollama:a:1b"
    assert [m["name"] for m in body["connections"][1]["models"]] == ["nomic-embed-text:latest"]
    assert c.put("/api/models/defaults/sound", json={"model": "x"}).status_code == 400

    out = one(
        c, "ai.set_default_model", {"kind": "embedding", "model": "ollama:e"}, "defaults", "json"
    )
    assert out["outputs"]["r"]["embedding"] == "ollama:e"
    out = one(c, "ai.default_models", {}, "chat", "model")
    assert out["outputs"]["r"] == "ollama:a:1b"


def test_loaded_models_are_every_loading_connections_or_ones(tmp_path, asked):
    """docs/ai/models/nodes.md: one that can't say is left out, unless it's named; an
    online service doesn't load models, so it isn't asked."""
    ops = make_ops(tmp_path)
    ops.add_connection("ollama", "Lab", "http://lab.test:11434")
    ops.add_connection("anthropic")
    loaded = asyncio.run(ops.loaded_models())
    assert [(m["value"], m["connection"]) for m in loaded] == [("ollama:a:1b", "ollama")]
    assert "lab.test /api/ps" in asked and not any("anthropic" in a for a in asked)
    with pytest.raises(Unavailable):
        asyncio.run(ops.loaded_models("lab"))
    with pytest.raises(Unavailable, match="doesn't say which models are loaded"):
        asyncio.run(ops.loaded_models("anthropic"))


def test_an_image_loader_left_empty_loads_its_kinds_default(tmp_path, monkeypatch):
    files = {
        "diffusion_models/z.safetensors": 1000,
        "text_encoders/qwen.safetensors": 1000,
        "vae/ae.safetensors": 1000,
    }
    ops = parts(tmp_path, monkeypatch, files, card=None)
    (tmp_path / "data/models/checkpoints").mkdir(exist_ok=True)
    (tmp_path / "data/models/checkpoints/sd.safetensors").write_bytes(make_safetensors(SD15))
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])

    async def go():
        with pytest.raises(Invalid, match="or set a default image model in Preferences"):
            await ops.image_part("diffusion_models", "", default=True)
        with pytest.raises(Invalid, match="or set a default text encoder in Preferences"):
            await ops.image_part("text_encoders", " ", default=True)
        # Without `default` (Generate Music's, Generate Geometry's), an empty file is refused.
        ops.set_default_model("vae", "ae.safetensors")
        with pytest.raises(Invalid, match="Choose a VAE's file$"):
            await ops.image_part("vae", "")
        assert (await ops.image_part("vae", "", default=True))["file"] == "vae/ae.safetensors"

        # A diffusion model needs a text encoder and a VAE beside it, which are its defaults too.
        ops.set_default_model("image", "jig:diffusion_models/z.safetensors")
        ops.set_default_model("text_encoder", "qwen.safetensors")
        assert ops.image_parts_needed() == ["text_encoder", "vae"]
        # What each loader's empty File loads, as the editor shows it.
        assert ops.used_image_files() == {
            "diffusion_models": {"file": "z.safetensors"},
            "checkpoints": {"other": "diffusion_models"},
            "text_encoders": {"file": "qwen.safetensors"},
            "vae": {"file": "ae.safetensors"},
        }
        model = await ops.image_part("diffusion_models", "", default=True)
        assert model["file"] == "diffusion_models/z.safetensors"
        encoder = await ops.image_part("text_encoders", "", default=True)
        assert encoder["file"] == "text_encoders/qwen.safetensors"
        with pytest.raises(Invalid, match="isn't a checkpoint: choose a file"):
            await ops.image_checkpoint("")
        # A file named still wins over the default.
        assert (await ops.image_part("vae", "vae/ae.safetensors"))["file"] == "vae/ae.safetensors"

        # A checkpoint has its own, and a connection's image model needs none.
        ops.set_default_model("image", "jig:checkpoints/sd.safetensors")
        assert ops.image_parts_needed() == []
        assert ops.used_image_files()["checkpoints"] == {"file": "sd.safetensors"}
        assert ops.used_image_files()["diffusion_models"] == {"other": "checkpoints"}
        got = await ops.image_checkpoint("")
        assert got["vae"]["file"] == "checkpoints/sd.safetensors#vae"
        with pytest.raises(Invalid, match="isn't a diffusion model"):
            await ops.image_part("diffusion_models", "", default=True)
        ops.set_default_model("image", "openai:gpt-image-1")
        assert ops.image_parts_needed() == []

    asyncio.run(go())


def test_the_image_defaults_have_the_endpoint_and_the_nodes(tmp_path, asked):
    c = client(tmp_path)
    put = c.put("/api/models/defaults/image", json={"model": "jig:diffusion_models/z.safetensors"})
    assert put.json()["needs"] == ["text_encoder", "vae"]
    assert put.json()["files"]["diffusion_models"] == {"file": "z.safetensors"}
    # The loaders say which default an empty File loads, for their widgets.
    node = next(n for n in c.get("/api/nodes").json()["nodes"] if n["id"] == "image.load_vae")
    assert next(i for i in node["inputs"] if i["id"] == "file")["uses_default"] == "vae"
    assert c.put("/api/models/defaults/vae", json={"model": "ae.safetensors"}).is_success
    assert c.get("/api/models/defaults").json()["defaults"]["vae"] == "ae.safetensors"
    one(c, "ai.set_default_model", {"kind": "text_encoder", "model": "q.safetensors"}, "defaults")
    assert one(c, "ai.default_models", {}, "text_encoder", "string")["outputs"]["r"] == (
        "q.safetensors"
    )
    assert one(c, "ai.default_models", {}, "needs", "json")["outputs"]["r"] == [
        "text_encoder",
        "vae",
    ]
    assert one(c, "ai.default_models", {}, "image", "model")["outputs"]["r"] == (
        "jig:diffusion_models/z.safetensors"
    )
    # A project sets its own, as it does the rest.
    project = make(c)
    put = c.put(
        "/api/models/defaults/vae", params={"project": project["key"]}, json={"model": "p.st"}
    )
    assert put.json()["own"] == {"vae": "p.st"}
    assert put.json()["files"]["vae"] == {"file": "p.st"}


def test_a_server_thats_off_is_no_error_to_the_editor(tmp_path):
    """It reads the loaded models as each window opens: what's known, and who can't say."""
    with client(tmp_path, {"OLLAMA_HOST": "http://127.0.0.1:9"}) as c:
        res = c.get("/api/models/loaded")
        assert res.status_code == 200 and res.json()["models"] == []
        named = c.get("/api/models/loaded", params={"connection": "ollama"}).json()
        assert [u["connection"] for u in named["unreachable"]] == ["ollama"]
        assert c.get("/api/models/loaded", params={"connection": "nope"}).status_code == 404
