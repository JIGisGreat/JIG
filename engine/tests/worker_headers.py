"""The headers of the image model files the stand-in worker's tests make (`image_worker.py`), a
family JIG runs for each kind's folder."""

from __future__ import annotations

from test_image_files import QWEN3, VAE, Z_IMAGE, Z_LORA

# A header of a family JIG runs, for each kind's folder.
HEADERS = {
    "diffusion_models": Z_IMAGE,
    "text_encoders": QWEN3,
    "vae": VAE,
    "loras": Z_LORA,
    "upscale_models": {  # Real-ESRGAN's
        "conv_first.weight": ("F32", [64, 3, 3, 3]),
        "body.0.rdb1.conv1.weight": ("F32", [32, 64, 3, 3]),
    },
    "face_restorers": {  # GFPGAN's
        "toRGB.0.weight": ("F32", [3, 512, 1, 1]),
        "stylegan_decoder.style_mlp.1.weight": ("F32", [512, 512]),
    },
    "face_detectors": {  # RetinaFace MobileNet's
        "body.stage1.0.0.weight": ("F32", [8, 3, 3, 3]),
        "fpn.output1.0.weight": ("F32", [64, 64, 1, 1]),
        "ClassHead.0.conv1x1.weight": ("F32", [4, 64, 1, 1]),
        "BboxHead.0.conv1x1.weight": ("F32", [8, 64, 1, 1]),
        "LandmarkHead.0.conv1x1.weight": ("F32", [20, 64, 1, 1]),
    },
    "background_models": {  # BiRefNet's, on Swin-L
        "bb.patch_embed.proj.weight": ("F32", [192, 3, 4, 4]),
        "bb.layers.2.blocks.17.norm1.weight": ("F32", [768]),
        "decoder.conv_out1.0.weight": ("F32", [1, 120, 1, 1]),
    },
    "segment_models": {  # SAM 2.1 Tiny's, as its authors save it
        "image_encoder.trunk.patch_embed.proj.weight": ("F32", [96, 3, 7, 7]),
        "image_encoder.trunk.blocks.11.norm1.weight": ("F32", [768]),
        "sam_mask_decoder.iou_token.weight": ("F32", [1, 256]),
    },
    "speech_models": {  # Whisper Tiny's, as transformers saves it
        "model.encoder.conv1.weight": ("F32", [384, 80, 3]),
        "model.encoder.layers.3.fc1.weight": ("F32", [1536, 384]),
        "model.decoder.layers.3.fc1.weight": ("F32", [1536, 384]),
        "model.decoder.embed_tokens.weight": ("F32", [51865, 384]),
    },
    "phonon": {  # Phonon 31M's, as Gradium saves it: a speech model named for it
        "flow_lm.condition_provider.conditioners.transcript_in_segment.embed.weight": (
            "BF16",
            [4001, 512],
        ),
        "flow_lm.transformer.layers.5.linear1.weight": ("BF16", [2048, 512]),
        "mimi.decoder.model.0.conv.weight": ("F32", [512, 512, 7]),
    },
    "music_models": {  # ACE-Step 1.5's, as its repository saves it
        "encoder.lyric_encoder.embed_tokens.weight": ("BF16", [2048, 1024]),
        "decoder.time_embed_r.linear_1.weight": ("BF16", [2048, 256]),
    },
    "ace_text_encoders": {  # Qwen3 Embedding 0.6B's: a text encoder named for ACE-Step
        "embed_tokens.weight": ("BF16", [151669, 1024]),
        "layers.0.self_attn.q_norm.weight": ("BF16", [128]),
    },
    "ace_vae": {  # ACE-Step 1.5's VAE, Oobleck in diffusers' names: a VAE named for ACE-Step
        "decoder.block.0.conv_t1.weight_v": ("BF16", [2048, 1024, 20]),
        "encoder.conv1.weight_v": ("BF16", [128, 2, 7]),
    },
    "3d_models": {  # TripoSG's transformer, as its repository saves it
        "time_proj.linear_1.weight": ("F32", [8192, 2048]),
        "blocks.0.attn2.to_k.weight": ("F32", [2048, 1024]),
        "proj_in.weight": ("F32", [2048, 64]),
    },
    "tripo_vae": {  # TripoSG's VAE: a VAE named for TripoSG
        "decoder.proj_query.weight": ("F32", [1024, 51]),
        "post_quant.weight": ("F32", [1024, 64]),
    },
    "clip_vision": {  # DINOv2 Large's, as transformers saves it
        "embeddings.patch_embeddings.projection.weight": ("F32", [1024, 3, 14, 14]),
        "encoder.layer.0.layer_scale1.lambda1": ("F32", [1024]),
    },
    "depth_models": {  # Depth Anything V2 Small's, as transformers saves it
        "backbone.embeddings.patch_embeddings.projection.weight": ("F32", [384, 3, 14, 14]),
        "head.conv3.weight": ("F32", [1, 32, 1, 1]),
    },
}
