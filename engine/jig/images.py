"""Images as references (docs/graph/images/image-values.md#references).

An image passes between nodes as `image:<id>`, never as its bytes: the id is the first 16
characters of the file's SHA-256, so the same picture is stored once and a reference never
names two. The files are in the cache's `images/`, as written, and found there first, then in
the image resources; a chat's own folder is searched when the caller gives it.

Pillow reads every picture before it's kept, so a file that isn't one it knows, or that would
unpack to more pixels than Pillow's limit, is refused rather than stored.

Images in the cache are temporary, swept as `references.Kept` sweeps what's kept.

An EXR, which Pillow can't read, is read by `exr`: `opened` gives a picture of its first layer
as Blender's Standard view transform shows it, so what takes a picture takes one, and `put` keeps
one layer of a file (docs/graph/images/image-values.md#exr).

`describe` says what a picture is and `encode` writes it as PNG, JPEG or WebP, for Image Info and
Save Image (docs/graph/images/image-nodes.md#nodes; an EXR is written by `image_edits`); `for_model`
makes one fit to send to a model (docs/ai/models/replies-and-embeddings.md#images-in-messages), and
`for_browser` one a browser shows (docs/editors/chat/composer.md#pictures).
"""

from __future__ import annotations

import base64
import contextlib
import functools
import io
import warnings
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageOps

from . import exr, provenance, references
from .messages import Said

PREFIX = "image:"
KEEP_SECONDS = references.KEEP_SECONDS

# Pillow's formats JIG reads, with the extension a file is stored under and its type.
FORMATS: dict[str, tuple[str, str]] = {
    "PNG": (".png", "image/png"),
    "JPEG": (".jpg", "image/jpeg"),
    "WEBP": (".webp", "image/webp"),
    "GIF": (".gif", "image/gif"),
    "BMP": (".bmp", "image/bmp"),
    "TIFF": (".tiff", "image/tiff"),
    "EXR": (".exr", "image/x-exr"),
}
TYPES = {ext: kind for ext, kind in FORMATS.values()}
# The formats browsers show; a picture in another (TIFF) is shown as a PNG of it (`for_browser`).
SHOWN = {"PNG", "JPEG", "WEBP", "GIF", "BMP"}
SHOWN_EXTENSIONS = {FORMATS[kind][0] for kind in SHOWN}
# What Save Image writes, as Extract Frames' Format has it: the extension and its label. An EXR
# is written by `image_edits.as_exr_file`, the rest by `encode`.
SAVE_FORMATS = [("png", "PNG"), ("jpg", "JPEG"), ("webp", "WebP"), ("exr", "EXR")]
_PILLOW = {"png": "PNG", "jpg": "JPEG", "webp": "WEBP"}
# Extensions a file name's own is replaced by Format's for.
_PICTURES = {"png", "jpg", "jpeg", "webp", "gif", "bmp", "tif", "tiff", "exr"}
# What a picture sent to a model is kept within, which every service takes: its longer side,
# and its bytes (Anthropic's limit, 5 MB, as base64 is a third bigger again).
MODEL_SIDE = 2000
MODEL_BYTES = 3_750_000
# The sizes thumbnails are served at, their longer side in pixels (`thumbnail`): a grid's tiles.
THUMBNAIL_SIZES = (64, 128, 256, 512)
# EXIF orientations that turn the picture a quarter, so it's shown with width and height swapped.
_TURNED = {5, 6, 7, 8}
# A Pillow picture's channels by its mode, as Image Info names them (an EXR's are its own).
_CHANNELS = {"1": "Y", "L": "Y", "LA": "YA", "La": "YA", "I": "Y", "F": "Y", "RGBa": "RGBA"}


class NotAnImage(Said, ValueError):
    pass


def image_id(value: str) -> str | None:
    """The id of a reference, `image:<id>`, or None if `value` isn't one."""
    return references.ref_id(value, PREFIX)


def ids_in(text: str) -> set[str]:
    """The ids of every image reference in a text."""
    return references.ids_in(text, PREFIX)


@contextlib.contextmanager
def _reading(name: str) -> Iterator[None]:
    """Pillow's errors as NotAnImage. Its warning of a picture past its pixel limit is an error
    here, as is one twice past it, so a small file that would unpack to gigabytes is refused."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            yield
    except (Image.DecompressionBombWarning, Image.DecompressionBombError) as e:
        raise NotAnImage("{name} has more pixels than JIG reads", name=name) from e
    except NotAnImage:
        raise
    except exr.NotAnExr as e:
        raise NotAnImage(str(e)) from e
    except Exception as e:  # Pillow raises many kinds for a broken or unknown file
        raise NotAnImage("{name} isn't a picture JIG reads", name=name) from e


def _known(kind: str, name: str) -> str:
    if kind not in FORMATS:
        known = ", ".join(FORMATS)
        if not kind:
            raise NotAnImage(
                "{name} is a picture, which JIG doesn't read ({known})", name=name, known=known
            )
        raise NotAnImage(
            "{name} is {kind}, which JIG doesn't read ({known})", name=name, kind=kind, known=known
        )
    return kind


@contextlib.contextmanager
def opened(source: Path | bytes, name: str = "The file") -> Iterator[Image.Image]:
    """A picture open to read, from its file or its bytes, once Pillow says it's a format JIG
    reads (a key of FORMATS, its `format`). A broken file, one in another format or one past
    Pillow's pixel limit raises NotAnImage, as does any error while it's open."""
    if exr.is_exr(source):
        with _reading(name):
            yield exr.picture(exr.chosen(exr.layers(source, name), ""))
        return
    file = io.BytesIO(source) if isinstance(source, bytes) else source
    with _reading(name), Image.open(file) as picture:
        _known(picture.format or "", name)
        yield picture


def identify(data: bytes, name: str = "The file", same: Mapping[str, str] | None = None) -> str:
    """A picture's format (a key of FORMATS), all of it checked; `same` maps `MPO` to `JPEG`."""
    if exr.is_exr(data):
        with _reading(name):
            exr.layers(data, name)
        return "EXR"
    with _reading(name), Image.open(io.BytesIO(data)) as picture:
        kind = (same or {}).get(picture.format or "", picture.format or "")
        picture.verify()
    return _known(kind, name)


def transparent(picture: Image.Image) -> bool:
    """Whether any of a picture's pixels show what's behind it."""
    if picture.mode == "P" and "transparency" in picture.info:
        picture = picture.convert("RGBA")
    if picture.mode in ("RGBA", "LA", "PA"):
        low = picture.getchannel("A").getextrema()[0]
        return isinstance(low, (int, float)) and low < 255
    return False


def _depth(picture: Image.Image) -> str:
    """8, 16, 32 (whole numbers) or float: a Pillow picture's bits a channel, as stored."""
    tile = getattr(picture, "tile", None)  # a file's, read before it's loaded
    raw = str(tile[0][3]) if tile else ""
    if picture.mode.startswith("I;16") or ";16" in raw:
        return "16"
    if picture.mode == "F":
        return "float"
    if picture.mode == "I":
        return "16" if picture.format == "PNG" else "32"
    return "8"


def describe(path: Path) -> dict[str, Any]:
    """A picture's width and height as it's shown (a photo turned as its EXIF says), its format
    (an extension, as Save Image's Format names it), its size in bytes, whether any of it is
    transparent, its channels (RGBA, RGB, Y for grey…), its depth (8, 16, 32, half or float)
    and an EXR's layers (`exr.layer_names`), what's said of an EXR being of its first layer."""
    if exr.is_exr(path):
        with _reading(path.name):
            found = exr.layers(path, path.name)
        first = exr.chosen(found, "")
        height, width = first.planes[0].shape
        return {
            "width": width,
            "height": height,
            "format": "exr",
            "size": path.stat().st_size,
            "has_transparency": exr.transparent(first),
            "channels": "".join(first.channels),
            "depth": first.depth,
            "layers": exr.layer_names(found),
        }
    with opened(path, path.name) as picture:
        kind = picture.format or ""
        width, height = picture.size
        if picture.getexif().get(0x0112) in _TURNED:
            width, height = height, width
        depth = _depth(picture)
        mode = picture.mode
        if mode in ("P", "PA"):
            mode = "RGBA" if transparent(picture) else "RGB"
        clear = transparent(picture)
    return {
        "width": width,
        "height": height,
        "format": FORMATS[kind][0][1:],
        "size": path.stat().st_size,
        "has_transparency": clear,
        "channels": _CHANNELS.get(mode, "Y" if mode.startswith("I") else mode),
        "depth": depth,
        "layers": [],
    }


def thumbnail(path: Path, size: int) -> bytes:
    """A small copy of a picture, its longer side at most `size` (one of THUMBNAIL_SIZES; a
    smaller picture isn't enlarged), turned as its EXIF says, as WebP: a grid's tiles. A JPEG is
    decoded at a fraction of its size, so a large photo's takes a moment."""
    if size not in THUMBNAIL_SIZES:
        sizes = ", ".join(map(str, THUMBNAIL_SIZES))
        raise ValueError(f"A thumbnail is {sizes} pixels, not {size}")
    with opened(path, path.name) as picture:
        picture.draft(picture.mode, (size, size))
        small = _eight_bits(ImageOps.exif_transpose(picture))
        small = small.convert("RGBA" if transparent(small) else "RGB")
        small.thumbnail((size, size), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        small.save(out, "WEBP", quality=80)
    return out.getvalue()


def named(name: str, format: str) -> str:
    """A file name with Format's extension, replacing a picture's own (`a.jpg` saved as PNG is
    `a.png`) and added to anything else (`a.v2` is `a.v2.png`); empty is `image`."""
    name = name.strip() or "image"
    stem, dot, ext = name.rpartition(".")
    if dot and stem and ext.lower() in _PICTURES:
        name = stem
    return f"{name}.{format}"


def encode(path: Path, format: str, quality: int = 90) -> bytes:
    """A picture as a file of `format` (a key of SAVE_FORMATS but EXR), turned as its EXIF says
    as its metadata but a model's mark isn't kept; floating point as Standard shows it. Quality
    is JPEG's and WebP's; a JPEG has transparency against white. A PNG is copied as it is."""
    if format not in _PILLOW:
        known = ", ".join(_PILLOW)
        raise ValueError(f"Format is one of {known}, not {format!r}")
    with opened(path, path.name) as picture:
        if picture.format == _PILLOW[format] == "PNG" and picture.getexif().get(0x0112, 1) == 1:
            return path.read_bytes()  # its mark, anyone's, and its other chunks as they are
        made = provenance.of_file(path)
        data = _written(picture, format, quality, **provenance.pillow_options(made))
    return provenance.stamped(data, made) if format == "png" else data


def for_browser(data: bytes, name: str = "The file") -> bytes:
    """A picture as a browser can show it: as it is in a format browsers show (SHOWN), else as a
    PNG of its first page, upright, in eight bits a channel (`_written`), unmarked: only shown
    (docs/architecture/safeguards/generated-media.md#what-isnt-marked)."""
    with opened(data, name) as picture:
        if picture.format in SHOWN:
            return data
        return _written(picture, "png", fast=True)


def turned(path: Path) -> bytes | None:
    """A picture turned as its EXIF says, as a PNG (`_written`), for what reads its pixels as
    they're stored, as PyTorch's worker does; None when it's upright already."""
    with opened(path, path.name) as picture:
        if picture.getexif().get(0x0112, 1) == 1:
            return None
        return _written(picture, "png", fast=True)


def _eight_bits(picture: Image.Image) -> Image.Image:
    """Grey in 16 or 32 bits scaled to 8, as converting it would clip all but the darkest to
    white, and a float TIFF's linear values as Standard shows an EXR's; anything else as it is."""
    if picture.mode == "F":
        return Image.fromarray(exr.standard(np.asarray(picture)), "L")
    if picture.mode.startswith("I"):
        return picture.convert("I").point(lambda v: v / 256).convert("L")
    return picture


def _written(
    source: Image.Image, format: str, quality: int = 90, fast: bool = False, **options: Any
) -> bytes:
    """An open picture's current frame as a file of `format`, as `encode` says, in eight bits
    (`_eight_bits`). With `fast`, a PNG is compressed least, as one only shown is (a 4K EXR's in
    a fifth the time). `options` are Pillow's more (a model's mark)."""
    picture = _eight_bits(ImageOps.exif_transpose(source))
    clear = transparent(picture)
    if format == "jpg":
        if clear:
            rgba = picture.convert("RGBA")
            picture = Image.new("RGB", rgba.size, "white")
            picture.paste(rgba, mask=rgba.getchannel("A"))
        elif picture.mode not in ("RGB", "L"):
            picture = picture.convert("RGB")
    elif format == "webp" or picture.mode not in ("1", "L", "LA", "P", "RGB", "RGBA"):
        picture = picture.convert("RGBA" if clear else "RGB")
    out = io.BytesIO()
    saving = {"quality": quality} if format != "png" else {"compress_level": 1} if fast else {}
    picture.save(out, _PILLOW[format], **saving, **options)
    return out.getvalue()


@functools.lru_cache(maxsize=32)
def for_model(path: Path) -> bytes:
    """A picture as a model is sent it: a PNG or JPEG as it is when it's within MODEL_SIDE and
    MODEL_BYTES and needs no turning, else turned as its EXIF says, scaled to fit, and saved as
    PNG when it has transparency, as JPEG otherwise or when a PNG is still too big. Kept for the
    calls after, as an agent sends the same pictures each round; a file's content never changes,
    as its name is its id."""
    data = path.read_bytes()
    with opened(data, path.name) as picture:
        upright = picture.getexif().get(0x0112, 1) == 1
        if (
            picture.format in ("PNG", "JPEG")
            and upright
            and max(picture.size) <= MODEL_SIDE
            and len(data) <= MODEL_BYTES
        ):
            return data
        picture = ImageOps.exif_transpose(picture)
        picture.thumbnail((MODEL_SIDE, MODEL_SIDE))
        out = io.BytesIO()
        if transparent(picture):
            picture.convert("RGBA").save(out, "PNG")
            if out.tell() <= MODEL_BYTES:
                return out.getvalue()
            rgba = picture.convert("RGBA")
            picture = Image.new("RGB", rgba.size, "white")
            picture.paste(rgba, mask=rgba.getchannel("A"))
            out = io.BytesIO()
        picture.convert("RGB").save(out, "JPEG", quality=90)
    return out.getvalue()


class Images(references.Kept):
    """The images in the cache, and where else a reference is looked for."""

    def __init__(self, folder: Path, resources: Path) -> None:
        super().__init__(folder)
        self.resources = resources

    def put(
        self, data: bytes, name: str = "The file", *, shown: bool = False, layer: str = ""
    ) -> str:
        """Keep a picture's bytes, returning its reference. One already kept has its time set
        to now, as if it had just been made. An EXR of more than one layer, or of one named, is
        kept as one of `layer` alone (`exr.kept`; empty is its unnamed one, else its first);
        `layer` is refused for any other picture. With `shown`, one browsers don't show is kept
        as the PNG `for_browser` makes of it instead."""
        kind = ""
        if exr.is_exr(data):
            with _reading(name):
                every = exr.layers(data, name)
                if layer or len(every) > 1 or every[0].name:  # a prefix is dropped too
                    mark = provenance.exr_header(None, exr.header(data))  # kept with it
                    data = exr.kept(exr.chosen(every, layer, name), mark)
            kind = "EXR"
        elif layer:
            raise NotAnImage("{name} isn't an EXR, so it has no layers", name=name)
        if shown:
            data = for_browser(data, name)
            kind = ""
        ext = FORMATS[kind or identify(data, name)][0]
        found = references.content_id(data)
        self.write(self.folder / f"{found}{ext}", data)
        return PREFIX + found

    def find(self, found: str, also: Iterable[Path] = ()) -> Path | None:
        """The file of an id: in the cache, then the resources, then the folders in `also`."""
        if not references.ID.fullmatch(found):
            return None
        for folder in (self.folder, self.resources, *also):
            for ext in TYPES:
                path = folder / f"{found}{ext}"
                if path.is_file():
                    return path
        return None


# The longest side of a contact's photo, which its vCard carries (docs/communication/contacts.md).
PHOTO_SIDE = 512


def for_contact(data: bytes, name: str = "The file") -> str:
    """A picture as a contact's photo: upright, its longest side at most PHOTO_SIDE, as a
    `data:` address, PNG when it has transparency and JPEG otherwise."""
    with opened(data, name) as picture:
        picture = ImageOps.exif_transpose(picture)
        picture.thumbnail((PHOTO_SIDE, PHOTO_SIDE))
        out = io.BytesIO()
        if transparent(picture):
            picture.convert("RGBA").save(out, "PNG")
            kind = "png"
        else:
            picture.convert("RGB").save(out, "JPEG", quality=85)
            kind = "jpeg"
    return f"data:image/{kind};base64,{base64.b64encode(out.getvalue()).decode()}"
