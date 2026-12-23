"""Each family's networks' configurations, pinned so the worker never asks a hub
(docs/ai/models/image-runtime.md#image-model-files), as their makers' repositories have them at the
commit named; `networks.py` builds them."""

# Z-Image Turbo's transformer, as Tongyi-MAI/Z-Image-Turbo's config (f332072a) has it.
Z_IMAGE = {
    "all_patch_size": [2],
    "all_f_patch_size": [1],
    "in_channels": 16,
    "dim": 3840,
    "n_layers": 30,
    "n_refiner_layers": 2,
    "n_heads": 30,
    "n_kv_heads": 30,
    "norm_eps": 1e-05,
    "qk_norm": True,
    "cap_feat_dim": 2560,
    "rope_theta": 256.0,
    "t_scale": 1000.0,
    "axes_dims": [32, 48, 48],
    "axes_lens": [1536, 512, 512],
}
# Qwen3 4B, as Qwen/Qwen3-4B's config (1cfa9a72) has it.
QWEN3_4B = {
    "hidden_size": 2560,
    "intermediate_size": 9728,
    "num_hidden_layers": 36,
    "num_attention_heads": 32,
    "num_key_value_heads": 8,
    "head_dim": 128,
    "hidden_act": "silu",
    "max_position_embeddings": 40960,
    "rms_norm_eps": 1e-06,
    "rope_theta": 1000000,
    "tie_word_embeddings": True,
    "vocab_size": 151936,
    "attention_bias": False,
}
# Qwen3-VL 4B's language model, Krea 2's text encoder, as Qwen/Qwen3-VL-4B-Instruct's config
# (ebb281ec) has it: Qwen3 4B's shape, its rotary positions in three axes, alike for text.
QWEN3_VL_4B = {
    **{k: v for k, v in QWEN3_4B.items() if k not in ("rope_theta", "tie_word_embeddings")},
    "max_position_embeddings": 262144,
    "rope_parameters": {
        "rope_type": "default",
        "rope_theta": 5000000,
        "mrope_section": [24, 20, 20],
        "mrope_interleaved": True,
    },
}
# Qwen3 Embedding 0.6B, ACE-Step 1.5's text encoder, as its config in ACE-Step/Ace-Step1.5 has
# it.
QWEN3_06B = {
    **QWEN3_4B,
    "hidden_size": 1024,
    "intermediate_size": 3072,
    "num_hidden_layers": 28,
    "num_attention_heads": 16,
}
# ACE-Step 1.5's VAE, as ACE-Step/Ace-Step1.5's vae/config.json has it.
ACE_STEP_VAE = {
    "audio_channels": 2,
    "channel_multiples": [1, 2, 4, 8, 16],
    "decoder_channels": 128,
    "decoder_input_channels": 64,
    "downsampling_ratios": [2, 4, 4, 6, 10],
    "encoder_hidden_size": 128,
    "sampling_rate": 48000,
}
# Flux.1's VAE, as Z-Image Turbo's has it.
FLUX1_VAE = {
    "in_channels": 3,
    "out_channels": 3,
    "latent_channels": 16,
    "block_out_channels": [128, 256, 512, 512],
    "down_block_types": ["DownEncoderBlock2D"] * 4,
    "up_block_types": ["UpDecoderBlock2D"] * 4,
    "layers_per_block": 2,
    "norm_num_groups": 32,
    "act_fn": "silu",
    "sample_size": 1024,
    "scaling_factor": 0.3611,
    "shift_factor": 0.1159,
    "use_quant_conv": False,
    "use_post_quant_conv": False,
    "mid_block_add_attention": True,
}
# Stable Diffusion 1.5's U-Net, as stable-diffusion-v1-5/stable-diffusion-v1-5's (451f4fe1) has it.
SD15_UNET = {
    "act_fn": "silu",
    "attention_head_dim": 8,
    "block_out_channels": [320, 640, 1280, 1280],
    "cross_attention_dim": 768,
    "down_block_types": ["CrossAttnDownBlock2D"] * 3 + ["DownBlock2D"],
    "downsample_padding": 1,
    "flip_sin_to_cos": True,
    "freq_shift": 0,
    "in_channels": 4,
    "layers_per_block": 2,
    "mid_block_scale_factor": 1,
    "norm_eps": 1e-05,
    "norm_num_groups": 32,
    "out_channels": 4,
    "sample_size": 64,
    "up_block_types": ["UpBlock2D"] + ["CrossAttnUpBlock2D"] * 3,
}
# Stable Diffusion XL's U-Net, as stabilityai/stable-diffusion-xl-base-1.0's (46216598) has it.
SDXL_UNET = {
    "act_fn": "silu",
    "addition_embed_type": "text_time",
    "addition_embed_type_num_heads": 64,
    "addition_time_embed_dim": 256,
    "attention_head_dim": [5, 10, 20],
    "block_out_channels": [320, 640, 1280],
    "cross_attention_dim": 2048,
    "down_block_types": ["DownBlock2D", "CrossAttnDownBlock2D", "CrossAttnDownBlock2D"],
    "downsample_padding": 1,
    "flip_sin_to_cos": True,
    "freq_shift": 0,
    "in_channels": 4,
    "layers_per_block": 2,
    "mid_block_scale_factor": 1,
    "norm_eps": 1e-05,
    "norm_num_groups": 32,
    "out_channels": 4,
    "projection_class_embeddings_input_dim": 2816,
    "sample_size": 128,
    "transformer_layers_per_block": [1, 2, 10],
    "up_block_types": ["CrossAttnUpBlock2D", "CrossAttnUpBlock2D", "UpBlock2D"],
    "use_linear_projection": True,
}
# CLIP-L's text model, Stable Diffusion's first text encoder, and CLIP-G's (OpenCLIP's ViT-bigG),
# Stable Diffusion XL's second, as stabilityai/stable-diffusion-xl-base-1.0's (46216598) has
# them; their tokens are CLIP's, the end of the text 49407.
CLIP = {
    "vocab_size": 49408,
    "max_position_embeddings": 77,
    "layer_norm_eps": 1e-05,
    "bos_token_id": 49406,
    "eos_token_id": 49407,
    "pad_token_id": 49407,
}
CLIP_L = {
    **CLIP,
    "hidden_act": "quick_gelu",
    "hidden_size": 768,
    "intermediate_size": 3072,
    "num_attention_heads": 12,
    "num_hidden_layers": 12,
    "projection_dim": 768,
}
CLIP_G = {
    **CLIP,
    "hidden_act": "gelu",
    "hidden_size": 1280,
    "intermediate_size": 5120,
    "num_attention_heads": 20,
    "num_hidden_layers": 32,
    "projection_dim": 1280,
}
# Stable Diffusion's VAE, 1.5's and XL's alike.
SD_VAE = {
    **FLUX1_VAE,
    "latent_channels": 4,
    "sample_size": 512,
    "scaling_factor": 0.18215,
    "shift_factor": None,
    "use_quant_conv": True,
    "use_post_quant_conv": True,
}
# Qwen3 8B, as Qwen/Qwen3-8B's config (b968826d) has it.
QWEN3_8B = {
    **QWEN3_4B,
    "hidden_size": 4096,
    "intermediate_size": 12288,
    "tie_word_embeddings": False,
}
# Flux.2 Klein 9B's transformer: as black-forest-labs/FLUX.2-klein-4B's config (e7b7dc27) has
# Klein's, with 9B's sizes (its repository is gated) as its file's tensors have them.
FLUX2_KLEIN_9B = {
    "patch_size": 1,
    "in_channels": 128,
    "num_layers": 8,
    "num_single_layers": 24,
    "attention_head_dim": 128,
    "num_attention_heads": 32,
    "joint_attention_dim": 12288,
    "timestep_guidance_channels": 256,
    "mlp_ratio": 3.0,
    "axes_dims_rope": [32, 32, 32, 32],
    "rope_theta": 2000,
    "eps": 1e-06,
    "guidance_embeds": False,
}
# Krea 2's transformer, Turbo's and Raw's: diffusers' defaults for it (0.42.1's), which are its
# sizes as its files' tensors have them (krea/Krea-2-Turbo and -Raw are gated).
KREA2 = {
    "in_channels": 64,
    "num_layers": 28,
    "attention_head_dim": 128,
    "num_attention_heads": 48,
    "num_key_value_heads": 12,
    "intermediate_size": 16384,
    "timestep_embed_dim": 256,
    "text_hidden_dim": 2560,
    "num_text_layers": 12,
    "text_num_attention_heads": 20,
    "text_num_key_value_heads": 20,
    "text_intermediate_size": 6912,
    "num_layerwise_text_blocks": 2,
    "num_refiner_text_blocks": 2,
    "axes_dims_rope": (32, 48, 48),
    "rope_theta": 1000.0,
    "norm_eps": 1e-5,
}
# Flux.2's VAE, as black-forest-labs/FLUX.2-klein-4B's (e7b7dc27) has it: 32 channels, its
# latents given to the model as each 2 × 2 of them, 128 channels, normalized by its batch norm's
# running statistics.
FLUX2_VAE = {
    "in_channels": 3,
    "out_channels": 3,
    "down_block_types": ["DownEncoderBlock2D"] * 4,
    "up_block_types": ["UpDecoderBlock2D"] * 4,
    "block_out_channels": [128, 256, 512, 512],
    "layers_per_block": 2,
    "act_fn": "silu",
    "latent_channels": 32,
    "norm_num_groups": 32,
    "sample_size": 1024,
    "use_quant_conv": True,
    "use_post_quant_conv": True,
    "mid_block_add_attention": True,
    "batch_norm_eps": 0.0001,
    "batch_norm_momentum": 0.1,
    "patch_size": [2, 2],
}
# Wan 2.1's text-to-video transformers, as Wan-AI/Wan2.1-T2V-1.3B-Diffusers' config (0fad780a)
# and Wan2.1-T2V-14B-Diffusers' (38ec498c) have them.
WAN21_T2V_1_3B = {
    "patch_size": [1, 2, 2],
    "num_attention_heads": 12,
    "attention_head_dim": 128,
    "in_channels": 16,
    "out_channels": 16,
    "text_dim": 4096,
    "freq_dim": 256,
    "ffn_dim": 8960,
    "num_layers": 30,
    "cross_attn_norm": True,
    "qk_norm": "rms_norm_across_heads",
    "eps": 1e-06,
    "image_dim": None,
    "added_kv_proj_dim": None,
    "rope_max_seq_len": 1024,
}
WAN21_T2V_14B = {**WAN21_T2V_1_3B, "num_attention_heads": 40, "ffn_dim": 13824, "num_layers": 40}
# Wan 2.1 VACE's, as Wan-AI/Wan2.1-VACE-1.3B-diffusers' config (ec4d2cb0) and
# Wan2.1-VACE-14B-diffusers' (db79b90c) have them: 2.1's, with VACE's blocks beside some of its
# layers, which take the control frames' latents and their mask, 96 channels.
WAN21_VACE_1_3B = {**WAN21_T2V_1_3B, "vace_layers": list(range(0, 30, 2)), "vace_in_channels": 96}
WAN21_VACE_14B = {**WAN21_T2V_14B, "vace_layers": list(range(0, 40, 5)), "vace_in_channels": 96}
# Wan 2.1's VAE, as both repositories have it: 16 channels, each normalized by its mean and
# deviation, a latent frame for every four after the first.
WAN21_MEAN = [
    -0.7571, -0.7089, -0.9113, 0.1075, -0.1745, 0.9653, -0.1517, 1.5508,
    0.4134, -0.0715, 0.5517, -0.3632, -0.1922, -0.9497, 0.2503, -0.2921,
]  # fmt: skip
WAN21_STD = [
    2.8184, 1.4541, 2.3275, 2.6558, 1.2196, 1.7708, 2.6052, 2.0743,
    3.2687, 2.1526, 2.8652, 1.5579, 1.6382, 1.1253, 2.8251, 1.916,
]  # fmt: skip
WAN21_VAE = {
    "base_dim": 96,
    "z_dim": 16,
    "dim_mult": [1, 2, 4, 4],
    "num_res_blocks": 2,
    "attn_scales": [],
    "temperal_downsample": [False, True, True],
    "dropout": 0.0,
    "latents_mean": WAN21_MEAN,
    "latents_std": WAN21_STD,
}
# Wan 2.2's text-and-image-to-video transformer, as Wan-AI/Wan2.2-TI2V-5B-Diffusers' config
# (b8fff731) has it: its latents are its VAE's 48 channels.
WAN22_TI2V_5B = {
    **WAN21_T2V_1_3B,
    "num_attention_heads": 24,
    "in_channels": 48,
    "out_channels": 48,
    "ffn_dim": 14336,
}
# Wan 2.2's VAE, as the same repository has it: 48 channels, sixteen times smaller than the
# picture, which it sees as 2 × 2 patches of it (`patch_size`).
WAN22_MEAN = [
    -0.2289, -0.0052, -0.1323, -0.2339, -0.2799, 0.0174, 0.1838, 0.1557,
    -0.1382, 0.0542, 0.2813, 0.0891, 0.157, -0.0098, 0.0375, -0.1825,
    -0.2246, -0.1207, -0.0698, 0.5109, 0.2665, -0.2108, -0.2158, 0.2502,
    -0.2055, -0.0322, 0.1109, 0.1567, -0.0729, 0.0899, -0.2799, -0.123,
    -0.0313, -0.1649, 0.0117, 0.0723, -0.2839, -0.2083, -0.052, 0.3748,
    0.0152, 0.1957, 0.1433, -0.2944, 0.3573, -0.0548, -0.1681, -0.0667,
]  # fmt: skip
WAN22_STD = [
    0.4765, 1.0364, 0.4514, 1.1677, 0.5313, 0.499, 0.4818, 0.5013,
    0.8158, 1.0344, 0.5894, 1.0901, 0.6885, 0.6165, 0.8454, 0.4978,
    0.5759, 0.3523, 0.7135, 0.6804, 0.5833, 1.4146, 0.8986, 0.5659,
    0.7069, 0.5338, 0.4889, 0.4917, 0.4069, 0.4999, 0.6866, 0.4093,
    0.5709, 0.6065, 0.6415, 0.4944, 0.5726, 1.2042, 0.5458, 1.6887,
    0.3971, 1.06, 0.3943, 0.5537, 0.5444, 0.4089, 0.7468, 0.7744,
]  # fmt: skip
WAN22_VAE = {
    **WAN21_VAE,
    "base_dim": 160,
    "decoder_base_dim": 256,
    "z_dim": 48,
    "in_channels": 12,
    "out_channels": 12,
    "is_residual": True,
    "patch_size": 2,
    "scale_factor_temporal": 4,
    "scale_factor_spatial": 16,
    "latents_mean": WAN22_MEAN,
    "latents_std": WAN22_STD,
}
# umT5-XXL's encoder, Wan's text encoder, as google/umt5-xxl's config (66cb9e7e) has it.
UMT5_XXL = {
    "vocab_size": 256384,
    "d_model": 4096,
    "d_kv": 64,
    "d_ff": 10240,
    "num_layers": 24,
    "num_heads": 64,
    "relative_attention_num_buckets": 32,
    "relative_attention_max_distance": 128,
    "layer_norm_epsilon": 1e-06,
    "feed_forward_proj": "gated-gelu",
    "scalable_attention": True,
    "tie_word_embeddings": False,
}
# Depth Anything V2's sizes, as depth-anything/Depth-Anything-V2-{Small,Base,Large}-hf's configs
# have them: DINOv2's backbone (its width, heads, layers and the layers the neck reads), the
# neck's widths and the fusion's, by the backbone's width.
DEPTH_ANYTHING_V2 = {
    384: {
        "heads": 6,
        "layers": 12,
        "out": [3, 6, 9, 12],
        "neck": [48, 96, 192, 384],
        "fusion": 64,
    },
    768: {
        "heads": 12,
        "layers": 12,
        "out": [3, 6, 9, 12],
        "neck": [96, 192, 384, 768],
        "fusion": 128,
    },
    1024: {
        "heads": 16,
        "layers": 24,
        "out": [5, 12, 18, 24],
        "neck": [256, 512, 1024, 1024],
        "fusion": 256,
    },
}
# SAM 2's Hiera backbones, as facebook/sam2.1-hiera-{tiny,small,base-plus,large}'s configs have
# them (de431c40, ee5bba1d, b7320756, 665f8e2a), by the backbone's width and its blocks in all:
# each stage's blocks, heads and window, the blocks that attend globally and the background
# window of its positions. The prompt encoder and mask decoder are the same for all four.
SAM2 = {
    (96, 12): {
        "size": "Tiny",
        "blocks": [1, 2, 7, 2],
        "heads": [1, 2, 4, 8],
        "windows": [8, 4, 14, 7],
        "global": [5, 7, 9],
        "background": [7, 7],
    },
    (96, 16): {
        "size": "Small",
        "blocks": [1, 2, 11, 2],
        "heads": [1, 2, 4, 8],
        "windows": [8, 4, 14, 7],
        "global": [7, 10, 13],
        "background": [7, 7],
    },
    (112, 24): {
        "size": "Base+",
        "blocks": [2, 3, 16, 3],
        "heads": [2, 4, 8, 16],
        "windows": [8, 4, 14, 7],
        "global": [12, 16, 20],
        "background": [14, 14],
    },
    (144, 48): {
        "size": "Large",
        "blocks": [2, 6, 36, 4],
        "heads": [2, 4, 8, 16],
        "windows": [8, 4, 16, 8],
        "global": [23, 33, 43],
        "background": [7, 7],
    },
}
# Whisper's sizes, by their width and their encoder's and decoder's layers; the rest of a
# network's shape is read from its weights, and each is 64 wide a head, as openai/whisper-*'s
# configs have them.
WHISPER = {
    (384, 4, 4): "Tiny",
    (512, 6, 6): "Base",
    (768, 12, 12): "Small",
    (1024, 24, 24): "Medium",
    (1280, 32, 32): "Large",
    (1280, 32, 4): "Large v3 Turbo",
    (1280, 32, 2): "Distil Large",
}
# The text tokens Whisper never writes (symbols that aren't speech), as
# openai/whisper-large-v3-turbo's generation config (41f01f3f) has them, the same in every
# multilingual Whisper's vocabulary.
WHISPER_SUPPRESS = [
    1, 2, 7, 8, 9, 10, 14, 25, 26, 27, 28, 29, 31, 58, 59, 60, 61, 62, 63, 90, 91, 92, 93, 359,
    503, 522, 542, 873, 893, 902, 918, 922, 931, 1350, 1853, 1982, 2460, 2627, 3246, 3253, 3268,
    3536, 3846, 3961, 4183, 4667, 6585, 6647, 7273, 9061, 9383, 10428, 10929, 11938, 12033,
    12331, 12562, 13793, 14157, 14635, 15265, 15618, 16553, 16604, 18362, 18956, 20075, 21675,
    22520, 26130, 26161, 26435, 28279, 29464, 31650, 32302, 32470, 36865, 42863, 47425, 49870,
    50254,
]  # fmt: skip

# Phonon's sizes, by its width and layers, as gradium/phonon-31m-en's config (8f7a37c9) has them:
# its vocabulary, feed-forward width and heads, and its flow head's width and layers. Each takes
# a voice of 125 frames of 512 and is heard through the Mimi decoder its file holds, whose shape
# is transformers' default (gradium/phonon-mimi's config, 33519be1).
PHONON = {
    (512, 6): {"size": "31M", "vocab": 4001, "ffn": 2048, "heads": 8, "flow": (512, 6)},
}
