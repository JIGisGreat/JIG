"""Wan's files' headers, as ComfyUI's files have them (docs/ai/models/video.md#wan-21,
#wan-22-ti2v): 2.1's text-to-video transformer (1.3B), umT5-XXL in scaled fp8 with its SentencePiece
model, and 2.1's VAE, its convolutions in time too; 2.1 VACE 1.3B, 2.1's with VACE's blocks; and
2.2's TI2V 5B and its VAE, 48 channels."""

WAN_T2V = {
    "model.diffusion_model.patch_embedding.weight": ("F32", [1536, 16, 1, 2, 2]),
    "model.diffusion_model.head.modulation": ("F16", [1, 2, 1536]),
    "model.diffusion_model.blocks.0.self_attn.q.weight": ("F16", [1536, 1536]),
}
UMT5 = {
    "encoder.block.0.layer.0.SelfAttention.q.weight": ("F8_E4M3", [4096, 4096]),
    "encoder.block.0.layer.0.SelfAttention.q.scale_weight": ("F32", []),
    "encoder.block.1.layer.0.SelfAttention.relative_attention_bias.weight": ("F16", [32, 64]),
    "shared.weight": ("F16", [256384, 4096]),
    "scaled_fp8": ("F8_E4M3", [0]),
    "spiece_model": ("U8", [4548313]),
}
WAN_VAE = {
    "conv1.weight": ("BF16", [32, 32, 1, 1, 1]),
    "decoder.conv1.weight": ("BF16", [384, 16, 3, 3, 3]),
    "encoder.conv1.weight": ("BF16", [96, 3, 3, 3, 3]),
}
# By the folder each goes in.
WAN = {"diffusion_models": WAN_T2V, "text_encoders": UMT5, "vae": WAN_VAE}
WAN22_TI2V = {
    "patch_embedding.weight": ("F16", [3072, 48, 1, 2, 2]),
    "head.modulation": ("F16", [1, 2, 3072]),
    "blocks.0.self_attn.q.weight": ("F16", [3072, 3072]),
}
WAN22_VAE = {
    "conv1.weight": ("F16", [96, 96, 1, 1, 1]),
    "decoder.conv1.weight": ("F16", [1024, 48, 3, 3, 3]),
    "encoder.conv1.weight": ("F16", [160, 12, 3, 3, 3]),
}
# Wan 2.2's, for a file named for it.
WAN22 = {**WAN, "diffusion_models": WAN22_TI2V, "vae": WAN22_VAE}
WAN_VACE_T2V = {
    **WAN_T2V,
    "model.diffusion_model.vace_patch_embedding.weight": ("F32", [1536, 96, 1, 2, 2]),
    "model.diffusion_model.vace_blocks.0.before_proj.weight": ("F16", [1536, 1536]),
}
# VACE's, for a file named for it.
WAN_VACE = {**WAN, "diffusion_models": WAN_VACE_T2V}
