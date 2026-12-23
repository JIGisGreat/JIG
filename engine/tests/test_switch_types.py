"""The switches' types (E102): every type a value can have, models and the image parts too,
the sockets all of the one Type picked, as Blender's Switch has them."""

from __future__ import annotations

import pytest
from helpers import OUT, group, link, node, sock, workflow
from test_lazy import RAN, REG, mark, run

from jig import Node, Output
from jig import node as node_decorator
from jig.compiler import compile_workflow
from jig.nodes import BUILTIN_MODULES
from jig.registry import Registry
from jig.types import BUILTIN_TYPES

RAN_PARTS: list[str] = []


@node_decorator("test.part")
class Part(Node):
    """A diffusion model's part, as Load Diffusion Model gives one, noting that it ran."""

    model = Output("diffusion_model")

    def run(self) -> dict:
        name = f"part{len(RAN_PARTS)}"
        RAN_PARTS.append(name)
        return {"model": {"file": f"diffusion_models/{name}.safetensors"}}


def registry() -> Registry:
    reg = Registry()
    for m in BUILTIN_MODULES:
        reg.register_module(m)
    reg.register(Part)
    return reg


def types_of(reg: Registry, node_type: str) -> list[str]:
    d = next(n for n in reg.descriptor()["nodes"] if n["id"] == node_type)
    return [o["value"] for o in d["properties"][0]["options"]]


@pytest.mark.parametrize(
    "node_type", ["logic.switch", "logic.index_switch", "logic.menu_switch", "logic.wait_for"]
)
def test_a_switch_is_of_every_type_but_any_and_menu(node_type):
    offered = types_of(REG, node_type)
    every = {t.id for t in BUILTIN_TYPES} - {"any", "enum"}
    assert set(offered) == every and len(offered) == len(every)
    # Blender's own first, in its order, as before; models and the image parts after.
    assert offered[:9] == [
        "float", "int", "bool", "vector2", "vector3", "vector4", "string", "colour", "image",
    ]  # fmt: skip
    assert {"model", "diffusion_model", "vae", "latent", "geometry", "media"} <= set(offered)


def test_a_switch_of_image_parts_runs_only_the_route_it_picks():
    RAN_PARTS.clear()
    reg = registry()
    root = group(
        [
            node("a", "test.part"),
            node("b", "test.part"),
            node(
                "s",
                "logic.switch",
                properties={"data_type": "diffusion_model"},
                values={"switch": True},
            ),
            OUT,
        ],
        [
            link("a", "model", "s", "false"),
            link("b", "model", "s", "true"),
            link("s", "output", "out", "r"),
        ],  # fmt: skip
        outputs=[sock("r", "diffusion_model")],
    )
    plan = compile_workflow(workflow({"root": root}), reg)
    assert plan.ok, plan.issues
    out, _ = run(plan)
    assert out == {"r": {"file": "diffusion_models/part0.safetensors"}} and len(RAN_PARTS) == 1
    # The sockets are all of its Type.
    assert plan.nodes["s"].outputs == {"output": "diffusion_model"}


def test_a_switch_of_models_gives_the_model_picked():
    root = group(
        [
            node(
                "s",
                "logic.switch",
                properties={"data_type": "model"},
                values={"switch": False, "false": "ollama:qwen3:8b", "true": "jig:other"},
            ),
            OUT,
        ],
        [link("s", "output", "out", "r")],
        outputs=[sock("r", "model")],
    )
    plan = compile_workflow(workflow({"root": root}), REG)
    assert plan.ok, plan.issues
    assert run(plan)[0] == {"r": "ollama:qwen3:8b"}


def test_a_saved_switch_of_an_earlier_type_loads_as_it_was():
    # Types were a list of thirteen before; a saved Switch names one of them, unchanged.
    RAN.clear()
    root = group(
        [
            mark("f"),
            mark("t"),
            node("s", "logic.switch", properties={"data_type": "string"}, values={"switch": True}),
            OUT,
        ],
        [
            link("f", "out", "s", "false"),
            link("t", "out", "s", "true"),
            link("s", "output", "out", "r"),
        ],  # fmt: skip
        outputs=[sock("r", "string")],
    )
    plan = compile_workflow(workflow({"root": root}), REG)
    assert plan.ok, plan.issues
    assert run(plan)[0] == {"r": "t"} and RAN == ["t"]
