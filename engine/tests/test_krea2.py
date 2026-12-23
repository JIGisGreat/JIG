"""Krea 2 (docs/ai/models/generating-images.md#krea-2): its files told from their headers as
Comfy-Org and Civitai store them, in the original names or diffusers', and a Civitai version without
a model saying the files it has, and its sigmas, Turbo's and Raw's, as diffusers' pipeline sets
them. Each header's names and shapes are the real files' (Comfy-Org's `Krea-2`)."""

from __future__ import annotations

import asyncio
import math

import pytest
from helpers import make_ops
from image_worker import asked, parts
from test_image_downloads import Civitai, serve
from test_image_files import describe, put

from jig.operations import Invalid
from jig.runtimes.pytorch import schedulers
from jig.runtimes.pytorch.serving import noise

# Turbo as Comfy-Org's int8 convrot file has it: its layers int8 with their scales beside.
KREA2 = {
    "blocks.0.attn.wq.comfy_quant": ("U8", [72]),
    "blocks.0.attn.wq.weight": ("I8", [6144, 6144]),
    "blocks.0.attn.wq.weight_scale": ("F32", [6144, 1]),
    "first.weight": ("BF16", [6144, 64]),
    "txtfusion.projector.weight": ("BF16", [1, 12]),
    "txtfusion.layerwise_blocks.0.attn.wq.weight": ("BF16", [2560, 2560]),
}
KREA2_DIFFUSERS = {
    "img_in.weight": ("BF16", [6144, 64]),
    "text_fusion.projector.weight": ("BF16", [1, 12]),
    "transformer_blocks.0.attn.to_gate.weight": ("BF16", [6144, 6144]),
}
QWEN3_VL = {
    "model.language_model.embed_tokens.weight": ("BF16", [151936, 2560]),
    "model.language_model.layers.0.self_attn.q_norm.weight": ("BF16", [128]),
    "model.visual.patch_embed.proj.weight": ("BF16", [1024, 3, 2, 16, 16]),
}
# Comfy-Org's fp8 Qwen3-VL names its language model `model.`, beside its vision tower.
QWEN3_VL_FP8 = {
    "model.embed_tokens.weight": ("BF16", [151936, 2560]),
    "model.layers.0.self_attn.q_norm.weight": ("BF16", [128]),
    "model.layers.0.self_attn.q_proj.comfy_quant": ("U8", [64]),
    "model.layers.0.self_attn.q_proj.weight": ("F8_E4M3", [4096, 2560]),
    "model.layers.0.self_attn.q_proj.weight_scale": ("F32", []),
    "model.visual.blocks.0.attn.proj.weight": ("BF16", [1024, 1024]),
}
QWEN_IMAGE_VAE = {
    "decoder.conv1.weight": ("BF16", [384, 16, 3, 3, 3]),
    "encoder.conv1.weight": ("BF16", [96, 3, 3, 3, 3]),
}
# Comfy-Org's styles, in diffusers' names; its Turbo LoRA and ai-toolkit's, in the original.
STYLE_LORA = {
    "transformer.text_fusion.projector.lora_A.weight": ("F32", [32, 12]),
    "transformer.text_fusion.projector.lora_B.weight": ("F32", [1, 32]),
    "transformer.transformer_blocks.0.attn.to_gate.lora_A.weight": ("F32", [32, 6144]),
}
TURBO_LORA = {
    "diffusion_model.blocks.0.attn.wq.lora_down.weight": ("BF16", [64, 6144]),
    "diffusion_model.blocks.0.attn.wq.lora_up.weight": ("BF16", [6144, 64]),
    "diffusion_model.first.diff_b": ("BF16", [6144]),
    "diffusion_model.first.lora_down.weight": ("BF16", [64, 64]),
    "diffusion_model.first.lora_up.weight": ("BF16", [6144, 64]),
}


@pytest.mark.parametrize(
    ("tensors", "meta", "kind", "family"),
    [
        (KREA2, None, "diffusion_models", "Krea 2"),
        (
            {f"model.diffusion_model.{k}": v for k, v in KREA2.items()},
            None,
            "diffusion_models",
            "Krea 2",
        ),
        (KREA2_DIFFUSERS, None, "diffusion_models", "Krea 2"),
        (QWEN3_VL, None, "text_encoders", "Qwen3-VL 4B"),
        (QWEN3_VL_FP8, None, "text_encoders", "Qwen3-VL 4B"),
        (QWEN_IMAGE_VAE, None, "vae", "Wan 2.1"),
        (STYLE_LORA, None, "loras", "Krea 2"),
        (TURBO_LORA, None, "loras", "Krea 2"),
        (
            {"blocks.0.x.lora_A.weight": ("BF16", [4, 8])},
            {"ss_base_model_version": "krea2"},
            "loras",
            "Krea 2",
        ),
    ],
)
def test_krea_2s_files_are_told(tensors, meta, kind, family):
    found = describe(tensors, meta)
    assert (found["kind"], found["family"]) == (kind, family)


def test_its_quantized_weights_are_counted_without_their_scales():
    found = describe(KREA2)
    assert found["precision"] == "int8"
    assert found["parameters"] == 6144 * 6144 + 6144 * 64 + 12 + 2560 * 2560


def test_qwen3_vls_size_is_its_width_and_qwen2_5_vl_is_told_apart():
    eight = {**QWEN3_VL, "model.language_model.embed_tokens.weight": ("BF16", [151936, 4096])}
    assert describe(eight)["family"] == "Qwen3-VL 8B"
    older = {k: v for k, v in QWEN3_VL.items() if "q_norm" not in k}
    assert describe(older)["family"] == "Qwen2.5-VL"


def test_image_model_info_says_jig_runs_krea_2_and_its_text_encoder(tmp_path):
    ops = make_ops(tmp_path)
    put(tmp_path, "diffusion_models/krea2_turbo.safetensors", KREA2)
    put(tmp_path, "text_encoders/qwen3vl_4b.safetensors", QWEN3_VL)
    got = asyncio.run(ops.image_model_info("diffusion_models/krea2_turbo.safetensors"))
    assert (got["kind"], got["family"], got["runs"]) == ("diffusion_models", "Krea 2", True)
    encoder = asyncio.run(ops.image_model_info("text_encoders/qwen3vl_4b.safetensors"))
    assert encoder["family"] == "Qwen3-VL 4B" and encoder["runs"]


@pytest.mark.parametrize("lora", [STYLE_LORA, TURBO_LORA])
def test_image_model_info_says_jig_runs_krea_2s_loras(tmp_path, lora):
    ops = make_ops(tmp_path)
    put(tmp_path, "loras/krea2_style.safetensors", lora)
    got = asyncio.run(ops.image_model_info("loras/krea2_style.safetensors"))
    assert (got["kind"], got["family"], got["runs"]) == ("loras", "Krea 2", True)


def _shifted(mu: float, times: list[float]) -> list[float]:
    return [math.exp(mu) * t / (1 + (math.exp(mu) - 1) * t) for t in times]


def test_turbos_sigmas_are_shifted_by_1_15_whatever_the_pictures_size():
    # As diffusers' pipeline has a distilled Krea 2's: linspace(1, 1/8, 8), mu 1.15.
    times = [1 - i / 8 for i in range(8)]
    made = schedulers.sigmas(noise.TURBO, "simple", 8)
    assert made == pytest.approx([*_shifted(1.15, times), 0.0], abs=1e-6)
    assert noise.for_size(noise.TURBO, made, 512, 768) == made


def test_raws_sigmas_are_shifted_for_the_pictures_size_as_the_pipeline_shifts_them():
    # Simple takes the nearest of its 1,000 times, as ComfyUI's does: linspace(1, 1/28, 28) to a
    # thousandth, which is within 0.0013 of the pipeline's sigmas.
    times = [(1000 - int(i * 1000 / 28)) / 1000 for i in range(28)]
    made = schedulers.sigmas("Krea 2", "simple", 28)
    # 1,024 × 1,024 is 4,096 tokens: mu 0.5 + (4,096 - 256) × 0.65 / 6,144.
    assert made == pytest.approx([*_shifted(0.90625, times), 0.0], abs=1e-6)
    # Sample shifts them for 512 × 512, 1,024 tokens, less.
    small = noise.for_size("Krea 2", made, 512, 512)
    assert small == pytest.approx([*_shifted(0.58125, times), 0.0], abs=1e-6)


@pytest.mark.parametrize(
    ("files", "levels"),
    [
        (["diffusion_models/krea2_turbo_int8_convrot.safetensors"], noise.TURBO),
        (["diffusion_models/Krea-2-Turbo.safetensors"], noise.TURBO),
        (["diffusion_models/krea2_raw_bf16.safetensors"], "Krea 2"),
        # Turbo's LoRA on Raw makes it Turbo.
        (
            [
                "diffusion_models/krea2_raw_bf16.safetensors",
                "loras/krea2_turbo_lora_rank_64_bf16.safetensors",
            ],
            noise.TURBO,
        ),
        # A folder named so isn't the file.
        (["diffusion_models/turbo/krea2_raw.safetensors"], "Krea 2"),
    ],
)
def test_turbo_is_told_by_its_files_name_or_its_loras(files, levels):
    assert noise.levels("Krea 2", files) == levels
    assert noise.levels("Z-Image", ["diffusion_models/z_image_turbo.safetensors"]) == "Z-Image"


def test_basic_scheduler_and_sample_take_turbos_sigmas_for_turbos_file(tmp_path):
    ops = make_ops(tmp_path)
    turbo = {"file": "diffusion_models/krea2_turbo.safetensors", "family": "Krea 2"}
    raw = {**turbo, "file": "diffusion_models/krea2_raw.safetensors"}
    assert ops.image_sigmas(turbo, "simple", 8, 1.0) == schedulers.sigmas(noise.TURBO, "simple", 8)
    assert ops.image_sigmas(raw, "simple", 8, 1.0) == schedulers.sigmas("Krea 2", "simple", 8)
    on_raw = raw | {"loras": [{"file": "loras/krea2_turbo_lora.safetensors", "strength": 1.0}]}
    assert ops.image_sigmas(on_raw, "simple", 8, 1.0) == schedulers.sigmas(noise.TURBO, "simple", 8)


def test_sample_shifts_raws_sigmas_for_the_picture_and_not_turbos(tmp_path, monkeypatch):
    lora = "loras/krea2_turbo_lora.safetensors"
    files = {"diffusion_models/krea2_raw.safetensors": 1000, lora: 1000}
    ops = parts(tmp_path, monkeypatch, {**files, "text_encoders/qwen.safetensors": 1000})
    raw = {"file": "diffusion_models/krea2_raw.safetensors", "family": "Krea 2"}
    turbo = raw | {"loras": [{"file": lora, "strength": 1.0}]}
    made = schedulers.sigmas("Krea 2", "simple", 4)

    async def go():
        part = await ops.image_part("text_encoders", "qwen.safetensors")
        cond = await ops.encode_prompt(part, "A fox")
        empty = ops.empty_latent(512, 512, 1)
        for model in (raw, turbo):
            await ops.sample({"seed": 1}, ops.guider(model, cond), "euler", made, empty)
        said = await asked(ops)
        await ops.pytorch.stop()
        return [body["sigmas"] for path, body in said if path == "/sample"]

    sent_raw, sent_turbo = asyncio.run(go())
    # Raw's are shifted for 512 × 512, less than for 1,024 × 1,024; Turbo's, by its LoRA, aren't.
    assert sent_raw == pytest.approx(noise.for_size("Krea 2", made, 512, 512))
    assert sent_raw[1] < made[1]
    assert sent_turbo == pytest.approx(made)


def test_a_civitai_version_without_a_model_says_the_files_it_has(tmp_path, monkeypatch):
    workflow = {"name": "krea2_workflow.json", "sizeKB": 20, "metadata": {"format": "Other"}}
    civitai = Civitai()
    civitai.version = {"files": [workflow]}
    serve(monkeypatch, civitai)
    ops = make_ops(tmp_path)
    with pytest.raises(Invalid) as e:
        asyncio.run(ops.browse_models("https://civitai.com/models/123"))
    assert str(e.value) == (
        "civitai.com/models/123 has no safetensors file, only krea2_workflow.json: it isn't a "
        "model JIG's image runtime runs"
    )
    civitai.version = {"files": []}
    with pytest.raises(Invalid, match="has no safetensors file: JIG's image runtime runs those"):
        asyncio.run(ops.browse_models("https://civitai.com/models/123"))
