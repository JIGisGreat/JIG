"""Video and audio for the Media nodes (docs/nodes/media/README.md), through FFmpeg's `ffmpeg` and
`ffprobe` programs as Run Command runs programs (`process.run_command`), with the engine's
environment.

A **Media** value is a recipe, as Geometry Nodes passes geometry along: what it starts from and
the steps to take (`{"source": "/path/clip.mp4", "steps": [{"op": "trim", …}]}`). It starts from
a file, a sequence of pictures (`images`), recipes end to end (`concat`) or sound made
(`generate`, `generators.py`); sound effects are steps (`effects.py`), and Mix Audio's, Replace
Audio's and Reverb's steps hold the recipe their sound comes from. The nodes only add steps;
Save Media and Extract Frames run FFmpeg, once, so a whole recipe is one encode with no files
between. A path is Media too, with no steps, so a model can give a file's name, and a model is
given a recipe as a reference, `media:<id>` (`references.py`), to pass on whole.

A recipe becomes FFmpeg's inputs, a file each, and one filter graph (`_Graph`). The trims before
anything that changes timing but Speed become an input's seek (`-ss`, `-t`), which is quick and
frame-exact; the other steps are filters. Encoders are FFmpeg's own: a GPU's (NVENC, VA-API,
Quick Sync, AMF, VideoToolbox) when Hardware asks for one, or with Auto when one works, else the
CPU's. Whether a GPU encoder works is found by a tiny encode, once.

Errors are `MediaError`s in words, `Invalid` for what was asked."""

from .effects import DYNAMICS, ECHOES, EQUALIZERS, MODULATIONS
from .encoders import (
    AUDIO_CODECS,
    CPU_ENCODERS,
    GPU_ENCODERS,
    HARDWARE,
    QUALITY,
    SPEEDS,
    VIDEO_CODECS,
)
from .encoding import (
    CONTAINERS,
    FORMATS,
    Plan,
    container,
    encode,
    frame_name,
    named,
    plan,
    plan_frames,
)
from .generators import NOISES, WAVEFORMS, generated
from .peaks import Peaks
from .proxies import Proxies
from .reading import QUICK, Invalid, MediaError, probe, program, reason, run, summary
from .recipes import (
    AUDIO_OPERATIONS,
    FLIP_AXES,
    FRAME_FORMATS,
    FRAME_MODES,
    FRAME_RATE,
    LOUDNESS,
    PICTURES,
    TRANSFORMS,
    concatenate,
    files_read,
    folder_pictures,
    leaves,
    pictures,
    recipe,
    source,
    title,
    trim,
    with_step,
)
from .references import PREFIX, Recipes, ids_in, resolved
from .thumbnails import Frames

__all__ = [
    "QUICK",
    "AUDIO_CODECS",
    "AUDIO_OPERATIONS",
    "CONTAINERS",
    "CPU_ENCODERS",
    "FLIP_AXES",
    "DYNAMICS",
    "ECHOES",
    "EQUALIZERS",
    "MODULATIONS",
    "NOISES",
    "WAVEFORMS",
    "generated",
    "FORMATS",
    "FRAME_FORMATS",
    "FRAME_MODES",
    "FRAME_RATE",
    "GPU_ENCODERS",
    "HARDWARE",
    "LOUDNESS",
    "PICTURES",
    "PREFIX",
    "QUALITY",
    "SPEEDS",
    "TRANSFORMS",
    "VIDEO_CODECS",
    "Invalid",
    "MediaError",
    "Plan",
    "Peaks",
    "Frames",
    "Proxies",
    "Recipes",
    "concatenate",
    "container",
    "encode",
    "files_read",
    "folder_pictures",
    "ids_in",
    "frame_name",
    "leaves",
    "named",
    "pictures",
    "plan",
    "plan_frames",
    "probe",
    "program",
    "reason",
    "recipe",
    "resolved",
    "run",
    "source",
    "summary",
    "title",
    "trim",
    "with_step",
]
