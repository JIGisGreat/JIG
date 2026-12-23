"""Blender's jobs (docs/nodes/geometry/files.md#blenders-jobs): the default workflows Render with
Blender, Export with Blender and Run Script in Blender, over Run Command. A stand-in for Blender
runs each one's job as Blender would, against a `bpy` of its own, so no Blender is needed."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest
from helpers import state
from test_import_export import client

from jig import geometry
from jig.compiler import compile_workflow
from jig.document import Workflow
from jig.registry import default_registry

SHIPPED = Path(__file__).parents[1] / "jig" / "defaults" / "workflows"

# Blender as its command line runs a --python-expr, with a bpy that records what it's asked and
# writes what Blender would: frames as `frame_path` names them, and the exports as a triangle.
STAND_IN = """
import json, os, sys, types
from pathlib import Path

here = Path(__file__).parent
calls = []
args = sys.argv[1:]
assert args[:3] == ["--background", "--python-exit-code", "1"], args
expr = args[args.index("--python-expr") + 1]


def record(name, **kw):
    calls.append([name, kw])
    (here / "calls.json").write_text(json.dumps(calls))


def frame_path(frame):
    base = scene.render.filepath
    n = base.count("#")
    named = base.replace("#" * n, str(frame).zfill(n)) if n else base + str(frame).zfill(4)
    return named + ".png"


def render(animation):
    record("render", start=scene.frame_start, end=scene.frame_end, device=scene.cycles.device)
    for f in range(scene.frame_start, scene.frame_end + 1):
        Path(frame_path(f)).parent.mkdir(parents=True, exist_ok=True)
        Path(frame_path(f)).write_bytes(b"png")


def exporter(name):
    def export(filepath, **kw):
        record(name, filepath=filepath, **kw)
        Path(filepath).write_bytes((here / ("cube" + Path(filepath).suffix)).read_bytes())
    return export


class Cycles:
    # Cycles' preferences on a computer with one GPU, by CUDA, which no device uses yet.

    def __init__(self):
        self.kind = "NONE"
        self.gpu = types.SimpleNamespace(name="Card", type="CUDA", use=False)

    @property
    def compute_device_type(self):
        return self.kind

    @compute_device_type.setter
    def compute_device_type(self, kind):
        if kind not in ("NONE", "CUDA", "HIP"):
            raise TypeError(kind)
        self.kind = kind

    def get_devices_for_type(self, kind):
        return [self.gpu] if kind == "CUDA" else []


scene = types.SimpleNamespace(
    render=types.SimpleNamespace(filepath="", frame_path=frame_path, engine="CYCLES"),
    cycles=types.SimpleNamespace(device="CPU"),
    frame_start=1,
    frame_end=1,
)
bpy = types.ModuleType("bpy")
preferences = types.SimpleNamespace(
    addons={"cycles": types.SimpleNamespace(preferences=Cycles())}
)
bpy.context = types.SimpleNamespace(scene=scene, preferences=preferences)
bpy.data = types.SimpleNamespace(objects={"Cube": 1, "Light": 2})
bpy.ops = types.SimpleNamespace(
    wm=types.SimpleNamespace(
        open_mainfile=lambda filepath: record("open", filepath=filepath),
        usd_export=exporter("usd"),
        obj_export=exporter("obj"),
    ),
    render=types.SimpleNamespace(render=render),
    export_scene=types.SimpleNamespace(gltf=exporter("gltf")),
)
sys.modules["bpy"] = bpy
sys.argv = ["blender", *args]
try:
    exec(compile(expr, "<string>", "exec"), {"__name__": "__main__"})
except SystemExit:
    raise
except BaseException:
    import traceback
    traceback.print_exc()
    sys.exit(1)
"""


@pytest.fixture
def blender(tmp_path):
    folder = tmp_path / "blender"
    folder.mkdir()
    program = folder / "blender"
    program.write_text(f"#!{sys.executable}\n{STAND_IN}")
    program.chmod(0o755)
    square = geometry.Geometry(
        mesh=geometry.Mesh(
            face_offsets=np.array([0, 3], "int32"),
            corner_verts=np.array([0, 1, 2], "int32"),
            attributes={
                "position": geometry.Attribute(
                    "point",
                    np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], "float32"),
                )
            },
        )
    )
    for kind in ("glb", "usdz"):
        (folder / f"cube.{kind}").write_bytes(geometry.write_file(square, kind))
    return program


def calls(blender: Path) -> list:
    return json.loads((blender.parent / "calls.json").read_text())


def job(c, name: str, **inputs) -> dict:
    wf = json.loads((SHIPPED / f"default-blender-{name}.json").read_text())
    body = c.post("/api/run", json={"workflow": wf, "inputs": inputs}).json()
    assert body["ok"], body
    out: dict = {}
    with c.websocket_connect(f"/api/runs/{body['run']}") as ws:
        while (e := ws.receive_json())["type"] != "done":
            if e["type"] == "result":
                out = e["outputs"]
    return {**e, "outputs": out}


def test_they_run_blender_so_an_agent_asks_first():
    reg = default_registry()
    for name in ("render", "export", "script"):
        wf = Workflow.model_validate_json((SHIPPED / f"default-blender-{name}.json").read_text())
        plan = compile_workflow(wf, reg)
        assert plan.ok and plan.side_effects, (name, plan.issues)
        assert wf.groups["root"].asset is not None


def test_render_gives_each_frames_path(tmp_path, blender):
    c = client(tmp_path)
    files = state(c).ops.paths.files
    files.mkdir(parents=True, exist_ok=True)
    (files / "shot.blend").write_bytes(b"BLENDER")
    done = job(
        c, "render", file="shot.blend", output="renders/a_###", start=2, end=3, blender=str(blender)
    )
    assert done["status"] == "succeeded", json.dumps(done)[:3000]
    assert done["outputs"]["files"] == ["renders/a_002.png", "renders/a_003.png"]
    assert (files / "renders" / "a_003.png").exists()
    assert calls(blender)[0] == ["open", {"filepath": "shot.blend"}]
    # Cycles on the GPU it found, as the file was opened in Blender with it chosen.
    assert calls(blender)[1] == ["render", {"start": 2, "end": 3, "device": "GPU"}]
    assert "Device: CUDA on Card" in done["outputs"]["log"]
    done = job(c, "render", file="shot.blend", device="cpu", blender=str(blender))
    assert calls(blender)[1][1]["device"] == "CPU" and "Device: CPU" in done["outputs"]["log"]
    # Device is a menu of the three.
    done = job(c, "render", file="shot.blend", device="fast", blender=str(blender))
    assert done["status"] == "failed", done


def test_export_loads_what_it_wrote_as_geometry(tmp_path, blender):
    c = client(tmp_path)
    files = state(c).ops.paths.files
    files.mkdir(parents=True, exist_ok=True)
    (files / "shot.blend").write_bytes(b"BLENDER")
    made = {
        "gltf": {"filepath": "out/shot.glb", "export_format": "GLB"},
        "usd": {"filepath": "shot.usdz"},
    }
    for save_to, kind in (("out/shot.glb", "gltf"), ("shot.usdz", "usd")):
        done = job(c, "export", file="shot.blend", save_to=save_to, blender=str(blender))
        assert done["status"] == "succeeded", json.dumps(done)[:3000]
        assert done["outputs"]["path"] == save_to
        assert done["outputs"]["geometry"]["faces"] == 1
        assert calls(blender)[-1] == [kind, made[kind]]

    done = job(c, "export", file="shot.blend", save_to="shot.fbx", blender=str(blender))
    assert done["status"] == "failed"
    assert "Save To ends in .glb" in json.dumps(done)


def test_a_script_runs_with_its_arguments_and_says_why_it_failed(tmp_path, blender):
    c = client(tmp_path)
    script = (
        "import sys, bpy\n"
        "print('args', sys.argv[sys.argv.index('--') + 1:])\n"
        "print('objects', sorted(bpy.data.objects))\n"
    )
    done = job(c, "script", script=script, arguments=["a", "b c"], blender=str(blender))
    assert done["status"] == "succeeded", json.dumps(done)[:3000]
    said = done["outputs"]["output"]
    assert "args ['a', 'b c']" in said and "objects ['Cube', 'Light']" in said
    # With no File, Blender's start-up scene: nothing opened.
    assert not (blender.parent / "calls.json").exists()

    done = job(c, "script", script="import bpy\nbpy.data.objects['Nope']", blender=str(blender))
    assert done["status"] == "failed"
    assert "KeyError: 'Nope'" in json.dumps(done)

    done = job(c, "script", file="gone.blend", blender=str(blender))
    assert done["status"] == "failed" and "gone.blend isn't there" in json.dumps(done)
