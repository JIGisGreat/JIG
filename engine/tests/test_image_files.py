"""Image model files (docs/ai/models/image-runtime.md#image-model-files): what a safetensors file
is, read from its header; the files in the kinds' folders listed, added, uploaded and deleted;
whether one would run here; and a Hugging Face link's or a Civitai model's files listed and
downloaded, a hub and Civitai served through `web.TRANSPORT`."""

from __future__ import annotations

import asyncio
import json
import struct
from pathlib import Path

import pytest
from helpers import OUT, group, link, make_ops, node, sock, workflow
from test_files import SETTINGS
from test_model_sources import GB
from test_operations import client

from jig import hardware
from jig.compiler import compile_workflow
from jig.executor import Executor, RunEnv
from jig.operations import Invalid, NotFound
from jig.registry import default_registry
from jig.runtimes import WorkerError
from jig.runtimes.pytorch import files, headers

BYTES = {"F32": 4, "F16": 2, "BF16": 2, "F8_E4M3": 1, "I8": 1, "U8": 1}


def make_safetensors(tensors: dict[str, tuple[str, list[int]]], meta=None, data=64) -> bytes:
    """A safetensors file's header for `tensors` (name: dtype and shape), each tensor's bytes
    where they'd be, and only `data` bytes of them: what's read is the header."""
    header: dict = {"__metadata__": meta} if meta else {}
    at = 0
    for name, (dtype, shape) in tensors.items():
        n = BYTES[dtype]
        for s in shape:
            n *= s
        header[name] = {"dtype": dtype, "shape": shape, "data_offsets": [at, at + n]}
        at += n
    text = json.dumps(header).encode()
    return struct.pack("<Q", len(text)) + text + b"\0" * data


Z_IMAGE = {
    "cap_embedder.1.weight": ("BF16", [3840, 2560]),
    "x_embedder.weight": ("BF16", [3840, 64]),
    "layers.0.attention.qkv.weight": ("BF16", [11520, 3840]),
}
FLUX1 = {
    "double_blocks.0.img_attn.qkv.weight": ("BF16", [9216, 3072]),
    "img_in.weight": ("BF16", [3072, 64]),
}
FLUX2 = {
    "double_blocks.0.img_attn.qkv.weight": ("F8_E4M3", [12288, 4096]),
    "img_in.weight": ("F32", [4096, 128]),
    "txt_in.weight": ("F8_E4M3", [4096, 12288]),
}
SD15 = {
    "model.diffusion_model.input_blocks.0.0.weight": ("F16", [320, 4, 3, 3]),
    "model.diffusion_model.input_blocks.1.1.transformer_blocks.0.attn2.to_k.weight": (
        "F16",
        [320, 768],
    ),
    "first_stage_model.decoder.conv_in.weight": ("F16", [512, 4, 3, 3]),
    "cond_stage_model.transformer.text_model.embeddings.token_embedding.weight": (
        "F16",
        [49408, 768],
    ),
}
SDXL = {
    "model.diffusion_model.input_blocks.0.0.weight": ("F16", [320, 4, 3, 3]),
    "model.diffusion_model.label_emb.0.0.weight": ("F16", [1280, 2816]),
    "first_stage_model.decoder.conv_in.weight": ("F16", [512, 4, 3, 3]),
}
VAE = {
    "decoder.conv_in.weight": ("BF16", [512, 16, 3, 3]),
    "encoder.conv_in.weight": ("BF16", [128, 3, 3, 3]),
}
QWEN3 = {
    "model.embed_tokens.weight": ("BF16", [151936, 2560]),
    "model.layers.0.self_attn.q_norm.weight": ("BF16", [128]),
}
CLIP_L = {"text_model.embeddings.token_embedding.weight": ("F32", [49408, 768])}
Z_LORA = {
    "diffusion_model.layers.0.attention.to_k.lora_A.weight": ("BF16", [32, 3840]),
    "diffusion_model.layers.0.attention.to_k.lora_B.weight": ("BF16", [3840, 32]),
}
# Flux LoRAs, kohya's and the original names: Flux.2's MLPs six times as wide as the model.
FLUX2_LORA = {
    "lora_unet_double_blocks_0_img_attn_qkv.lora_down.weight": ("F16", [16, 4096]),
    "lora_unet_double_blocks_0_img_attn_qkv.lora_up.weight": ("F16", [12288, 16]),
    "lora_unet_double_blocks_0_img_mlp_0.lora_down.weight": ("F16", [16, 4096]),
    "lora_unet_double_blocks_0_img_mlp_0.lora_up.weight": ("F16", [24576, 16]),
}
FLUX1_LORA = {
    "diffusion_model.single_blocks.0.linear1.lora_A.weight": ("BF16", [16, 3072]),
    "diffusion_model.single_blocks.0.linear1.lora_B.weight": ("BF16", [21504, 16]),
}
SD_LORA = {
    "lora_unet_input_blocks_4_1_transformer_blocks_0_attn2_to_k.lora_down.weight": (
        "F16",
        [128, 768],
    ),
    "lora_unet_input_blocks_4_1_transformer_blocks_0_attn2_to_k.lora_up.weight": (
        "F16",
        [640, 128],
    ),
}


def describe(tensors, meta=None) -> dict:
    data = make_safetensors(tensors, meta)
    (n,) = struct.unpack("<Q", data[:8])
    return headers.describe(json.loads(data[8 : 8 + n]))


@pytest.mark.parametrize(
    ("tensors", "kind", "family"),
    [
        (Z_IMAGE, "diffusion_models", "Z-Image"),
        (
            {f"model.diffusion_model.{k}": v for k, v in Z_IMAGE.items()},
            "diffusion_models",
            "Z-Image",
        ),
        (FLUX1, "diffusion_models", "Flux.1"),
        (FLUX2, "diffusion_models", "Flux.2 Klein 9B"),
        (
            {**FLUX2, "txt_in.weight": ("BF16", [3072, 7680])},
            "diffusion_models",
            "Flux.2 Klein 4B",
        ),
        ({**FLUX2, "txt_in.weight": ("BF16", [6144, 1])}, "diffusion_models", "Flux.2"),
        (SD15, "checkpoints", "Stable Diffusion 1.5"),
        (SDXL, "checkpoints", "Stable Diffusion XL"),
        (VAE, "vae", "Flux.1"),
        (
            {**VAE, "decoder.conv_in.weight": ("F32", [512, 32, 3, 3])},
            "vae",
            "Flux.2",
        ),
        (QWEN3, "text_encoders", "Qwen3 4B"),
        (CLIP_L, "text_encoders", "CLIP-L"),
        (Z_LORA, "loras", "Z-Image"),
        (SD_LORA, "loras", "Stable Diffusion 1.5"),
        (FLUX2_LORA, "loras", "Flux.2 Klein 9B"),
        (FLUX1_LORA, "loras", "Flux.1"),
        # Diffusion model's tensors of a family JIG doesn't know: its kind, but no family.
        (
            {"model.diffusion_model.blocks.0.attn.wk.weight": ("BF16", [6144, 6144])},
            "diffusion_models",
            "",
        ),
        ({"something.weight": ("F32", [10, 10])}, None, ""),
    ],
)
def test_a_files_kind_and_family_are_read_from_its_header(tensors, kind, family):
    got = describe(tensors)
    assert (got["kind"], got["family"]) == (kind, family)


def test_its_parameters_and_precision_are_counted_from_its_tensors():
    got = describe(Z_IMAGE)
    assert got["parameters"] == 3840 * 2560 + 3840 * 64 + 11520 * 3840
    assert (got["size_label"], got["precision"]) == ("54M", "bf16")
    # Most of its bytes fp8, its scales left out; a 4-bit tensor's two weights to a byte.
    mixed = describe(
        {
            **FLUX2,
            "double_blocks.0.img_attn.qkv.scale_weight": ("F32", [1]),
            "x.weight": ("U8", [10, 5]),
            "x.comfy_quant": ("U8", [19]),
        }
    )
    assert mixed["precision"] == "fp8"
    assert mixed["parameters"] == 12288 * 4096 + 4096 * 128 + 4096 * 12288 + 100


def test_a_file_that_isnt_safetensors_is_said(tmp_path):
    bad = tmp_path / "bad.safetensors"
    bad.write_bytes(b"GGUF and more bytes")
    with pytest.raises(headers.NotSafetensors, match="isn't a safetensors file"):
        headers.read_file(bad)
    bad.write_bytes(struct.pack("<Q", 5) + b"[1,2]")
    with pytest.raises(headers.NotSafetensors, match="isn't an object"):
        headers.read_file(bad)


def where(*args, **kw) -> str:
    got = files.place(*args, **kw)
    assert got is not None
    return got["where"]


def test_whether_a_file_fits_counts_its_size_and_a_pictures_working_memory():
    gpu = [{"name": "GPU", "total": 16 * GB, "used": 0}]
    ram = {"total": 32 * GB, "available": 24 * GB}
    bf16 = {"kind": "diffusion_models", "precision": "bf16", "parameters": 6 * 10**9}
    assert where(bf16, 12 * GB, gpu, ram) == "gpu"
    # 12 GB doesn't fit beside another program's 4 GB; as fp8, 6 GB does.
    held = [{**gpu[0], "used": 4 * GB}]
    assert where(bf16, 12 * GB, held, ram) == "fp8"
    # Unless what holds it could be unloaded for it.
    assert where(bf16, 12 * GB, held, ram, free=4 * GB) == "gpu"
    fp8 = {**bf16, "precision": "fp8"}
    assert where(fp8, 14 * GB, gpu, ram) == "partly"
    assert where(fp8, 50 * GB, gpu, ram) == "none"
    assert where(fp8, 14 * GB, [], ram) == "cpu"
    assert where(fp8, 14 * GB, [], None) == "unknown"
    assert files.place({"kind": "loras"}, GB, gpu, ram) is None


# ── The files there ─────────────────────────────────────────────────────────


def put(home: Path, name: str, tensors, data=64) -> Path:
    path = home / "data/models" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(make_safetensors(tensors, data=data))
    return path


def test_the_files_in_the_kinds_folders_are_listed_with_what_they_are(tmp_path):
    ops = make_ops(tmp_path)
    put(tmp_path, "diffusion_models/z_image_turbo_bf16.safetensors", Z_IMAGE)
    put(tmp_path, "vae/mine/ae.safetensors", VAE)
    put(tmp_path, "checkpoints/a_lora.safetensors", Z_LORA)
    (tmp_path / "data/models/text_encoders/broken.safetensors").write_bytes(b"nope")
    images = {m["name"]: m for m in asyncio.run(ops.local_models())["images"]}
    assert sorted(images) == [
        "checkpoints/a_lora.safetensors",
        "diffusion_models/z_image_turbo_bf16.safetensors",
        "text_encoders/broken.safetensors",
        "vae/mine/ae.safetensors",
    ]
    z = images["diffusion_models/z_image_turbo_bf16.safetensors"]
    assert (z["kind"], z["family"], z["parameters"], z["precision"]) == (
        "diffusion_models",
        "Z-Image",
        "54M",
        "bf16",
    )
    assert not z["misplaced"] and not z["loaded"] and z["error"] is None
    # One in another kind's folder is said; one that can't be read says why.
    assert images["checkpoints/a_lora.safetensors"]["misplaced"]
    assert "isn't a safetensors file" in images["text_encoders/broken.safetensors"]["error"]


def test_a_file_is_found_by_its_name_without_listing_the_folders(tmp_path, monkeypatch):
    # A run asks for each part it loads (F2bq): where the name says, not a scan of every folder.
    ops = make_ops(tmp_path)
    put(tmp_path, "vae/mine/ae.safetensors", VAE)
    listed = {f["name"]: f for f in ops.pytorch.files.listed()}
    monkeypatch.setattr(Path, "rglob", lambda *a: pytest.fail("the folders were listed"))
    assert ops.pytorch.files.get("vae/mine/ae.safetensors") == listed["vae/mine/ae.safetensors"]
    wrong = ["vae/none.safetensors", "vae/mine", "notes/ae.safetensors", "vae/mine/ae.gguf"]
    wrong += ["vae/../vae/mine/ae.safetensors", "vae//mine/ae.safetensors"]
    assert [ops.pytorch.files.get(name) for name in wrong] == [None] * len(wrong)


def test_a_file_of_a_family_jig_doesnt_know_isnt_loaded(tmp_path):
    ops = make_ops(tmp_path)
    put(
        tmp_path,
        "diffusion_models/other.safetensors",
        {"model.diffusion_model.x.weight": ("BF16", [4, 4])},
    )
    with pytest.raises(WorkerError, match="family JIG doesn't know"):
        asyncio.run(ops.pytorch.load("diffusion_models/other.safetensors"))


def test_image_model_info_says_what_a_file_is_and_whether_jig_runs_it(tmp_path):
    ops = make_ops(tmp_path)
    lora = put(tmp_path, "loras/fox.safetensors", Z_LORA)
    put(tmp_path, "loras/flux1.safetensors", FLUX1_LORA)
    put(tmp_path, "checkpoints/a_lora.safetensors", Z_LORA)
    put(tmp_path, "vae/odd.safetensors", {"x.weight": ("F32", [2])})
    card = {"licence": None, "base_model": "ZImageTurbo", "trigger_words": ["r3dfox"]}
    lora.with_name(lora.name + ".origin.json").write_text(json.dumps({"card": card}))

    async def go():
        got = await ops.image_model_info("jig:loras/fox.safetensors")
        assert (got["kind"], got["family"], got["runs"], got["why"]) == (
            "loras",
            "Z-Image",
            True,
            None,
        )
        assert (got["base_model"], got["trigger_words"], got["licence"]) == (
            "ZImageTurbo",
            ["r3dfox"],
            None,
        )
        assert not got["loaded"] and got["size"] == lora.stat().st_size
        # Why JIG doesn't run one: a family it doesn't yet, another folder's, no kind it knows.
        flux = await ops.image_model_info("loras/flux1.safetensors")
        assert not flux["runs"] and "doesn't run Flux.1 LoRAs yet" in flux["why"]
        assert flux["trigger_words"] == [] and flux["base_model"] is None
        placed = await ops.image_model_info("checkpoints/a_lora.safetensors")
        assert placed["why"] == "checkpoints/a_lora.safetensors is a LoRA: it goes in loras/"
        odd = await ops.image_model_info("vae/odd.safetensors")
        assert odd["why"] == "vae/odd.safetensors isn't an image model JIG knows the kind of"
        with pytest.raises(NotFound, match="no image model loras/gone.safetensors"):
            await ops.image_model_info("loras/gone.safetensors")

    asyncio.run(go())


def test_the_image_model_info_and_set_model_notes_nodes_and_endpoint(tmp_path, monkeypatch):
    monkeypatch.setattr(hardware, "gpus", lambda: [])
    put(tmp_path, "loras/fox.safetensors", Z_LORA)
    plan = compile_workflow(
        workflow(
            {
                "root": group(
                    [
                        node("info", "image.model_info", values={"file": "loras/fox.safetensors"}),
                        node(
                            "note",
                            "ai.set_model_notes",
                            values={"model": "loras/fox.safetensors", "notes": " Foxes. "},
                        ),
                        OUT,
                    ],
                    [
                        link("info", "family", "out", "family"),
                        link("info", "runs", "out", "runs"),
                        link("note", "kept", "out", "kept"),
                    ],
                    outputs=[
                        sock("family", "string"),
                        sock("runs", "bool"),
                        sock("kept", "string"),
                    ],
                )
            }
        ),
        default_registry(),
    )
    assert plan.ok, plan.issues
    env = RunEnv(
        files=tmp_path / "files",
        settings=SETTINGS,
        tmp_root=tmp_path / "tmp",
        ops=make_ops(tmp_path),
    )
    out = asyncio.run(Executor(plan, lambda _: None, None, env).run())
    assert out == {"family": "Z-Image", "runs": True, "kept": "Foxes."}
    with client(tmp_path) as c:
        got = c.get("/api/store/images/info", params={"name": "loras/fox.safetensors"})
        assert (got.json()["family"], got.json()["notes"]) == ("Z-Image", "Foxes.")
        assert c.get("/api/store/images/info", params={"name": "loras/x"}).status_code == 404


def test_model_notes_stay_on_the_image_model_files(tmp_path):
    ops = make_ops(tmp_path)
    put(tmp_path, "loras/fox.safetensors", Z_LORA)
    outside = tmp_path / "data/secret.safetensors"
    outside.write_bytes(b"x")
    # A name that climbs out of the kind's folder isn't one of its files.
    for name in ("loras/../../secret.safetensors", "loras/../loras/fox.safetensors"):
        with pytest.raises(NotFound):
            ops.set_model_notes(name, "Mine.")
        assert ops.model_notes(name) == "" and ops.model_origin(name) is None
    assert not list(tmp_path.rglob("*.origin.json"))
    assert ops.set_model_notes("loras/fox.safetensors", "Foxes.")["notes"] == "Foxes."


def test_a_file_added_from_the_files_folder_goes_in_its_kinds_folder(tmp_path):
    ops = make_ops(tmp_path)
    files_folder = Path(ops.path("."))
    files_folder.mkdir(parents=True, exist_ok=True)
    (files_folder / "ae.safetensors").write_bytes(make_safetensors(VAE))
    (files_folder / "odd.safetensors").write_bytes(make_safetensors({"x.weight": ("F32", [2])}))
    got = asyncio.run(ops.import_model("ae.safetensors"))
    assert got["value"] == "jig:vae/ae.safetensors"
    assert (tmp_path / "data/models/vae/ae.safetensors").is_file()
    with pytest.raises(Invalid, match="already an image model vae/ae.safetensors"):
        asyncio.run(ops.import_model("ae.safetensors"))
    with pytest.raises(Invalid, match="isn't an image model JIG knows the kind of"):
        asyncio.run(ops.import_model("odd.safetensors"))


def test_the_endpoints_upload_list_and_delete_an_image_file(tmp_path, monkeypatch):
    monkeypatch.setattr(hardware, "gpus", lambda: [])
    with client(tmp_path) as c:
        up = c.put("/api/store/upload?name=qwen_3_4b.safetensors", content=make_safetensors(QWEN3))
        assert up.json()["value"] == "jig:text_encoders/qwen_3_4b.safetensors"
        bad = c.put("/api/store/upload?name=bad.safetensors", content=b"nope")
        assert bad.status_code == 400 and "isn't a safetensors file" in bad.json()["detail"]
        listed = c.get("/api/store").json()
        assert [m["name"] for m in listed["images"]] == ["text_encoders/qwen_3_4b.safetensors"]
        gone = c.delete("/api/store/models/text_encoders/qwen_3_4b.safetensors")
        assert gone.json()["name"] == "text_encoders/qwen_3_4b.safetensors"
        assert c.delete("/api/store/models/text_encoders/qwen_3_4b.safetensors").status_code == 404
        assert list((tmp_path / "data/models/text_encoders").iterdir()) == []
        assert list((tmp_path / "data/models").glob("*.upload")) == []
