"""What a 3D file names is read only from beside it (docs/nodes/geometry/files.md#load-geometry):
a glTF's buffers and pictures, and an OBJ's `.mtl`, never from up and out of its folder."""

from __future__ import annotations

import json

import numpy as np
import pytest
from test_geometry import _gltf, geometry_ops, load  # noqa: F401 (`ops` is a fixture)

from jig.executor import NodeError


@pytest.mark.parametrize(
    "uri",
    [
        "/etc/hostname",
        "../outside.bin",
        "..%2Foutside.bin",
        "sub/../../outside.bin",
        "..\\outside.bin",
    ],
)
def test_a_gltf_reads_nothing_up_and_out_of_its_folder(ops, tmp_path, uri):
    # QA-24: `../` read any file as vertex data, which Save Geometry would write out.
    (ops.paths.files.parent / "outside.bin").write_bytes(np.zeros(3, np.float32).tobytes())
    doc, _ = _gltf(
        {
            "accessors": [{"bufferView": 0, "componentType": 5126, "count": 1, "type": "VEC3"}],
            "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
            "buffers": [{"uri": uri, "byteLength": 12}],
        },
        np.zeros(3, np.float32),
    )
    (ops.paths.files / "far.gltf").write_text(json.dumps(doc))
    with pytest.raises(NodeError, match="isn't beside it"):
        load(ops, tmp_path, "far.gltf")


def test_a_gltf_reads_what_is_beside_it(ops, tmp_path):
    doc, data = _gltf(
        {
            "accessors": [{"bufferView": 0, "componentType": 5126, "count": 1, "type": "VEC3"}],
            "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
        },
        np.zeros(3, np.float32),
    )
    (ops.paths.files / "sub").mkdir()
    (ops.paths.files / "sub" / "near.bin").write_bytes(data)
    doc["buffers"] = [{"uri": "sub/near.bin", "byteLength": len(data)}]
    (ops.paths.files / "near.gltf").write_text(json.dumps(doc))
    assert load(ops, tmp_path, "near.gltf")["geometry"]
