"""Save Image given a list (E102): each image saved, numbered after File as If Exists' Number
numbers, by the same code (`files.numbered`); one image saved as it always was."""

from __future__ import annotations

import time

import pytest
from helpers import link, node, sock
from test_files import run_root
from test_images import picture

from jig import Node, Output, Registry
from jig import node as node_decorator
from jig.executor import NodeError
from jig.nodes import BUILTIN_MODULES

COUNT = {"n": 3}


@node_decorator("test.batch")
class Batch(Node):
    """COUNT's pictures as a list of paths, as VAE Decode's Images gives a list of pictures."""

    images = Output("image")

    def run(self) -> dict:
        return {"images": [f"in/{i}.png" for i in range(COUNT["n"])]}


REG = Registry()
for m in BUILTIN_MODULES:
    REG.register_module(m)
REG.register(Batch)
OUTPUTS = [sock("path", "string"), sock("paths", "json"), sock("image", "image")]


def save(tmp_path, n: int, **values):
    """Save Image of a batch of `n` into out/, its Path, Paths and Image."""
    COUNT["n"] = n
    pictures = tmp_path / "files" / "in"
    pictures.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        if not (pictures / f"{i}.png").exists():
            (pictures / f"{i}.png").write_bytes(picture((i % 256, 0, 0)))
    values = {"folder": "out", "file": "test_generation", "delimiter": "_", **values}
    out, _ = run_root(
        [node("batch", "test.batch"), node("save", "image.save", values=values)],
        [
            link("batch", "images", "save", "image"),
            *(link("save", k, "out", k) for k in ("path", "paths", "image")),
        ],
        OUTPUTS,
        tmp_path,
        registry=REG,
    )
    return out


def names(tmp_path) -> list[str]:
    return sorted(p.name for p in (tmp_path / "files" / "out").iterdir())


def test_a_list_saves_each_numbered_and_overwrite_names_them_the_same_again(tmp_path):
    out = save(tmp_path, 3)
    made = ["test_generation_001.png", "test_generation_002.png", "test_generation_003.png"]
    assert names(tmp_path) == made
    folder = tmp_path / "files" / "out"
    assert out["paths"] == [str(folder / m) for m in made]
    assert out["path"] == str(folder / made[0])
    assert out["image"] == [f"in/{i}.png" for i in range(3)]  # as given, to go on from
    save(tmp_path, 3)
    assert names(tmp_path) == made


def test_number_gives_a_list_the_next_free_numbers(tmp_path):
    save(tmp_path, 2, if_exists="number")
    save(tmp_path, 2, if_exists="number")
    assert names(tmp_path) == [f"test_generation_00{i}.png" for i in range(1, 5)]


def test_error_stops_at_a_list_file_thats_there(tmp_path):
    save(tmp_path, 2)
    with pytest.raises(NodeError, match="If Exists is Error"):
        save(tmp_path, 2, if_exists="error")


def test_a_list_of_one_is_numbered_and_an_empty_list_saves_nothing(tmp_path):
    out = save(tmp_path, 1)
    assert names(tmp_path) == ["test_generation_001.png"]
    assert out["paths"] == [out["path"]]
    out = save(tmp_path, 0)
    assert out["paths"] == [] and out["path"] == ""
    assert names(tmp_path) == ["test_generation_001.png"]


def test_one_image_is_saved_as_before(tmp_path):
    # Not numbered with Overwrite, and the first free name with Number, as before E102.
    files = tmp_path / "files"
    files.mkdir()
    (files / "a.png").write_bytes(picture())
    for if_exists in ("overwrite", "overwrite", "number"):
        out, _ = run_root(
            [
                node("load", "image.load", values={"path": "a.png"}),
                node("save", "image.save", values={"file": "b", "if_exists": if_exists}),
            ],
            [
                link("load", "image", "save", "image"),
                link("save", "path", "out", "path"),
                link("save", "paths", "out", "paths"),
            ],  # fmt: skip
            [sock("path", "string"), sock("paths", "json")],
            tmp_path,
        )
    assert sorted(p.name for p in files.iterdir()) == ["a.png", "b.001.png", "b.png"]
    assert out["paths"] == [out["path"]] == [str(files / "b.001.png")]


def test_a_long_list_saves_quickly(tmp_path):
    started = time.perf_counter()
    out = save(tmp_path, 200)
    took = time.perf_counter() - started
    assert len(out["paths"]) == 200 and names(tmp_path)[-1] == "test_generation_200.png"
    assert took < 10, took


def zone_save(tmp_path, result_type: str, n: int = 2):
    """Pictures through a For Each zone whose result item is `result_type`, its gathered
    list linked into Save Image after the zone."""
    COUNT["n"] = n
    pictures = tmp_path / "files" / "in"
    pictures.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        (pictures / f"{i}.png").write_bytes(picture((i % 256, 0, 0)))
    results = [{"id": "r", "name": "Result", "type": result_type}]
    return run_root(
        [
            node("batch", "test.batch"),
            node("fi", "logic.for_each_input", pair="fo"),
            node("fo", "logic.for_each_output", items={"results": results}),
            node("save", "image.save", values={"folder": "out", "file": "z", "delimiter": "_"}),
        ],
        [
            link("batch", "images", "fi", "list"),
            link("fi", "element", "fo", "r"),
            link("fo", "r", "save", "image"),
            link("save", "paths", "out", "paths"),
        ],
        [sock("paths", "json")],
        tmp_path,
        registry=REG,
    )


def test_a_for_each_zones_gathered_images_link_into_save_image(tmp_path):
    out, _ = zone_save(tmp_path, "image")
    assert names(tmp_path) == ["z_001.png", "z_002.png"]
    assert len(out["paths"]) == 2


def test_a_gathered_image_result_is_an_image_and_others_stay_json():
    from jig.registry.base import gathered_type

    assert gathered_type("image") == "image"
    assert {gathered_type(t) for t in ("any", "string", "float", "json", "media")} == {"json"}


def test_a_saved_for_each_with_an_any_result_keeps_its_json_link(tmp_path):
    # The old shape: an Any result is a JSON list. It still runs, and still doesn't link into
    # Save Image (which takes images, not JSON).
    with pytest.raises(AssertionError):
        zone_save(tmp_path, "any")
