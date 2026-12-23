"""Segment's model (docs/ai/models/editing-images.md#segmenting): SAM 2, transformers' network for
one picture (not its video's), built from its size's configuration pinned in `configs.py`, never a
repository's, so no code of a repository's runs. Its weights as transformers saves them (the
`sam2.1-hiera-*` repositories' `model.safetensors`, whose video parts are left), or as its
authors' `.pt` files have them, read with PyTorch's weights only and their names mapped as
transformers' own conversion maps them. A picture is seen squeezed to 1024 × 1024, as SAM 2 sees
it, once; each object marked (`marking.py`: a box with the points inside it, and the points to
include in no box) is then a pass of the mask decoder alone, and the mask is every object's, as
large as the picture."""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Any

import numpy as np
import torch
from configs import SAM2
from marking import objects
from networks import Failed
from PIL import Image, ImageOps
from safetensors.torch import load_file
from torch import nn
from torch.nn import functional as F

# ImageNet's mean and spread, which the picture is normalized by, and the square it's seen at.
MEAN = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
STD = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)
SIDE = 1024
PATCH = "vision_encoder.backbone.patch_embed.projection.weight"
# What a picture's network has of the authors' file: the rest is its video's memory.
IMAGE_PARTS = ("image_encoder.", "sam_mask_decoder.", "sam_prompt_encoder.", "no_mem_embed")
# The parts transformers' file has for video alone, as Sam2Model leaves them.
VIDEO = re.compile(
    r"^(memory_|mask_downsample|object_pointer_proj|temporal_positional_encoding_projection_layer"
    r"|no_memory_positional_encoding|no_object_pointer|occlusion_spatial_embedding_parameter)"
)

# The authors' names as transformers' conversion maps them (convert_sam2_to_hf.py), in order.
RENAMES = (
    ("iou_prediction_head.layers.0", "iou_prediction_head.proj_in"),
    ("iou_prediction_head.layers.1", "iou_prediction_head.layers.0"),
    ("iou_prediction_head.layers.2", "iou_prediction_head.proj_out"),
    ("mask_decoder.output_upscaling.0", "mask_decoder.upscale_conv1"),
    ("mask_decoder.output_upscaling.1", "mask_decoder.upscale_layer_norm"),
    ("mask_decoder.output_upscaling.3", "mask_decoder.upscale_conv2"),
    ("mask_downscaling.0", "mask_embed.conv1"),
    ("mask_downscaling.1", "mask_embed.layer_norm1"),
    ("mask_downscaling.3", "mask_embed.conv2"),
    ("mask_downscaling.4", "mask_embed.layer_norm2"),
    ("mask_downscaling.6", "mask_embed.conv3"),
    ("point_embeddings", "point_embed"),
    ("pe_layer.positional_encoding_gaussian_matrix", "shared_embedding.positional_embedding"),
    ("sam_prompt_encoder", "prompt_encoder"),
    ("sam_mask_decoder", "mask_decoder"),
    ("image_encoder.neck", "vision_encoder.neck"),
    ("image_encoder", "vision_encoder.backbone"),
    ("neck.0", "neck.conv1"),
    ("neck.1", "neck.layer_norm1"),
    ("neck.2", "neck.conv2"),
    ("neck.3", "neck.layer_norm2"),
    ("patch_embed.proj", "patch_embed.projection"),
    ("no_mem_embed", "no_memory_embedding"),
    (".norm", ".layer_norm"),
    ("trunk.", ""),
    ("out_proj", "o_proj"),
)
# A three-layer MLP's layers, as transformers names them, and a two-layer one's.
THREE = {"0": "proj_in", "1": "layers.0", "2": "proj_out"}
TWO = {"0": "proj_in", "1": "proj_out"}


def _renamed(key: str) -> str:
    for old, new in RENAMES:
        key = key.replace(old, new)
    if m := re.match(r"^(vision_encoder\.backbone\.blocks\.\d+\.mlp)\.layers\.(\d)\.(.+)$", key):
        return f"{m[1]}.{TWO[m[2]]}.{m[3]}"
    if m := re.match(r"^(mask_decoder\.transformer\.layers\.\d+\.mlp)\.layers\.(\d)\.(.+)$", key):
        return f"{m[1]}.{TWO[m[2]]}.{m[3]}"
    if m := re.match(
        r"^(mask_decoder\.(?:pred_obj_score_head|output_hypernetworks_mlps\.\d+))\.layers\.(\d)\.(.+)$",
        key,
    ):
        return f"{m[1]}.{THREE[m[2]]}.{m[3]}"
    if m := re.match(r"^(vision_encoder\.neck\.convs\.\d+)\.conv\.(.+)$", key):
        return f"{m[1]}.{m[2]}"
    return key


def convert(sd: dict[str, torch.Tensor]) -> dict[str, torch.Tensor]:
    """A file's weights for a picture by transformers' names: the authors' renamed and their
    four point embeddings made one, transformers' own as they are, video's parts left."""
    if isinstance(sd.get("model"), dict):
        sd = sd["model"]
    if "image_encoder.trunk.patch_embed.proj.weight" not in sd:
        return {k: v for k, v in sd.items() if not VIDEO.match(k)}
    out = {_renamed(k): v for k, v in sd.items() if k.startswith(IMAGE_PARTS)}
    points = [out.pop(f"prompt_encoder.point_embed.{i}.weight", None) for i in range(4)]
    if all(p is not None for p in points):
        out["prompt_encoder.point_embed.weight"] = torch.cat(points, dim=0)  # type: ignore[arg-type]
    if (shared := out.get("prompt_encoder.shared_embedding.positional_embedding")) is not None:
        out["shared_image_embedding.positional_embedding"] = shared
    return out


def load(path: str, dtype: torch.dtype) -> nn.Module:
    """A segment model's file as transformers' network for a picture, in system memory, its
    family said as `family`."""
    from transformers import (
        Sam2Config,
        Sam2HieraDetConfig,
        Sam2Model,
        Sam2VisionConfig,
    )

    try:
        if path.lower().endswith((".pt", ".pth")):
            raw = torch.load(path, map_location="cpu", weights_only=True)
        else:
            raw = load_file(path)
    except Exception as e:  # a pickle with more than tensors
        raise Failed(400, f"It can't be read as a segment model: {e}") from e
    if not isinstance(raw, dict):
        raise Failed(400, "It holds no state dict")
    sd = convert(raw)
    if PATCH not in sd:
        raise Failed(400, "It isn't SAM 2, the segment model JIG runs")
    width = int(sd[PATCH].shape[0])
    blocks = 1 + max(
        int(m[1]) for k in sd if (m := re.match(r"vision_encoder\.backbone\.blocks\.(\d+)\.", k))
    )
    if (width, blocks) not in SAM2:
        raise Failed(400, f"It's a SAM 2 of a size JIG doesn't run ({width} wide, {blocks} blocks)")
    c = SAM2[width, blocks]
    dims = [width * 2**i for i in range(4)]
    backbone = Sam2HieraDetConfig(
        hidden_size=width,
        embed_dim_per_stage=dims,
        num_attention_heads_per_stage=c["heads"],
        blocks_per_stage=c["blocks"],
        global_attention_blocks=c["global"],
        window_size_per_stage=c["windows"],
        window_positional_embedding_background_size=c["background"],
    )
    vision = Sam2VisionConfig(backbone_config=backbone, backbone_channel_list=dims[::-1])
    with torch.device("meta"):
        model = Sam2Model(Sam2Config(vision_config=vision))
    want = model.state_dict()
    sd = {
        k: v.to(dtype).reshape(want[k].shape) if k in want and v.is_floating_point() else v
        for k, v in sd.items()
    }
    missing, unexpected = model.load_state_dict(sd, strict=False, assign=True)
    if missing:
        raise Failed(400, f"its file is missing {len(missing)} weights, such as {missing[0]}")
    if unexpected:
        raise Failed(
            400, f"its file has {len(unexpected)} weights the model hasn't, such as {unexpected[0]}"
        )
    model.family = f"SAM 2 {c['size']}"  # type: ignore[attr-defined]
    return model.eval().requires_grad_(False)


def describe(model: nn.Module) -> dict[str, Any]:
    return {"architecture": getattr(model, "family", "")}


@torch.inference_mode()
def segment(
    model: nn.Module, image_path: str, points: list, boxes: list, folder: str
) -> dict[str, Any]:
    """A picture's objects by `model`, marked by `points` ([x, y, 1 to include or 0 to leave
    out]) and `boxes` ([left, top, right, bottom]), in its pixels from its top left: their mask,
    a grey PNG, and the picture cut out, an RGBA PNG, both of its size, in `folder`."""
    with Image.open(image_path) as im:
        im.load()
        # Turned as its EXIF says, as the Image Viewer shows it and the marks were drawn on it.
        rgba = ImageOps.exif_transpose(im).convert("RGBA")
    w, h = rgba.size
    x = torch.from_numpy(np.array(rgba.convert("RGB"))).permute(2, 0, 1)[None].float() / 255
    x = F.interpolate(x, size=(SIDE, SIDE), mode="bilinear", align_corners=False, antialias=True)
    x = (x - MEAN) / STD
    param = next(model.parameters())
    embeddings = model.get_image_embeddings(x.to(param.device, param.dtype))  # type: ignore[operator]
    sx, sy = SIDE / w, SIDE / h
    union = torch.zeros((h, w), dtype=torch.bool, device=param.device)
    for o in objects(points, boxes):
        given: dict[str, torch.Tensor] = {}
        if o["points"]:
            xy = [[p[0] * sx, p[1] * sy] for p in o["points"]]
            given["input_points"] = torch.tensor([[xy]], device=param.device, dtype=param.dtype)
            labels = [[[int(p[2]) for p in o["points"]]]]
            given["input_labels"] = torch.tensor(labels, device=param.device, dtype=torch.int32)
        if o["box"] is not None:
            b = o["box"]
            box = [[[b[0] * sx, b[1] * sy, b[2] * sx, b[3] * sy]]]
            given["input_boxes"] = torch.tensor(box, device=param.device, dtype=param.dtype)
        # One point alone is ambiguous: SAM gives three masks and the one it scores best is used.
        several = o["box"] is None and len(o["points"]) == 1
        out = model(image_embeddings=embeddings, multimask_output=several, **given)
        masks = out.pred_masks[0, 0].float()  # (masks, 256, 256)
        best = int(out.iou_scores[0, 0].float().argmax()) if several else 0
        mask = F.interpolate(
            masks[None, best : best + 1], (h, w), mode="bilinear", align_corners=False
        )
        union |= mask[0, 0] > 0
    grey = (union.to(torch.uint8) * 255).cpu().numpy()
    alpha = np.asarray(rgba.getchannel("A"), dtype=np.uint16)
    rgba.putalpha(Image.fromarray(((alpha * grey + 127) // 255).astype(np.uint8), "L"))
    name = uuid.uuid4().hex
    mask_path, cut_path = Path(folder) / f"{name}-mask.png", Path(folder) / f"{name}.png"
    Image.fromarray(grey, "L").save(mask_path, "PNG", compress_level=4)
    rgba.save(cut_path, "PNG", compress_level=4)
    return {"image": str(cut_path), "mask": str(mask_path), "width": w, "height": h}
