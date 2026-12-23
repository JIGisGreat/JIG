"""The Ollama client and nodes."""

import json

import httpx2 as httpx
import pytest
from helpers import link, node, run_root, sock

from jig.executor import NodeError
from jig.providers import ollama
from jig.settings import ollama_url


def fake_ollama(handler):
    """Route Ollama requests to `handler(request) -> httpx.Response`."""
    return httpx.MockTransport(handler)


def ndjson(*chunks):
    return httpx.Response(200, content="".join(json.dumps(c) + "\n" for c in chunks).encode())


@pytest.fixture
def ollama_server(monkeypatch):
    requests = []

    def install(handler):
        def record(request):
            requests.append(request)
            return handler(request)

        monkeypatch.setattr(ollama, "TRANSPORT", fake_ollama(record))
        return requests

    return install


# The Options a test sets, picked (docs/ai/models/nodes.md#options).
OPTION_TYPES = {
    "temperature": "float",
    "top_k": "int",
    "max_tokens": "int",
    "context_length": "int",
    "stop": "string",
    "effort": "enum",
    "mirostat": "enum",
    "logit_bias": "string",
    "repeat_last_n": "int",
    "typical_p": "float",
}


def chat_nodes(**values):
    picked = [{"id": k, "name": k, "type": OPTION_TYPES[k]} for k in values if k in OPTION_TYPES]
    return [
        node(
            "c",
            "ai.chat",
            values={"model": "tiny", "prompt": "Hi", "system": "Be brief", **values},
            items={"options": picked},
        )
    ]


CHAT_LINKS = [
    link("c", "response", "out", "r"),
    link("c", "thinking", "out", "t"),
    link("c", "messages", "out", "m"),
]


CHAT_OUTS = [sock("r", "string"), sock("t", "string"), sock("m", "messages")]


def test_chat_sends_the_options_picked_as_ollama_names_them(tmp_path, ollama_server):
    """docs/ai/models/nodes.md#options: an integer at 0 and an empty stop text aren't sent, nor are
    llama.cpp's own, nor typical_p, which Ollama deprecates; Effort is how a model that thinks
    in levels thinks, with Thinking on."""
    requests = ollama_server(
        lambda r: ndjson({"message": {"role": "assistant", "content": "Hi"}, "done": True})
    )
    picked = {
        "temperature": 0.3,
        "top_k": 0,
        "stop": "END\n\nSTOP",
        "effort": "high",
        "mirostat": "2",
        "logit_bias": "hello: -2",
        "repeat_last_n": 32,
        "typical_p": 0.9,
    }
    run_root(chat_nodes(thinking=True, **picked), CHAT_LINKS, CHAT_OUTS, tmp_path)
    run_root(chat_nodes(stop="", effort="low"), CHAT_LINKS, CHAT_OUTS, tmp_path)
    first, second = (json.loads(r.content) for r in requests)
    assert first["options"] == {"temperature": 0.3, "stop": ["END", "STOP"], "repeat_last_n": 32}
    assert first["think"] == "high"
    assert "options" not in second and second["think"] is False


def test_a_logit_bias_it_can_t_read_fails_the_node(tmp_path, ollama_server):
    ollama_server(
        lambda r: ndjson({"message": {"role": "assistant", "content": "Hi"}, "done": True})
    )
    with pytest.raises(NodeError, match="Logit Bias's line 'hello -2'"):
        run_root(chat_nodes(logit_bias="hello: 3\nhello -2"), CHAT_LINKS, CHAT_OUTS, tmp_path)


@pytest.mark.parametrize(
    ("value", "url"),
    [
        (None, "http://127.0.0.1:11434"),
        ("", "http://127.0.0.1:11434"),
        ("0.0.0.0", "http://127.0.0.1:11434"),
        ("gpu-box", "http://gpu-box:11434"),
        ("gpu-box:9000", "http://gpu-box:9000"),
        ("http://ollama.lan", "http://ollama.lan"),
        ("https://ollama.lan/", "https://ollama.lan"),
        ("http://[::1]:11434", "http://[::1]:11434"),
    ],
)
def test_ollama_host_is_read_like_ollama_does(value, url):
    assert ollama_url(value) == url


def test_ollama_chat_streams_and_returns_history(tmp_path, ollama_server):
    requests = ollama_server(
        lambda r: ndjson(
            {"message": {"role": "assistant", "content": "", "thinking": "hmm"}, "done": False},
            {"message": {"role": "assistant", "content": "Hel"}, "done": False},
            {"message": {"role": "assistant", "content": "lo"}, "done": False},
            {"message": {"role": "assistant", "content": ""}, "done": True, "done_reason": "stop"},
        )
    )
    out, events = run_root(
        chat_nodes(seed=7, max_tokens=50, thinking="off"), CHAT_LINKS, CHAT_OUTS, tmp_path
    )
    assert out == {
        "r": "Hello",
        "t": "hmm",
        "m": [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello"}],
    }
    streamed = [(e["channel"], e["text"]) for e in events if e["type"] == "node_stream"]
    assert streamed == [("thinking", "hmm"), ("text", "Hel"), ("text", "lo")]

    body = json.loads(requests[0].content)
    assert str(requests[0].url) == "http://ollama.test:11434/api/chat"
    assert body["model"] == "tiny" and body["stream"] is True and body["think"] is False
    assert body["messages"][0] == {"role": "system", "content": "Be brief"}
    # Options not picked aren't sent, so the model's own apply.
    assert body["options"] == {"seed": 7, "num_predict": 50}


def test_ollama_chat_moves_think_tags_out_of_the_answer(tmp_path, ollama_server):
    ollama_server(
        lambda r: ndjson(
            {"message": {"content": "<think>\nplan\n</think>\n\nAnswer"}, "done": True}
        )
    )
    out, _ = run_root(chat_nodes(), CHAT_LINKS, CHAT_OUTS, tmp_path)
    assert out["r"] == "Answer" and out["t"] == "plan"


def test_ollama_chat_thinks_only_when_asked_and_supported(tmp_path, ollama_server):
    def server(r):
        if json.loads(r.content).get("think"):
            return httpx.Response(400, json={"error": '"tiny" does not support thinking'})
        return ndjson({"message": {"content": "ok"}, "done": True})

    requests = ollama_server(server)
    out, _ = run_root(chat_nodes(), CHAT_LINKS, CHAT_OUTS, tmp_path)
    assert out["r"] == "ok" and json.loads(requests[0].content)["think"] is False

    requests.clear()
    out, _ = run_root(chat_nodes(thinking=True), CHAT_LINKS, CHAT_OUTS, tmp_path)
    assert out["r"] == "ok"
    assert [json.loads(r.content).get("think") for r in requests] == [True, None]


def test_ollama_chat_takes_a_string_as_history(tmp_path, ollama_server):
    requests = ollama_server(lambda r: ndjson({"message": {"content": "ok"}, "done": True}))
    run_root(
        [*chat_nodes(prompt="", system=""), node("s", "input.string", values={"string": "Q"})],
        [link("s", "string", "c", "history"), *CHAT_LINKS],
        CHAT_OUTS,
        tmp_path,
    )
    assert json.loads(requests[0].content)["messages"] == [{"role": "user", "content": "Q"}]


def test_ollama_chat_fails_when_the_prompt_doesn_t_fit(tmp_path, ollama_server):
    # N1c: Ollama cuts the start of a prompt bigger than the window without a word.
    def server(r):
        if r.url.path == "/api/ps":
            return httpx.Response(200, json={"models": [{"name": "tiny", "context_length": 4096}]})
        return ndjson({"message": {"content": "ok"}, "done": True})

    requests = ollama_server(server)
    long = "word " * 4000
    with pytest.raises(NodeError, match="more than its Context Length of 2,048"):
        run_root(chat_nodes(prompt=long, context_length=2048), CHAT_LINKS, CHAT_OUTS, tmp_path)
    assert requests == []
    with pytest.raises(NodeError, match="more than the 4,096 Ollama gives it .* to 8,192$"):
        run_root(chat_nodes(prompt=long), CHAT_LINKS, CHAT_OUTS, tmp_path)
    out, _ = run_root(chat_nodes(prompt=long, context_length=8192), CHAT_LINKS, CHAT_OUTS, tmp_path)
    assert out["r"] == "ok"


def test_ollama_errors_are_readable(tmp_path, ollama_server):
    ollama_server(lambda r: httpx.Response(404, json={"error": "model 'nope' not found"}))
    with pytest.raises(NodeError, match="isn't installed in Ollama. Pull it"):
        run_root(chat_nodes(model="nope"), CHAT_LINKS, CHAT_OUTS, tmp_path)

    def down(request):
        raise httpx.ConnectError("refused", request=request)

    ollama_server(down)
    with pytest.raises(NodeError, match="Can't reach Ollama at http://ollama.test:11434"):
        run_root(chat_nodes(), CHAT_LINKS, CHAT_OUTS, tmp_path)

    ollama_server(lambda r: httpx.Response(403, html="<html>Forbidden</html>"))
    with pytest.raises(NodeError, match=r"http://ollama.test:11434 responded 403 Forbidden$"):
        run_root(chat_nodes(), CHAT_LINKS, CHAT_OUTS, tmp_path)

    with pytest.raises(NodeError, match="Choose a model, or set a default chat model in"):
        run_root(chat_nodes(model=" "), CHAT_LINKS, CHAT_OUTS, tmp_path)


def test_a_reply_that_drops_mid_stream_says_so(tmp_path, ollama_server):
    # Cut mid-line it gave a raw JSONDecodeError, and reset after a full line "Can't reach
    # Ollama … Is Ollama running?" though it had answered.
    def cut(r):
        return httpx.Response(200, content=b'{"message": {"content": "Hel"}}\n{"message": {"con')

    ollama_server(cut)
    with pytest.raises(NodeError, match="The connection to Ollama dropped mid-reply"):
        run_root(chat_nodes(), CHAT_LINKS, CHAT_OUTS, tmp_path)

    async def then_reset():
        yield b'{"message": {"content": "Hel"}}\n'
        raise httpx.ReadError("Connection reset by peer")

    ollama_server(lambda r: httpx.Response(200, content=then_reset()))
    with pytest.raises(NodeError, match=r"dropped mid-reply \(ReadError\)"):
        run_root(chat_nodes(), CHAT_LINKS, CHAT_OUTS, tmp_path)
