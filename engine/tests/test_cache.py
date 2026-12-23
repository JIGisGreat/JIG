"""The result cache (docs/graph/execution/caching-and-live-runs.md#caching)."""

import json

from helpers import OUT, group, link, node, sock
from test_evaluation import compile_, registry, run, viewer_groups

from jig import Input, Node, Output, made, references
from jig import node as node_decorator
from jig.cache import ResultCache
from jig.tensors import Tensors

CALLS: list[str] = []


@node_decorator("test.counted")
class Counted(Node):
    text = Input(str)
    out = Output(str)

    def run(self, text):
        CALLS.append(text)
        self.ctx.stream("thinking…", "thinking")
        self.ctx.stream(text.upper())
        return {"out": text.upper()}


@node_decorator("test.uncached", cache=False)
class Uncached(Node):
    text = Input(str)
    out = Output(str)

    def run(self, text):
        CALLS.append(f"uncached:{text}")
        return {"out": text}


@node_decorator("test.listy")
class Listy(Node):
    n = Input(int)
    items = Output("json")

    def run(self, n):
        CALLS.append(f"listy:{n}")
        return {"items": list(range(n))}


@node_decorator("test.mutator")
class Mutator(Node):
    items = Input("json")
    out = Output("json")

    def run(self, items):
        items.append("changed")  # bad manners, but it mustn't corrupt the cache
        return {"out": items}


CREG = registry(Counted, Uncached, Listy, Mutator)


def counted(text="hi", suffix="!", via_uncached=False):
    first = "u" if via_uncached else "c"
    nodes = [
        node("c", "test.counted", values={"text": text}),
        node("j", "text.join", values={"b": suffix}),
        OUT,
    ]
    links = [link(first, "out", "j", "a"), link("j", "string", "out", "r")]
    if via_uncached:
        nodes.append(node("u", "test.uncached"))
        links.append(link("c", "out", "u", "text"))
    return compile_(
        {"root": group(nodes, links, outputs=[sock("r", "string")])},
        CREG,
    )


def test_finished_nodes_say_when_their_result_was_cached():
    cache = ResultCache()
    plan = compile_(viewer_groups(), viewer="g/m")
    _, events = run(plan, cache)
    finished = {e["node"]: e for e in events if e["type"] == "node_finished"}
    assert finished["g/m"].get("stored") and not finished["g/m"].get("cached")
    _, events = run(plan, cache)
    finished = {e["node"]: e for e in events if e["type"] == "node_finished"}
    assert finished["g/m"].get("cached") and not finished["g/m"].get("stored")


def test_unchanged_nodes_reuse_their_results():
    CALLS.clear()
    cache = ResultCache()
    assert run(counted(), cache)[0] == {"r": "HI!"}
    # Changing a downstream value doesn't run the upstream node again.
    outputs, events = run(counted(suffix="?"), cache)
    assert outputs == {"r": "HI?"} and CALLS == ["hi"]
    finished = {e["node"]: e for e in events if e["type"] == "node_finished"}
    assert finished["c"].get("cached") is True and "cached" not in finished["j"]
    # Its streamed text is shown again, per channel.
    streams = [(e["channel"], e["text"]) for e in events if e["type"] == "node_stream"]
    assert streams == [("thinking", "thinking…"), ("text", "HI")]
    # A different input misses.
    run(counted(text="yo"), cache)
    assert CALLS == ["hi", "yo"]


def test_without_a_cache_or_with_cache_off_everything_runs():
    CALLS.clear()
    cache = ResultCache()
    run(counted())
    run(counted())
    assert CALLS == ["hi", "hi"]
    run(counted(), cache)
    run(counted(), cache, "refresh")  # a fresh run…
    assert CALLS == ["hi", "hi", "hi", "hi"]
    _, events = run(counted(), cache)  # …which still stored its result
    assert CALLS == ["hi", "hi", "hi", "hi"]
    assert any(e.get("cached") for e in events)
    cache.clear()
    run(counted(), cache, "off")  # off neither reads nor stores
    assert len(cache) == 0 and CALLS == ["hi"] * 5


def test_uncached_nodes_always_run_and_downstream_keys_on_their_values():
    CALLS.clear()
    cache = ResultCache()
    run(counted(via_uncached=True), cache)
    run(counted(via_uncached=True, suffix="?"), cache)
    # Counted was reused; the uncached node ran both times.
    assert CALLS == ["hi", "uncached:HI", "uncached:HI"]


def test_cached_values_are_copies():
    CALLS.clear()
    cache = ResultCache()
    plan = compile_(
        {
            "root": group(
                [node("l", "test.listy", values={"n": 2}), node("m", "test.mutator"), OUT],
                [link("l", "items", "m", "items"), link("m", "out", "out", "r")],
                outputs=[sock("r", "json")],
            )
        },
        CREG,
    )
    assert run(plan, cache)[0] == {"r": [0, 1, "changed"]}
    # Listy's cached list wasn't changed by Mutator, and neither was Mutator's own result.
    assert run(plan, cache)[0] == {"r": [0, 1, "changed"]}
    assert CALLS == ["listy:2"]


def test_cache_drops_least_recently_used_entries():
    cache = ResultCache(max_bytes=40)
    for i in range(5):
        assert cache.put(f"k{i}", {"v": "x" * 10}, {})
    assert len(cache) <= 3 and cache.size <= 40
    assert cache.get("k4") is not None and cache.get("k0") is None
    assert not cache.put("big", {"v": "x" * 100}, {})
    assert not cache.put("odd", {"v": object()}, {})
    cache.clear()
    assert len(cache) == 0 and cache.size == 0


def _tensor(store, data: bytes) -> str:
    """Keep `data` as a tensor's file, returning its reference."""
    found = references.content_id(data)
    store.folder.mkdir(parents=True, exist_ok=True)
    store.write(store.folder / f"{found}.safetensors", data)
    return f"tensor:{found}"


def test_cache_counts_the_files_its_entries_name(tmp_path):
    """A pass's files count toward the cache's size (H112), so entries naming large files go
    as those files grow, not only as their JSON does; a file named twice counts once."""
    store = Tensors(tmp_path / "tensors")
    cache = ResultCache(max_bytes=1000, file_size=lambda r: store.size(r.split(":", 1)[1]))
    a, b, c = (_tensor(store, bytes([n]) * 400) for n in range(3))
    assert cache.put("k1", {"t": a}, {}) and cache.put("k2", {"t": a}, {})
    json_size = len(json.dumps({"t": a}))
    assert cache.size == 2 * json_size + 400  # `a` counted once for both
    assert cache.put("k3", {"t": b}, {})
    assert len(cache) == 3
    # `c` pushes past 1000: k1 goes, but `a` is still k2's, so k2 goes too.
    assert cache.put("k4", {"t": c}, {})
    assert cache.get("k1") is None and cache.get("k2") is None
    assert cache.get("k3") is not None and cache.get("k4") is not None
    assert cache.size == 2 * json_size + 800
    # An entry whose new file alone is past the limit isn't kept, and leaves nothing counted.
    huge = _tensor(store, b"h" * 2000)
    assert not cache.put("k5", {"t": huge}, {})
    assert len(cache) == 0 and cache.size == 0


def test_a_file_named_twice_is_kept_while_one_entry_names_it(tmp_path):
    store = Tensors(tmp_path / "tensors")
    cache = ResultCache(file_size=lambda r: store.size(r.split(":", 1)[1]))
    passes = made.Made()
    with passes.making():
        shared = _tensor(store, b"s" * 300)
        alone = _tensor(store, b"a" * 200)
    cache.put("k1", {"t": shared}, {})
    cache.put("k2", {"t": [shared, alone]}, {})
    assert (
        cache.size == len(json.dumps({"t": shared})) + len(json.dumps({"t": [shared, alone]})) + 500
    )
    cache.discard("k2")  # as if evicted: `shared` is still k1's
    assert cache.size == len(json.dumps({"t": shared})) + 300
    mine = {p.name[:16] for p in passes.paths}
    assert passes.let_go(cache.naming(mine)) == 1  # `alone` goes, `shared` stays
    assert store.find(shared.split(":", 1)[1]) is not None
    assert store.find(alone.split(":", 1)[1]) is None
    passes.hand_to(None)  # what's left is the sweep's, as at a zone's end
    cache.discard("k1")
    assert cache.size == 0
