"""The preprocessors' models (docs/ai/models/controlnets.md#preprocessing): lllyasviel/Annotators'
files, which ControlNet 1.1's preprocessors were made with, and DWPose's two ONNX files. Each is
downloaded from the hub the first time it's used, pinned by the repository's commit and its file's
SHA-256, as Speak Text's voices are (`voices.py`), and kept in the cache's `preprocessors/`."""

from __future__ import annotations

# Each repository, at its commit.
ANNOTATORS = ("lllyasviel/Annotators", "982e7edaec38759d914a963c48c4726685de7d96")
DWPOSE = ("yzd-v/DWPose", "1a7144101628d69ee7a3768d1ee3a094070dc388")

# Each model by its key: its repository, its file there, its name said when it can't be
# downloaded, and its file's SHA-256.
MODELS = {
    "line_art": (
        ANNOTATORS,
        "sk_model.pth",
        "Line Art's model",
        "c686ced2a666b4850b4bb6ccf0748031c3eda9f822de73a34b8979970d90f0c6",
    ),
    "line_art_coarse": (
        ANNOTATORS,
        "sk_model2.pth",
        "Line Art's coarse model",
        "30a534781061f34e83bb9406b4335da4ff2616c95d22a585c1245aa8363e74e0",
    ),
    "hed": (
        ANNOTATORS,
        "ControlNetHED.pth",
        "HED's model",
        "5ca93762ffd68a29fee1af9d495bf6aab80ae86f08905fb35472a083a4c7a8fa",
    ),
    "pose_detector": (
        DWPOSE,
        "yolox_l.onnx",
        "DWPose's person detector",
        "7860ae79de6c89a3c1eb72ae9a2756c0ccfbe04b7791bb5880afabd97855a411",
    ),
    "pose": (
        DWPOSE,
        "dw-ll_ucoco_384.onnx",
        "DWPose's pose model",
        "724f4ff2439ed61afb86fb8a1951ec39c6220682803b4a8bd4f598cd913b1843",
    ),
}
