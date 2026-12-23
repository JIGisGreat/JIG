"""Socket types: the data types that flow along links.

Each type has a colour (Blender's socket colours where Blender has an equivalent), an optional
inline widget for unconnected inputs, and a default value. `conversions.py` decides which output
types link into which input types, and `coercion.py` makes a value match its type; `types.py` is
what callers import.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from . import curves, marks


@dataclass(frozen=True)
class SocketType:
    id: str
    label: str
    colour: str
    widget: str | None = None
    default: Any = None
    # Python values accepted as-is for this type, used to validate defaults.
    python: tuple[type, ...] = field(default_factory=tuple)

    def descriptor(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "colour": self.colour,
            "widget": self.widget,
            "default": self.default,
        }


FLOAT = SocketType("float", "Float", "#a1a1a1", "number", 0.0, (int, float))
INT = SocketType("int", "Integer", "#598c5c", "number", 0, (int,))
BOOL = SocketType("bool", "Boolean", "#cca6d6", "toggle", False, (bool,))
STRING = SocketType("string", "String", "#70b2ff", "text", "", (str,))
ENUM = SocketType("enum", "Menu", "#4d4d4d", "enum", "", (str,))
COLOUR = SocketType("colour", "Colour", "#c7c729", "colour", "#ffffffff", (str,))
IMAGE = SocketType("image", "Image", "#633863")
JSON = SocketType("json", "JSON", "#d68a3a")
# A list a person sets by hand (docs/graph/model.md#sockets-and-types): text, or records of named
# fields where a layout's parameter names them
# (docs/editors/layout-editor/interface-and-bindings.md#list-parameters). Its widget adds, removes
# and reorders items; JSON and text convert to it.
LIST = SocketType("list", "List", "#8a9fd1", "list", [], (list,))
# A chart (docs/graph/charts.md): an Apache ECharts option, an object, drawn where it's shown.
CHART = SocketType("chart", "Chart", "#46b4d8", None, None, (dict,))
# Video or sound and what to do to it (docs/nodes/media/README.md): a recipe, {source, steps}, that
# only Save Media encodes, as geometry passes along Blender's Geometry sockets. A path is Media
# with no steps.
MEDIA = SocketType("media", "Media", "#e0609a")
# A mesh and instances, as Blender's Geometry (docs/nodes/geometry/the-value.md): its reference,
# `geometry:<id>`, and its counts, so a Preview shows them; a 3D file's path is geometry too.
GEOMETRY = SocketType("geometry", "Geometry", "#00d6a3", None, None, (dict,))
ANY = SocketType("any", "Any", "#ffffff")
# Generating images (docs/ai/models/generating-images.md), in ComfyUI's colours: a loader's
# description of a part ({file, family, weight}), a conditioning (`tensor:<id>`), a latent
# ({tensor, width, height, batch}), noise ({seed}), sigmas (a list of numbers) and a guider
# ({model, positive, negative, cfg}).
DIFFUSION_MODEL = SocketType("diffusion_model", "Diffusion Model", "#b39ddb", None, None, (dict,))
TEXT_ENCODER = SocketType("text_encoder", "Text Encoder", "#ffd500", None, None, (dict,))
VAE = SocketType("vae", "VAE", "#ff6e6e", None, None, (dict,))
CONDITIONING = SocketType("conditioning", "Conditioning", "#ffa931", None, None, (str,))
LATENT = SocketType("latent", "Latent", "#ff9cf9", None, None, (dict,))
NOISE = SocketType("noise", "Noise", "#b0b0b0", None, None, (dict,))
SIGMAS = SocketType("sigmas", "Sigmas", "#cdffcd", None, None, (list,))
GUIDER = SocketType("guider", "Guider", "#66ffff", None, None, (dict,))
# A ControlNet, as Load ControlNet describes it (docs/ai/models/controlnets.md#controlnets).
CONTROLNET = SocketType("controlnet", "ControlNet", "#00d78d", None, None, (dict,))
# An upscale model, a face restorer, a face detector and a depth model, as their loaders describe
# them (docs/ai/models/editing-images.md#upscaling, #restoring-faces, #estimating-depth).
UPSCALE_MODEL = SocketType("upscale_model", "Upscale Model", "#8fcf8f", None, None, (dict,))
FACE_RESTORER = SocketType("face_restorer", "Face Restorer", "#e0a98a", None, None, (dict,))
FACE_DETECTOR = SocketType("face_detector", "Face Detector", "#c98fcf", None, None, (dict,))
DEPTH_MODEL = SocketType("depth_model", "Depth Model", "#8fb4cf", None, None, (dict,))
BACKGROUND_MODEL = SocketType(
    "background_model", "Background Model", "#cfc28f", None, None, (dict,)
)
SEGMENT_MODEL = SocketType("segment_model", "Segment Model", "#8fcfc2", None, None, (dict,))
SPEECH_MODEL = SocketType("speech_model", "Speech Model", "#cf8fb4", None, None, (dict,))
# Load Music Model's three files, for Generate Music (docs/ai/models/sound-and-3d.md#making-music).
MUSIC_MODEL = SocketType("music_model", "Music Model", "#a88fcf", None, None, (dict,))
# Load 3D Model's three files, for Generate Geometry
# (docs/ai/models/sound-and-3d.md#generating-geometry).
MODEL_3D = SocketType("model_3d", "3D Model", "#5fbf9f", None, None, (dict,))
# What's marked on a picture for Segment (docs/ai/models/editing-images.md#segmenting): points and
# boxes in its pixels, `marks.py`; its widget says how many, and opens the Image Viewer to draw
# them.
MARKS = SocketType("marks", "Marks", "#e08f8f", "marks", marks.default(), (dict,))
# Notes, as MIDI has them (docs/nodes/notes.md#notes): a list of each one's pitch, start and
# length in steps, velocity and channel, `music/notes.py`.
NOTES = SocketType("notes", "Notes", "#e6c86e", None, [], (list,))
# A chat history: [{"role": "user" | "assistant" | "system", "content": str}, ...]
MESSAGES = SocketType("messages", "Messages", "#3fb8a5", None, [], (list,))
# What an agent can use (docs/ai/tools/choosing-tools.md): a list of entries, each a node type, a
# workflow asset, an agent, a node category or an asset catalogue, with the inputs the user set and
# its approval setting. Its widget is the tool picker.
TOOLS = SocketType("tools", "Tools", "#e0758a", "tools", [], (list,))
# A model, as its connection and its name, `ollama:qwen3:8b`, or a bare name that whichever
# connection has it serves; empty for the default of its kind
# (docs/ai/models/connections.md#the-model-value). Its widget is the model picker, which offers the
# models of the input's subtype, one of MODEL_KINDS.
MODEL = SocketType("model", "Model", "#8fd65c", "model", "", (str,))
ModelKind = Literal["chat", "embedding", "vision", "image"]
MODEL_KINDS: tuple[ModelKind, ...] = ("chat", "embedding", "vision", "image")
# The kinds Default Models keeps (docs/ai/models/connections.md#the-model-value): the models',
# speech, a Whisper file in `speech_models/` that dictation hears with
# (docs/editors/window/status-bar.md#dictation), voice, a Phonon file there that reads replies
# aloud (docs/editors/chat/composer.md#reading-aloud), and the text encoder and VAE files a default
# image model that's a diffusion model needs beside it.
DEFAULT_KINDS: tuple[str, ...] = (*MODEL_KINDS, "speech", "voice", "text_encoder", "vae")
# Each one's name, as a menu offers it.
DEFAULT_LABELS = {"text_encoder": "Text Encoder", "vae": "VAE"}
# Skills an agent can load (docs/ai/skills/README.md): skill assets or catalogues of them.
SKILLS = SocketType("skills", "Skills", "#b48ce0", "skills", [], (list,))
# Vectors of 2, 3 and 4 numbers (x, y, z, w), as Blender's vector sockets of each dimension: one
# colour and one widget, a field per number.
VECTOR2 = SocketType("vector2", "Vector 2D", "#6363c7", "vector", [0.0, 0.0], (list,))
VECTOR3 = SocketType("vector3", "Vector 3D", "#6363c7", "vector", [0.0, 0.0, 0.0], (list,))
VECTOR4 = SocketType("vector4", "Vector 4D", "#6363c7", "vector", [0.0, 0.0, 0.0, 0.0], (list,))
# A curve for each channel of a kind, Blender's curve mapping, as RGB Curves'
# (docs/graph/nodes/README.md #curves): its widget the curve editor, its channels the input's
# subtype, one of CURVE_KINDS. Blender's can't be linked; JIG's, as every input, can, and converts
# to and from JSON.
CURVE = SocketType("curve", "Curve", "#c9a0dc", "curve", curves.default(), (dict,))
CurveKind = Literal["rgb"]
# Each vector type's number of components.
DIMENSIONS: dict[str, int] = {"vector2": 2, "vector3": 3, "vector4": 4}
# MaterialX's Shader and Material, in Blender's shader sockets' colours; its values are JIG's own
# sockets (`materials/values.py`). A Shader links only into another (docs/nodes/materials.md).
MATERIALX = (
    SocketType("shader", "Shader", "#63c763", None, None, (dict,)),
    SocketType("material", "Material", "#eb7582", None, None, (dict,)),
)

BUILTIN_TYPES: tuple[SocketType, ...] = (
    FLOAT,
    INT,
    BOOL,
    STRING,
    ENUM,
    COLOUR,
    VECTOR2,
    VECTOR3,
    VECTOR4,
    CURVE,
    IMAGE,
    MEDIA,
    GEOMETRY,
    NOTES,
    JSON,
    LIST,
    CHART,
    MESSAGES,
    MODEL,
    TOOLS,
    SKILLS,
    DIFFUSION_MODEL,
    TEXT_ENCODER,
    VAE,
    CONDITIONING,
    LATENT,
    NOISE,
    SIGMAS,
    GUIDER,
    CONTROLNET,
    UPSCALE_MODEL,
    FACE_RESTORER,
    FACE_DETECTOR,
    DEPTH_MODEL,
    BACKGROUND_MODEL,
    SEGMENT_MODEL,
    SPEECH_MODEL,
    MUSIC_MODEL,
    MODEL_3D,
    MARKS,
    *MATERIALX,
    ANY,
)

# Python annotations accepted in place of a SocketType when declaring sockets.
PYTHON_ALIASES: dict[type, SocketType] = {float: FLOAT, int: INT, bool: BOOL, str: STRING}


def resolve(t: SocketType | type | str, types: dict[str, SocketType]) -> SocketType:
    """Turn a socket declaration's type (SocketType, Python type or type id) into a SocketType."""
    if isinstance(t, SocketType):
        return t
    if isinstance(t, type) and t in PYTHON_ALIASES:
        return PYTHON_ALIASES[t]
    if isinstance(t, str) and t in types:
        return types[t]
    raise TypeError(f"unknown socket type: {t!r}")
