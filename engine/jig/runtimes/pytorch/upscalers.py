"""The common upscale models' architectures (docs/ai/models/editing-images.md#upscaling), told from
a file's tensors as Spandrel tells them, so one is put in `upscale_models/` before it's downloaded,
and said what it is in the store; Spandrel, in the worker, tells the rest when one is loaded."""

from __future__ import annotations

from typing import Any

# The architectures, as Spandrel names them, each by tensors only it has (the names in one of
# its lines, a space between), tried in this order, as Spandrel tries them.
UPSCALERS = (
    ("HAT", "relative_position_index_SA layers.0.residual_group.blocks.0.conv_block.cab.0.weight"),
    ("ATD", "relative_position_index_SA layers.0.residual_group.td"),
    ("DRCT", "layers.0.swin1.attn.qkv.weight layers.0.adjust1.weight"),
    ("Swin2SR", "patch_embed.proj.weight layers.0.residual_group.blocks.0.norm1.weight"),
    ("SwinIR", "layers.0.residual_group.blocks.0.attn.relative_position_index"),
    ("DAT", "before_RG.1.weight layers.0.blocks.0.ffn.sg.conv.weight"),
    ("RGT", "before_RG.1.weight layers.0.blocks.0.attn.attns.0.rpe_biases"),
    ("SPAN", "block_1.c1_r.sk.weight conv_cat.weight"),
    ("OmniSR", "residual_layer.0.residual_layer.0.layer.0.fn.0.weight up.0.weight"),
    ("PLKSR", "feats.0.weight feats.1.refine.weight"),
    ("SAFMN", "to_feat.weight feats.0.safm.aggr.weight"),
    ("RealCUGAN", "unet1.conv1.conv.0.weight unet2.conv1.conv.0.weight"),
    ("SCUNet", "m_head.0.weight m_tail.0.weight"),
    ("RCAN", "tail.1.weight body.0.body.0.body.3.conv_du.0.weight"),
    ("MoSR", "gblocks.0.weight gblocks.1.fc1.weight"),
    ("ESRGAN", "model.0.weight model.1.sub.0.RDB1.conv1.0.weight"),
    ("ESRGAN", "conv_first.weight body.0.rdb1.conv1.weight"),
    ("ESRGAN", "conv_first.weight RRDB_trunk.0.RDB1.conv1.weight"),
    ("RealESRGAN Compact", "body.0.weight body.1.weight"),
)  # fmt: skip
# What may come before every tensor's name and says nothing, as Spandrel takes it off.
PREFIXES = ("module.", "netG.")


def upscale_family(tensors: dict[str, Any]) -> str:
    """An upscale model's architecture, of the common ones; "" when it's none of them."""
    return architecture(UPSCALERS, tensors)


def architecture(table: tuple[tuple[str, str], ...], tensors: dict[str, Any]) -> str:
    """The first of `table`'s architectures (each a name and its tensors' names, a space
    between) whose tensors `tensors` has, any of PREFIXES before them all taken off; "" when
    it's none."""
    for prefix in PREFIXES:
        if tensors and all(k.startswith(prefix) for k in tensors):
            tensors = {k.removeprefix(prefix): v for k, v in tensors.items()}
    for name, keys in table:
        if all(k in tensors for k in keys.split()):
            return name
    return ""
