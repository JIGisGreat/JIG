"""Where generated media came from (docs/architecture/safeguards/generated-media.md): what a
model made says so in its metadata, JIG, the models, and that a model made it, in the file
itself, so it travels with an image reference, a sound in the cache and whatever's saved of them.

`Made` is that mark (`mark.py`): `made` for what a model made whole (IPTC's digital source type
`trainedAlgorithmicMedia`), `edited` for a picture a model changed (an upscale, faces restored,
a picture sampled again: `compositeWithTrainedAlgorithmicMedia`), with the model files' names.
The prompt is never written.

Written as each format takes it (`writing.py`: `stamped`, `pillow_options`, `exr_header`,
`media_tags`), never over what a person or another program wrote:

- **PNG:** XMP in an `iTXt` chunk (`XML:com.adobe.xmp`), and `iTXt` Software, Source (the
  models, PNG's "device used to create the image") and Comment (the mark in words), UTF-8.
- **JPEG and WebP:** the same XMP, and EXIF's Software.
- **EXR:** header attributes, `comments` (the words), `software`, `digitalSourceType` and
  `aiSystemUsed`.
- **WAV:** its `LIST` `INFO` chunk's ICMT (the words) and ISFT.
- **Saved video and sound:** FFmpeg's `comment` (the words), which every container Save Media
  writes but GIF and AAC keeps, and `digital_source_type` and `ai_system_used`, which Matroska,
  WebM, FLAC, Ogg and MP3 keep.

`of_file` reads it back from any of them (`reading.py`), the words alone where that's all a
format keeps, so an edit, Save Image and Save Media carry it on."""

from .mark import Made, joined, listed, model_name, names
from .reading import from_header, from_tags, from_words, from_xmp, of_bytes, of_file
from .writing import EXR_KEYS, bare, exr_header, media_tags, pillow_options, stamped, xmp

__all__ = [
    "EXR_KEYS",
    "Made",
    "bare",
    "exr_header",
    "from_header",
    "from_tags",
    "from_words",
    "from_xmp",
    "joined",
    "listed",
    "media_tags",
    "model_name",
    "names",
    "of_bytes",
    "of_file",
    "pillow_options",
    "stamped",
    "xmp",
]
