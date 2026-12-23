"""ControlNets (docs/ai/models/controlnets.md#controlnets): files in `controlnet/` told from their
headers, Load ControlNet's description, Apply ControlNet's conditioning carrying it with its
picture, and Sample readying each it carries beside its model. A stand-in answers for PyTorch's
worker (`image_worker.py`); the real one is tried by hand."""

from __future__ import annotations

import asyncio
import io
import json

import pytest
from image_worker import asked, parts
from PIL import Image
from test_demand import GB, gpu
from test_image_files import SD15, SDXL, make_safetensors

from jig import conditionings
from jig.operations import Invalid
from jig.runtimes import pytorch
from jig.runtimes.pytorch import headers

ATTN = "input_blocks.1.1.transformer_blocks.0.attn2.to_k.weight"
DOWN_ATTN = "down_blocks.0.attentions.0.transformer_blocks.0.attn2.to_k.weight"
# lllyasviel's v1.1 for Stable Diffusion 1.5 in the original names, as ComfyUI's fp16 copies are.
SD15_ORIGINAL = {
    "control_model.input_hint_block.0.weight": ("F16", [16, 3, 3, 3]),
    "control_model.input_blocks.0.0.weight": ("F16", [320, 4, 3, 3]),
    f"control_model.{ATTN}": ("F16", [320, 768]),
    "control_model.zero_convs.0.0.weight": ("F16", [320, 320, 1, 1]),
}
# The same in diffusers' names, and Stable Diffusion XL's (xinsir's and diffusers' own).
SD15_DIFFUSERS = {
    "controlnet_cond_embedding.conv_in.weight": ("F32", [16, 3, 3, 3]),
    DOWN_ATTN: ("F32", [320, 768]),
    "controlnet_down_blocks.0.weight": ("F32", [320, 320, 1, 1]),
}
SDXL_DIFFUSERS = {
    "controlnet_cond_embedding.conv_in.weight": ("F16", [16, 3, 3, 3]),
    "add_embedding.linear_1.weight": ("F16", [1280, 2816]),
    "controlnet_down_blocks.0.weight": ("F16", [320, 320, 1, 1]),
}
SDXL_ORIGINAL = {
    "input_hint_block.0.weight": ("F16", [16, 3, 3, 3]),
    "input_blocks.0.0.weight": ("F16", [320, 4, 3, 3]),
    "label_emb.0.0.weight": ("F16", [1280, 2816]),
}
UNION = {**SDXL_DIFFUSERS, "task_embedding": ("F16", [6, 320])}
Z_IMAGE = {"control_layers.0.adaLN_modulation.0.weight": ("BF16", [256, 3840])}
# Flux's and Stable Diffusion 3's, which JIG doesn't run: InstantX's and Shakker's in diffusers'
# names, XLabs' (a picture input beside Flux's blocks), MistoLine's (none), and diffusers' SD3.
FLUX_INSTANTX = {
    "controlnet_x_embedder.weight": ("BF16", [3072, 64]),
    "x_embedder.weight": ("BF16", [3072, 64]),
    "transformer_blocks.0.attn.to_q.weight": ("BF16", [3072, 3072]),
    "controlnet_blocks.0.weight": ("BF16", [3072, 3072]),
    "controlnet_single_blocks.0.weight": ("BF16", [3072, 3072]),
}
FLUX_XLABS = {
    "input_hint_block.0.weight": ("BF16", [16, 3, 3, 3]),
    "img_in.weight": ("BF16", [3072, 64]),
    "double_blocks.0.img_attn.qkv.weight": ("BF16", [9216, 3072]),
    "controlnet_blocks.0.weight": ("BF16", [3072, 3072]),
}
FLUX_MISTOLINE = {k: v for k, v in FLUX_XLABS.items() if not k.startswith("input_hint")}
SD3 = {
    "pos_embed.proj.weight": ("F16", [1536, 16, 2, 2]),
    "pos_embed_input.proj.weight": ("F16", [1536, 16, 2, 2]),
    "transformer_blocks.0.attn.to_q.weight": ("F16", [1536, 1536]),
    "controlnet_blocks.0.weight": ("F16", [1536, 1536]),
}
SD2 = {**SD15_ORIGINAL, f"control_model.{ATTN}": ("F16", [320, 1024])}
CLIP_L = {"text_model.embeddings.token_embedding.weight": ("F16", [49408, 768])}
UNET = {k.removeprefix("model.diffusion_model."): v for k, v in SD15.items() if "diffusion" in k}
XL_UNET = {k.removeprefix("model.diffusion_model."): v for k, v in SDXL.items() if "diffusion" in k}


@pytest.mark.parametrize(
    ("tensors", "family"),
    [
        (SD15_ORIGINAL, "Stable Diffusion 1.5"),
        (SD15_DIFFUSERS, "Stable Diffusion 1.5"),
        (SDXL_DIFFUSERS, "Stable Diffusion XL"),
        (SDXL_ORIGINAL, "Stable Diffusion XL"),
        (UNION, "Stable Diffusion XL"),
        (Z_IMAGE, "Z-Image"),
        (SD2, "Stable Diffusion 2"),
        (FLUX_INSTANTX, ""),
        (FLUX_XLABS, ""),
        (FLUX_MISTOLINE, ""),
        (SD3, ""),
    ],
)
def test_a_controlnet_is_told_from_its_header(tensors, family):
    header = json.loads(make_safetensors(tensors)[8:].rstrip(b"\0"))
    found = headers.describe(header)
    # One in the original names has a U-Net's input blocks, and isn't taken for a diffusion model;
    # nor is Flux's or Stable Diffusion 3's, a ControlNet for a model JIG doesn't know.
    assert (found["kind"], found["family"]) == ("controlnet", family)
    # xinsir's Union says how many types of picture it was trained on; another, none.
    assert found.get("types") == (6 if tensors is UNION else None)


def png(colour=(255, 255, 255), size=(32, 24)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, colour).save(out, "PNG")
    return out.getvalue()


def files(tmp_path):
    """Stable Diffusion 1.5's and XL's parts, XL's checkpoint, and ControlNets for each and for
    XL's Union."""
    models = tmp_path / "data/models"
    for name, tensors in {
        "diffusion_models/sd15.safetensors": UNET,
        "diffusion_models/sdxl.safetensors": XL_UNET,
        "checkpoints/sdxl.safetensors": SDXL,
        "text_encoders/clip-l.safetensors": CLIP_L,
        "controlnet/canny.safetensors": SD15_ORIGINAL,
        "controlnet/depth.safetensors": SD15_DIFFUSERS,
        "controlnet/xl.safetensors": SDXL_DIFFUSERS,
        "controlnet/union.safetensors": UNION,
    }.items():
        (models / name).parent.mkdir(parents=True, exist_ok=True)
        (models / name).write_bytes(make_safetensors(tensors, data=0))


def test_apply_controlnet_gives_a_conditioning_that_carries_it(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {"text_encoders/qwen.safetensors": 1000}, card=None)
    files(tmp_path)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])

    async def go():
        canny = await ops.controlnet("canny.safetensors")
        assert canny == {
            "file": "controlnet/canny.safetensors",
            "family": "Stable Diffusion 1.5",
            "weight": "stored",
        }
        union = await ops.controlnet("union.safetensors")
        assert union["types"] == 6 and union["family"] == "Stable Diffusion XL"
        clip = await ops.image_part("text_encoders", "clip-l.safetensors")
        cond = await ops.encode_prompt(clip, "A fox")
        edges = ops.keep_image(png())
        one = await ops.apply_controlnet(cond, canny, edges, 0.8, 0.0, 0.5)
        depth = await ops.controlnet("controlnet/depth.safetensors")
        two = await ops.apply_controlnet(one, depth, ops.keep_image(png((9, 9, 9))), 1.0)
        # The same again is the same conditioning, cached by its content.
        assert await ops.apply_controlnet(cond, canny, edges, 0.8, 0.0, 0.5) == one
        assert one != cond and two != one
        # Strength 0 gives the conditioning as it is.
        assert await ops.apply_controlnet(cond, canny, edges, 0) == cond
        # A conditioning from another text encoder, or the wrong values, are refused.
        qwen = await ops.encode_prompt(
            await ops.image_part("text_encoders", "qwen.safetensors"), "x"
        )
        with pytest.raises(Invalid, match="takes CLIP-L's conditionings: this one is Qwen3 4B's"):
            await ops.apply_controlnet(qwen, canny, edges)
        with pytest.raises(Invalid, match="Start isn't after End"):
            await ops.apply_controlnet(cond, canny, edges, 1.0, 0.6, 0.4)
        with pytest.raises(Invalid, match="isn't a ControlNet"):
            await ops.apply_controlnet(cond, clip, edges)
        with pytest.raises(Invalid, match="Conditioning isn't a conditioning"):
            await ops.apply_controlnet("A fox", canny, edges)
        await ops.pytorch.stop()
        return [ops.tensors.path(c, "conditioning").read_bytes() for c in (cond, one, two)]

    plain, one, two = asyncio.run(go())
    assert conditionings.described(plain) == ("CLIP-L", [])
    encoder, controls = conditionings.described(two)
    assert encoder == "CLIP-L"
    assert controls == [
        {
            "file": "controlnet/canny.safetensors",
            "family": "Stable Diffusion 1.5",
            "strength": 0.8,
            "start": 0.0,
            "end": 0.5,
            "hint": "hint.0",
        },
        {
            "file": "controlnet/depth.safetensors",
            "family": "Stable Diffusion 1.5",
            "strength": 1.0,
            "start": 0.0,
            "end": 1.0,
            "hint": "hint.1",
        },
    ]
    # The conditioning's own tensor is kept as it was, and each picture's file follows it.
    n = int.from_bytes(two[:8], "little")
    header, data = json.loads(two[8 : 8 + n]), two[8 + n :]
    assert (8 + n) % 8 == 0
    start, end = header["conditioning"]["data_offsets"]
    assert data[start:end] == b"A fox"
    start, end = header["hint.1"]["data_offsets"]
    assert header["hint.1"]["dtype"] == "U8" and data[start:end] == png((9, 9, 9))
    assert end == len(data)


def test_sample_readies_the_controlnets_its_conditionings_carry(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {})
    files(tmp_path)
    gpu(monkeypatch, 8 * GB)

    async def go():
        model = await ops.image_part("diffusion_models", "sd15.safetensors")
        cond = await ops.encode_prompt(
            await ops.image_part("text_encoders", "clip-l.safetensors"), "x"
        )
        canny = await ops.controlnet("canny.safetensors")
        edges = ops.keep_image(png())
        positive = await ops.apply_controlnet(cond, canny, edges)
        negative = await ops.apply_controlnet(cond, canny, edges, 0.5)
        empty = ops.empty_latent(64, 64, 1)
        guider = ops.guider(model, positive, negative, 7.0)
        await ops.sample({"seed": 1}, guider, "euler", [1.0, 0.0], empty)
        plain = await ops.sample({"seed": 1}, ops.guider(model, cond), "euler", [1.0, 0.0], empty)
        # A ControlNet for another family than the model's is refused.
        xl = await ops.image_part("diffusion_models", "sdxl.safetensors")
        with pytest.raises(Invalid, match="a ControlNet for Stable Diffusion 1.5: the diffusion"):
            await ops.sample({"seed": 1}, ops.guider(xl, positive), "euler", [1.0, 0.0], empty)
        said = await asked(ops)
        await ops.pytorch.stop()
        return said, plain

    said, plain = asyncio.run(go())
    samples = [body for path, body in said if path == "/sample"]
    # Each once, though both conditionings carry it; loaded and on the GPU beside the model.
    assert samples[0]["controlnets"] == ["controlnet/canny.safetensors"]
    assert samples[1]["controlnets"] == []
    assert len(samples) == 2 and plain["latent"]["tensor"]
    loads = [body for path, body in said if path == "/load"]
    assert {"name": "controlnet/canny.safetensors", "kind": "controlnet"}.items() <= next(
        b for b in loads if b["name"] == "controlnet/canny.safetensors"
    ).items()
    # The ControlNet before the model, whose room for Sample's working memory is made last, so
    # the ControlNet doesn't take it.
    gpus = [b.get("name") for p, b in said if p == "/gpu"]
    assert gpus.index("controlnet/canny.safetensors") < gpus.index(
        "diffusion_models/sd15.safetensors"
    )


def test_samples_working_memory_with_controlnets_is_kept_apart(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {})
    files(tmp_path)
    gpu(monkeypatch, 8 * GB)
    model, canny = "diffusion_models/sd15.safetensors", "controlnet/canny.safetensors"
    # The stand-in says Sample took 4,096 bytes a pixel with the ControlNet, 2,048 without.
    pixels = 64 * 64

    def working(*beside):
        return ops.pytorch.working.need(model, "/sample", pixels, beside) / pytorch.MARGIN / pixels

    async def go():
        diffusion = await ops.image_part("diffusion_models", "sd15.safetensors")
        cond = await ops.encode_prompt(
            await ops.image_part("text_encoders", "clip-l.safetensors"), "x"
        )
        controlled = await ops.apply_controlnet(
            cond, await ops.controlnet("canny.safetensors"), ops.keep_image(png())
        )
        empty = ops.empty_latent(64, 64, 1)
        await ops.sample({"seed": 1}, ops.guider(diffusion, controlled), "euler", [1.0, 0.0], empty)
        # What the ControlNet computed isn't asked for by a Sample without it.
        assert working() == pytorch.WORKING["/sample"]
        assert working(canny) == 4096
        await ops.sample({"seed": 1}, ops.guider(diffusion, cond), "euler", [1.0, 0.0], empty)
        assert working() == 2048 and working(canny) == 4096
        # Other ControlNets, not yet measured, ask for at least what the model took alone.
        assert working("controlnet/other.safetensors") == 2048
        await ops.pytorch.stop()

    asyncio.run(go())


def test_set_union_controlnet_type_keeps_the_type_in_the_controlnet(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {}, card=None)
    files(tmp_path)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])

    async def go():
        union = await ops.controlnet("union.safetensors")
        canny = ops.set_union_controlnet_type(union, "canny")
        assert canny == {**union, "type": "canny"}
        # Auto takes the type away again; the ControlNet given isn't changed.
        assert ops.set_union_controlnet_type(canny, "auto") == union
        assert canny["type"] == "canny"
        with pytest.raises(Invalid, match="wasn't trained on Repaint: xinsir's ProMax was"):
            ops.set_union_controlnet_type(union, "repaint")
        with pytest.raises(Invalid, match="There's no Union ControlNet type 'edges'"):
            ops.set_union_controlnet_type(union, "edges")
        single = await ops.controlnet("xl.safetensors")
        with pytest.raises(Invalid, match="xl.safetensors isn't a Union ControlNet"):
            ops.set_union_controlnet_type(single, "canny")
        clips = (await ops.image_checkpoint("sdxl.safetensors"))["text_encoder"]
        with pytest.raises(Invalid, match="isn't a ControlNet"):
            ops.set_union_controlnet_type(clips, "canny")
        # The conditioning says the row of its task embedding, Auto none; another ControlNet's
        # says nothing.
        cond = await ops.encode_prompt(clips, "A fox")
        edges = ops.keep_image(png())
        made = [
            await ops.apply_controlnet(cond, c, edges)
            for c in (canny, ops.set_union_controlnet_type(union, "pose"), union, single)
        ]
        await ops.pytorch.stop()
        return [ops.tensors.path(c, "conditioning").read_bytes() for c in made]

    found = [conditionings.described(data)[1][0] for data in asyncio.run(go())]
    assert [c.get("type", "none") for c in found] == [3, 0, None, "none"]


def test_z_images_controlnet_takes_its_picture_as_a_latent(tmp_path, monkeypatch):
    ops = parts(
        tmp_path,
        monkeypatch,
        {
            "diffusion_models/z.safetensors": 1000,
            "text_encoders/qwen.safetensors": 1000,
            "vae/ae.safetensors": 1000,
        },
    )
    files(tmp_path)
    (tmp_path / "data/models/controlnet/z.safetensors").write_bytes(
        make_safetensors(Z_IMAGE, data=0)
    )
    gpu(monkeypatch, 8 * GB)

    async def go():
        z = await ops.controlnet("z.safetensors")
        assert z["family"] == "Z-Image" and "types" not in z
        vae = await ops.image_part("vae", "ae.safetensors")
        cond = await ops.encode_prompt(
            await ops.image_part("text_encoders", "qwen.safetensors"), "A fox"
        )
        edges = ops.keep_image(png())
        # It needs the VAE of Z-Image's, Flux.1's, to encode its picture.
        with pytest.raises(Invalid, match="link Flux.1's VAE, which Z-Image uses, into VAE"):
            await ops.apply_controlnet(cond, z, edges)
        # ...but not at Strength 0, which gives the conditioning as it is.
        assert await ops.apply_controlnet(cond, z, edges, 0.0) == cond
        sd = (await ops.image_checkpoint("sdxl.safetensors"))["vae"]
        with pytest.raises(Invalid, match="whose VAE is Flux.1's: this one is Stable Diffusion's"):
            await ops.apply_controlnet(cond, z, edges, vae=sd)
        made = await ops.apply_controlnet(cond, z, edges, 0.7, vae=vae)
        # Another ControlNet doesn't use the VAE.
        canny = await ops.controlnet("canny.safetensors")
        clip = await ops.encode_prompt(
            await ops.image_part("text_encoders", "clip-l.safetensors"), "x"
        )
        plain = await ops.apply_controlnet(clip, canny, edges, vae=vae)
        model = await ops.image_part("diffusion_models", "z.safetensors")
        empty = ops.empty_latent(64, 64, 1)
        await ops.sample({"seed": 1}, ops.guider(model, made), "euler", [1.0, 0.0], empty)
        said = await asked(ops)
        await ops.pytorch.stop()
        data = [ops.tensors.path(c, "conditioning").read_bytes() for c in (made, plain)]
        return said, data

    said, (made, plain) = asyncio.run(go())
    assert conditionings.described(made)[1][0]["vae"] == "vae/ae.safetensors"
    assert "vae" not in conditionings.described(plain)[1][0]
    # Sample readies the VAE beside the ControlNet.
    sample = next(body for path, body in said if path == "/sample")
    assert sample["controlnets"] == ["controlnet/z.safetensors", "vae/ae.safetensors"]
