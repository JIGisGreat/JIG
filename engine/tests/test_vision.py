"""Images in messages (docs/ai/models/replies-and-embeddings.md#images-in-messages): pictures sent
with a message as each connection takes them, made to fit, to a model that can see; a tool's
pictures shown after its result; the default vision model; and a chat's messages keeping theirs."""

import asyncio
import base64
import io
import json
import uuid

import httpx2 as httpx
import pytest
from helpers import OUT, link, make_ops, node, sock, state
from model_hub import PROJECTOR, REPO, a_hub
from PIL import Image
from test_agents import Model, call, client, make_agent, reply_of, run_agent, say, wait_run
from test_images import picture

from jig import images
from jig.operations import Invalid
from jig.providers import anthropic, google, openai


class Seeing(Model):
    """The scripted model, with an Ollama's list: each model's capabilities by its name."""

    def __init__(self, monkeypatch, models: dict[str, list[str]], *replies):
        super().__init__(monkeypatch, *replies)
        # Each model a digest of its own, as `/api/show` is asked once per digest.
        self.models = {f"{name}:latest": (caps, uuid.uuid4().hex) for name, caps in models.items()}

    def handle(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            listed = [{"name": n, "digest": d} for n, (_, d) in self.models.items()]
            return httpx.Response(200, json={"models": listed})
        if request.url.path == "/api/show":
            name = json.loads(request.content)["model"]
            return httpx.Response(200, json={"capabilities": self.models[name][0]})
        return super().handle(request)


SEES = ["completion", "tools", "vision"]
BLIND = ["completion", "tools"]


def chat_doc(**values) -> dict:
    return {
        "id": "ask",
        "name": "Ask",
        "root": "root",
        "groups": {
            "root": {
                "name": "Ask",
                "interface": {"inputs": [], "outputs": [sock("r", "string"), sock("m", "json")]},
                "nodes": [node("c", "ai.chat", values={"model": "tiny", **values}), OUT],
                "links": [link("c", "response", "out", "r"), link("c", "messages", "out", "m")],
            }
        },
    }


def run_doc(c, doc: dict) -> tuple[dict, list]:
    body = c.post("/api/run", json={"workflow": doc}).json()
    assert body["ok"], body
    events = wait_run(c, body["run"])
    result = next((e for e in events if e["type"] == "result"), {"outputs": {}})
    return result["outputs"], events


def test_a_picture_is_sent_as_it_is_or_made_to_fit(tmp_path):
    small = tmp_path / "small.png"
    small.write_bytes(picture(size=(40, 30)))
    images.for_model.cache_clear()
    assert images.for_model(small) == small.read_bytes()
    # Too big, it's scaled; WebP is made JPEG, and transparency keeps a PNG.
    big = tmp_path / "big.webp"
    big.write_bytes(picture(size=(4000, 1000), kind="WEBP"))
    with Image.open(io.BytesIO(images.for_model(big))) as made:
        assert (made.format, made.size) == ("JPEG", (images.MODEL_SIDE, 500))
    clear = tmp_path / "clear.webp"
    clear.write_bytes(picture((0, 0, 0, 0), (50, 50), "WEBP", "RGBA"))
    with Image.open(io.BytesIO(images.for_model(clear))) as made:
        assert made.format == "PNG" and made.mode == "RGBA"


def test_each_service_is_sent_pictures_its_own_way():
    png = base64.b64encode(picture()).decode()
    jpeg = base64.b64encode(picture(kind="JPEG")).decode()
    said = [{"role": "user", "content": "What's this?", "images": [png, jpeg]}]
    [m] = openai.sent(said)
    assert m["content"] == [
        {"type": "text", "text": "What's this?"},
        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{png}"}},
        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{jpeg}"}},
    ]
    _, [m] = anthropic.sent(said)
    assert m["content"][0] == {
        "type": "image",
        "source": {"type": "base64", "media_type": "image/png", "data": png},
    }
    assert m["content"][2] == {"type": "text", "text": "What's this?"}
    _, [m] = google.sent([{"role": "user", "content": "", "images": [jpeg]}])
    assert m["parts"] == [{"inline_data": {"mime_type": "image/jpeg", "data": jpeg}}]


def test_chat_sends_its_images_to_a_model_that_can_see(tmp_path, monkeypatch):
    model = Seeing(monkeypatch, {"tiny": SEES}, say("A red square"))
    with client(tmp_path) as c:
        ops = state(c).ops
        ref = ops.keep_image(picture(), "red.png")
        out, _ = run_doc(c, chat_doc(prompt="What's this?", images=[ref]))
        assert out["r"] == "A red square"
        # Ollama is sent the picture; the history keeps its reference.
        [sent] = model.requests[0]["messages"]
        assert base64.b64decode(sent["images"][0]) == picture()
        assert out["m"][0] == {"role": "user", "content": "What's this?", "images": [ref]}


def test_a_model_that_can_t_see_fails_saying_so(tmp_path, monkeypatch):
    model = Seeing(monkeypatch, {"tiny": BLIND})
    with client(tmp_path) as c:
        ref = state(c).ops.keep_image(picture(), "red.png")
        _, events = run_doc(c, chat_doc(prompt="What's this?", images=[ref]))
        [error] = [e for e in events if e["type"] == "node_error"]
        assert "tiny can't see pictures" in error["message"]
        assert model.requests == []


def test_an_empty_model_with_pictures_uses_the_default_vision_model(tmp_path, monkeypatch):
    model = Seeing(monkeypatch, {"tiny": BLIND, "eye": SEES}, say("Red"), say("Hi"))
    with client(tmp_path) as c:
        ops = state(c).ops
        ops.set_default_model("chat", "tiny")
        ops.set_default_model("vision", "eye")
        ref = ops.keep_image(picture(), "red.png")
        run_doc(c, chat_doc(model="", prompt="What's this?", images=[ref]))
        run_doc(c, chat_doc(model="", prompt="Hello"))
        assert [r["model"] for r in model.requests] == ["eye", "tiny"]


def test_a_tools_pictures_are_shown_after_its_result(tmp_path, monkeypatch):
    model = Seeing(monkeypatch, {"tiny": SEES}, call("load_image", path="red.png"), say("It's red"))
    with client(tmp_path) as c:
        ops = state(c).ops
        ops.paths.files.mkdir(parents=True, exist_ok=True)
        (ops.paths.files / "red.png").write_bytes(picture())
        out, _ = run_agent(c, [{"kind": "node", "ref": "image.load"}])
        [*_, result, shown] = model.requests[1]["messages"]
        ref = json.loads(result["content"])["Image"]
        assert result["role"] == "tool" and "images" not in result
        assert shown["role"] == "user" and ref in shown["content"]
        assert base64.b64decode(shown["images"][0]) == picture()
        # In the history, the result keeps the reference.
        assert out["h"][2]["images"] == [ref]


def test_a_chat_keeps_its_messages_pictures(tmp_path, monkeypatch):
    model = Seeing(monkeypatch, {"tiny": SEES}, say("Red"))
    with client(tmp_path) as c:
        agent = make_agent(c)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        up = c.post("/api/images?name=red.png", content=picture()).json()
        assert up["ref"].startswith("image:") and up["width"] == 4
        sent = c.post(f"/api/chats/{chat['id']}/send", json={"images": [up["ref"]]}).json()
        wait_run(c, sent["run"])
        done = reply_of(c, chat["id"], 2)
        assert done["messages_list"][0]["images"] == [up["ref"]]
        assert base64.b64decode(model.requests[0]["messages"][-1]["images"][0]) == picture()
        # A copy in the chat's folder, found after the cache's is gone.
        ops = state(c).ops
        ops.images.find(images.image_id(up["ref"]) or "").unlink()
        assert ops.image_file(up["ref"], ops.chat_images(chat["id"])).is_file()
        res = c.post(f"/api/chats/{chat['id']}/send", json={"text": " "})
        assert res.status_code == 400 and "say something" in res.text


def test_a_tool_call_finds_a_chat_s_picture_the_cache_let_go(tmp_path, monkeypatch):
    up: dict = {}
    model = Seeing(
        monkeypatch,
        {"tiny": SEES},
        say("Red"),
        lambda body: call("image_info", image=up["ref"]),
        say("4 wide"),
    )
    with client(tmp_path) as c:
        agent = make_agent(c, [{"kind": "node", "ref": "image.info"}])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        up.update(c.post("/api/images?name=red.png", content=picture()).json())
        first = c.post(f"/api/chats/{chat['id']}/send", json={"images": [up["ref"]]}).json()
        wait_run(c, first["run"])
        reply_of(c, chat["id"], 2)
        # Swept from the cache, it's in the chat's folder, and put back for the tool's nodes.
        ops = state(c).ops
        ops.images.find(images.image_id(up["ref"]) or "").unlink()
        sent = c.post(f"/api/chats/{chat['id']}/send", json={"text": "How wide?"}).json()
        wait_run(c, sent["run"])
        done = reply_of(c, chat["id"], 6)
        result = next(m for m in done["messages_list"] if m["role"] == "tool")
        assert json.loads(result["content"])["Width"] == 4, result
        assert ops.images.find(images.image_id(up["ref"]) or "").parent == ops.images.folder
    assert len(model.requests) == 3


def test_jig_s_model_sees_with_the_projector_downloaded_with_it(tmp_path, monkeypatch):
    a_hub(monkeypatch)
    ops = make_ops(tmp_path)
    asyncio.run(ops.pull_model(REPO, "Q4_K_M"))
    # The F16 one rather than the BF16, saved by the model's name.
    seeing = tmp_path / "data/models/llm/Qwen3-8B-Q4_K_M.mmproj.gguf"
    assert seeing.read_bytes() == PROJECTOR
    [m] = asyncio.run(ops.list_models("jig"))
    assert m["kinds"] == ["chat", "vision"]
    assert ops.runtime.load_args("Qwen3-8B-Q4_K_M")[-2:] == ["--mmproj", str(seeing)]
    asyncio.run(ops.delete_model("jig:Qwen3-8B-Q4_K_M"))
    assert not seeing.exists()


def test_listing_jig_s_models_finds_their_projectors_in_one_scan(tmp_path, monkeypatch):
    # Not a scan of the models folder for each model listed (F2bq).
    ops = make_ops(tmp_path)
    folder = ops.runtime.models_folder
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("Blind", "Seeing", "Seeing.mmproj"):
        (folder / f"{name}.gguf").write_bytes(b"not a model")
    scans = []
    listing = ops.runtime.models
    monkeypatch.setattr(ops.runtime, "models", lambda: scans.append(1) or listing())
    found = {m["name"]: m for m in asyncio.run(ops.list_models("jig"))}
    assert len(scans) == 1
    assert sorted(found) == ["Blind", "Seeing"]
    assert "vision" in found["Seeing"]["kinds"] and "vision" not in found["Blind"]["kinds"]
    assert ops.runtime.projector("Seeing") == folder / "Seeing.mmproj.gguf"


def test_a_model_had_without_its_projector_downloads_only_that(tmp_path, monkeypatch):
    a_hub(monkeypatch)
    ops = make_ops(tmp_path)
    asyncio.run(ops.pull_model(REPO, "Q4_K_M"))
    model = tmp_path / "data/models/llm/Qwen3-8B-Q4_K_M.gguf"
    seeing = tmp_path / "data/models/llm/Qwen3-8B-Q4_K_M.mmproj.gguf"
    seeing.unlink()
    made = model.stat().st_mtime_ns
    [row] = [m for m in asyncio.run(ops.browse_models(REPO))["models"] if m["have"]]
    assert row["vision_missing"]
    [listed] = asyncio.run(ops.local_models())["models"]
    assert "vision" not in listed["capabilities"]
    asyncio.run(ops.pull_model(REPO, "Q4_K_M"))
    assert seeing.read_bytes() == PROJECTOR and model.stat().st_mtime_ns == made
    [listed] = asyncio.run(ops.local_models())["models"]
    assert "vision" in listed["capabilities"]
    with pytest.raises(Invalid, match="already a model"):
        asyncio.run(ops.pull_model(REPO, "Q4_K_M"))


def test_a_behaviour_that_doesn_t_take_pictures_says_so(tmp_path, monkeypatch):
    from test_agents import AGENT_LINKS, behaviour, save

    Seeing(monkeypatch, {"tiny": SEES})
    with client(tmp_path) as c:
        agent = make_agent(c)
        doc = behaviour()
        doc["groups"]["root"]["links"] = [
            lk for lk in AGENT_LINKS if lk["from"] != ["in", "agent_images"]
        ]
        save(c, doc)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        ref = state(c).ops.keep_image(picture(), "red.png")
        res = c.post(f"/api/chats/{chat['id']}/send", json={"text": "Hi", "images": [ref]})
        assert res.status_code == 400 and "doesn't take pictures" in res.text
