"""A container's output (docs/editors/containers/logs-and-console.md#logs): Docker's multiplexed
stream and a TTY's raw one read into lines, frames split anywhere across chunks; read whole as Read
Container Logs reads it, kept to about 512 KB; and followed while a window shows it, one stream
however many windows do, again when the container starts again, closed when none does. Every request
reaches the stand-in (`docker_api.py`)."""

from __future__ import annotations

import asyncio
import time
from typing import Any

from docker_api import DB, WEB, event, ok
from docker_api import stand_in as stand_in
from helpers import make_ops
from test_container_watch import soon
from test_operations import client, one

from jig.containers import logs
from jig.operations import container_logs, container_watch


def frame(kind: int, payload: bytes) -> bytes:
    return bytes([kind, 0, 0, 0]) + len(payload).to_bytes(4, "big") + payload


def read_all(chunks: list[bytes], tty: bool = False) -> list[logs.Line]:
    frames, lines = logs.Frames(tty), logs.Lines()
    out = [ln for c in chunks for s, data in frames.feed(c) for ln in lines.feed(s, data)]
    return out + lines.end()


def test_frames_are_read_however_the_chunks_split_them():
    at = "2026-11-27T10:00:01.5Z"
    data = (
        frame(1, f"{at} hello\n".encode())
        + frame(2, f"{at} oh no\r\n".encode())
        + frame(1, f"{at} half a ".encode())
        + frame(1, b"line\n")
        + frame(1, "2026-11-27T10:00:02Z café ☕\n".encode())
    )
    whole = read_all([data])
    assert whole == [
        ("stdout", "2026-11-27T10:00:01.500000000Z", "hello"),
        ("stderr", "2026-11-27T10:00:01.500000000Z", "oh no"),
        ("stdout", "2026-11-27T10:00:01.500000000Z", "half a line"),
        ("stdout", "2026-11-27T10:00:02.000000000Z", "café ☕"),
    ]
    # A byte at a time, and every place it could be cut in two: headers, bodies, characters.
    assert read_all([data[i : i + 1] for i in range(len(data))]) == whole
    for cut in range(1, len(data)):
        assert read_all([data[:cut], data[cut:]]) == whole


def test_a_tty_is_all_stdout_and_a_line_unended_is_kept_to_the_end():
    data = b"2026-11-27T10:00:01Z one\n2026-11-27T10:00:02Z two\nno time, no end"
    assert read_all([data[:9], data[9:30], data[30:]], tty=True) == [
        ("stdout", "2026-11-27T10:00:01.000000000Z", "one"),
        ("stdout", "2026-11-27T10:00:02.000000000Z", "two"),
        ("stdout", "", "no time, no end"),
    ]
    # One past the longest is cut, held no longer.
    long = read_all([frame(1, b"x" * (logs.MAX_LINE + 10))])
    assert len(long) == 1 and len(long[0][2]) == logs.MAX_LINE + 1


def test_times_are_given_alike_and_as_docker_takes_them():
    assert logs.stamp("2026-11-27T10:00:01.123456789123Z") == "2026-11-27T10:00:01.123456789Z"
    assert logs.stamp("2026-11-27T05:00:01-05:00") == "2026-11-27T10:00:01.000000000Z"
    assert logs.stamp("hello") == ""
    assert logs.unix("2026-11-27T10:00:01.000000500Z") == "1795773601.000000500"
    assert logs.since_of("2026-11-27T10:00:01Z") == "1795773601.000000000"
    assert logs.since_of("") == ""
    now = logs.datetime(2026, 11, 27, 10, 0, 1, tzinfo=logs.UTC)
    assert logs.since_of("10m", now) == "1795773001.000000000"


def test_only_true_duplicates_are_passed_over():
    seen = logs.Seen(4.0, most=3)
    later = ("stdout", "2026-11-27T10:00:02.000000000Z", "later")
    # Stamped apart: stderr's earlier line coming after stdout's later one is new.
    earlier = ("stderr", "2026-11-27T10:00:01.500000000Z", "earlier")
    same_time = ("stdout", "2026-11-27T10:00:02.000000000Z", "same time, other text")
    assert [seen.fresh(x) for x in (later, earlier, same_time)] == [True, True, True]
    assert seen.last == later[1]
    # Read again, as a stream started again over its last lines gives them: passed over.
    assert not seen.fresh(later) and not seen.fresh(earlier)
    assert seen.fresh(("stdout", "", "no time")) and seen.fresh(("stdout", "", "no time"))
    # Kept only within the window, and at most `most`.
    assert seen.fresh(("stdout", "2026-11-27T10:00:07.000000000Z", "much later"))
    assert seen.keys == {("stdout", "2026-11-27T10:00:07.000000000Z", "much later")}
    for i in range(5):
        seen.fresh(("stdout", f"2026-11-27T10:00:07.00000000{i}Z", "x"))
    assert len(seen.keys) == 3


def test_interleaved_streams_lose_nothing_and_repeat_nothing(tmp_path, docker, monkeypatch):
    monkeypatch.setattr(container_logs, "FLUSH", 0.01)
    monkeypatch.setattr(container_watch, "BACKOFF", (0.0,))
    ops = make_ops(tmp_path)
    seen: list[dict[str, Any]] = []
    ops.listeners.add(seen.append)
    now = time.time_ns()

    async def go():
        ops.containers_shown("w", False, [], [WEB])
        await soon(lambda: docker.log_feeds.get(WEB))
        docker.write("web", "out later", ns=now)
        docker.write("web", "err earlier", "stderr", ns=now - 300_000_000)
        docker.write("web", "out last", ns=now + 1000)
        await soon(lambda: texts(seen) == ["out later", "err earlier", "out last"])
        # Stopped and started: read again from before its last line, nothing sent twice.
        stopped(docker)
        await soon(lambda: logged(seen)[-1].get("state") == "stopped")
        docker.containers[WEB]["State"] = "running"
        docker.events.put_nowait(event("container", "start", WEB, "web"))
        await soon(lambda: docker.log_streams == 2)
        docker.write("web", "after")
        await soon(lambda: texts(seen)[-1:] == ["after"])
        assert texts(seen) == ["out later", "err earlier", "out last", "after"]
        await ops.stop_containers()

    asyncio.run(go())


def test_the_output_so_far_is_read_and_kept_to_512_kb(tmp_path, docker):
    for i in range(5):
        docker.write("web", f"out {i}")
    docker.write("web", "trouble", "stderr")
    c = client(tmp_path)
    got = ok(c.get(f"/api/containers/containers/{WEB}/logs", params={"tail": 3}))
    assert [ln[2] for ln in got["lines"]] == ["out 3", "out 4", "trouble"]
    assert got["lines"][-1][0] == "stderr" and got["lines"][-1][1].endswith("Z")
    assert got["name"] == "web" and got["running"] and not got["tty"] and not got["truncated"]
    only = ok(c.get("/api/containers/containers/web/logs", params={"stdout": False}))
    assert [ln[2] for ln in only["lines"]] == ["trouble"]
    assert "timestamps=1" in docker.seen[-1] and "follow=0" in docker.seen[-1]

    # A TTY's is all stdout.
    docker.tty.add(DB)
    docker.write("db", "tty line", "stderr")
    db = ok(c.get("/api/containers/containers/db/logs"))
    assert db["tty"] and db["lines"][0][0] == "stdout" and not db["running"]

    assert c.get("/api/containers/containers/nothing/logs").status_code == 404
    bad = c.get("/api/containers/containers/web/logs", params={"since": "soon"})
    assert bad.status_code == 400 and "isn't a time" in bad.json()["detail"]

    # A lot of output: 100,000 lines are read in a moment, keeping the last 512 KB or so.
    for i in range(100_000):
        docker.write("web", f"line {i:06d} " + "x" * 80)
    started = time.perf_counter()
    big = ok(c.get("/api/containers/containers/web/logs", params={"tail": 0}))
    took = time.perf_counter() - started
    kept = sum(logs.size_of(tuple(ln)) for ln in big["lines"])
    assert big["truncated"] and kept <= logs.MAX_BYTES and len(big["lines"]) > 3000
    assert big["lines"][-1][2].startswith("line 099999")
    assert took < 5.0, took


def test_the_node_reads_through_the_same_operation(tmp_path, docker):
    docker.write("web", "ready")
    docker.write("web", "warning", "stderr")
    with client(tmp_path) as c:
        text = one(c, "system.read_container_logs", {"container": "web"}, "text", "string")
        assert text["outputs"]["r"] == "ready\nwarning"
        lines = one(c, "system.read_container_logs", {"container": "web"}, "lines", "json")
        assert [ln["stream"] for ln in lines["outputs"]["r"]] == ["stdout", "stderr"]
        values = {"container": "web", "stdout": False}
        err = one(c, "system.read_container_logs", values, "text", "string")
        assert err["outputs"]["r"] == "warning"
        missing = one(c, "system.read_container_logs", {"container": "x"}, "text", "string")
        assert "There's no container x" in missing["outputs"]["error"]


def test_colours_are_kept_for_the_editor_and_dropped_for_the_node(tmp_path, docker):
    coloured = "\x1b[90m11:44AM\x1b[0m \x1b[32mINF\x1b[0m \x1b]0;title\x07starting\x1b[2K"
    docker.write("web", coloured, "stderr")
    with client(tmp_path) as c:
        raw = ok(c.get("/api/containers/containers/web/logs"))
        assert raw["lines"][0][2] == coloured
        plain = ok(c.get("/api/containers/containers/web/logs", params={"plain": True}))
        assert plain["lines"][0][2] == "11:44AM INF starting"
        text = one(c, "system.read_container_logs", {"container": "web"}, "text", "string")
        assert text["outputs"]["r"] == "11:44AM INF starting"
        lines = one(c, "system.read_container_logs", {"container": "web"}, "lines", "json")
        assert lines["outputs"]["r"][0]["text"] == "11:44AM INF starting"


def test_every_escape_and_control_character_but_tab_is_dropped():
    assert logs.plain("a\tb") == "a\tb"
    assert logs.plain("\x1b[38;5;196mred\x1b[m \x1b(Bok\x1b[1A\x07") == "red ok"
    assert logs.plain("\x1b]8;;https://x.ca\x1b\\link\x1b]8;;\x1b\\") == "link"
    assert logs.plain("cut\x1b]0;unended") == "cut"
    assert logs.plain("lone\x1b") == "lone"


def test_it_is_kept_to_this_machine(tmp_path, docker):
    r = client(tmp_path, {"JIG_HOST": "0.0.0.0"}).get("/api/containers/containers/web/logs")
    assert r.status_code == 503 and "JIG_CONTAINERS=1" in r.json()["detail"]
    ops = make_ops(tmp_path)
    ops.__dict__["_containers_rule"] = (False, "off")

    async def go():
        ops.containers_shown("w", False, [], [WEB])
        assert ops._container_logs == {} and ops._container_watch.events is None
        await ops.stop_containers()

    asyncio.run(go())
    assert docker.seen == []


def logged(seen: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [e["logs"] for e in seen if e.get("what") == "containers" and "logs" in e]


def texts(seen: list[dict[str, Any]]) -> list[str]:
    return [ln[2] for got in logged(seen) for ln in got.get("lines", [])]


def test_it_is_followed_once_while_shown_and_again_when_it_starts(tmp_path, docker, monkeypatch):
    monkeypatch.setattr(container_logs, "FLUSH", 0.01)
    monkeypatch.setattr(container_watch, "BACKOFF", (0.0,))
    docker.log_chunk = 5
    ops = make_ops(tmp_path)
    seen: list[dict[str, Any]] = []
    ops.listeners.add(seen.append)

    async def go():
        ops.containers_shown("w1", False, [], [WEB])
        ops.containers_shown("w2", True, [], [WEB])
        await soon(lambda: docker.log_feeds.get(WEB))
        await soon(lambda: {"id": WEB, "state": "running", "name": "web"} in logged(seen))
        docker.write("web", "first")
        docker.write("web", "oops", "stderr")
        await soon(lambda: texts(seen) == ["first", "oops"])
        # One stream however many windows show it, the events followed for when it restarts.
        assert docker.log_streams == 1 and docker.streams == 1
        batch = next(e for e in logged(seen) if e.get("lines"))
        assert [ln[0] for ln in batch["lines"]] == ["stdout", "stderr"] and batch["skipped"] == 0

        # Stopped: said, and followed again once it starts, nothing said twice.
        stopped(docker)
        await soon(lambda: logged(seen)[-1].get("state") == "stopped")
        docker.containers[WEB]["State"] = "running"
        docker.write("web", "while it started")
        docker.events.put_nowait(event("container", "start", WEB, "web"))
        await soon(lambda: docker.log_streams == 2)
        docker.write("web", "after")
        await soon(lambda: texts(seen)[-1:] == ["after"])
        assert texts(seen) == ["first", "oops", "while it started", "after"]

        # Closed once no window shows it.
        ops.containers_shown("w1", False, [], [])
        assert WEB in ops._container_logs
        ops.containers_shown("w2", False, [], [])
        await soon(lambda: not docker.log_feeds.get(WEB))
        assert ops._container_logs == {} and ops._container_watch.events is None

        # Removed while shown: said so.
        ops.containers_shown("w1", False, [], [WEB])
        await soon(lambda: docker.log_feeds.get(WEB))
        del docker.containers[WEB]
        docker.end_logs(WEB)
        await soon(lambda: logged(seen)[-1] == {"id": WEB, "state": "gone"})
        await ops.stop_containers()

    asyncio.run(go())
    # Nothing of the container's output reached JIG's own log.
    assert not any("oops" in str(e) for e in ops.log.entries)


def stopped(docker) -> None:
    docker.containers[WEB]["State"] = "exited"
    docker.end_logs(WEB)


def test_a_flood_is_sent_in_batches_of_about_128_kb(tmp_path, docker, monkeypatch):
    monkeypatch.setattr(container_logs, "FLUSH", 0.05)
    ops = make_ops(tmp_path)
    seen: list[dict[str, Any]] = []
    ops.listeners.add(seen.append)

    async def go():
        ops.containers_shown("w", False, [], [WEB])
        await soon(lambda: docker.log_feeds.get(WEB))
        for i in range(100_000):
            docker.write("web", f"line {i:06d} " + "x" * 80)
        await soon(lambda: texts(seen)[-1:] == ["line 099999 " + "x" * 80], 10.0)
        await ops.stop_containers()

    asyncio.run(go())
    batches = [e for e in logged(seen) if e.get("lines")]
    sizes = [sum(logs.size_of(tuple(ln)) for ln in b["lines"]) for b in batches]
    assert max(sizes) <= container_logs.MAX_MESSAGE
    # What a batch couldn't hold is counted, never kept.
    sent = sum(len(b["lines"]) for b in batches)
    assert sent + sum(b["skipped"] for b in batches) == 100_000
