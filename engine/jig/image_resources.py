"""Images kept as resources (docs/graph/images/image-values.md#images-as-resources).

Each is `<id>.webp` in the resources' folder, its name, description and catalogue in `<id>.json`
beside it, and a small copy for the Resource Manager's tiles in `thumbnails/`. The id is the
WebP's own (`references.content_id`), so its key is the same `image:<id>` reference an Image
socket takes, and `Images.find` finds it.

`clean` makes a picture fit to keep: turned as its EXIF says, its metadata dropped but a model's
mark (docs/architecture/safeguards/generated-media.md), in sRGB, its longer side at most SIDE, as
WebP. A picture that's already that is kept as it is, so its id doesn't change when it's
imported again (as undoing a delete does).
"""

from __future__ import annotations

import io
import json
import shutil
from pathlib import Path
from typing import Any

from PIL import Image, ImageCms, ImageOps

from . import images, provenance, references
from .files.writing import write_bytes
from .storage import ReadCache

SIDE = 2048
THUMBNAIL = 256
QUALITY = 90
# What its record holds.
FIELDS = ("name", "description", "catalogue", "width", "height")
# What a WebP keeps that a clean one doesn't.
_METADATA = ("exif", "icc_profile", "xmp")


def _srgb(picture: Image.Image) -> Image.Image:
    """A picture converted from its colour profile, if it has one, to sRGB."""
    profile = picture.info.get("icc_profile")
    if not profile:
        return picture
    clear = picture.mode in ("RGBA", "LA", "PA") or "transparency" in picture.info
    rgb = picture.convert("RGBA" if clear else "RGB")
    try:
        source = ImageCms.ImageCmsProfile(io.BytesIO(profile))
        target = ImageCms.createProfile("sRGB")
        converted = ImageCms.profileToProfile(rgb, source, target, outputMode=rgb.mode)
    except (ImageCms.PyCMSError, OSError, ValueError):
        return rgb  # A broken profile: its pixels as they are.
    return converted if converted is not None else rgb


def clean(data: bytes, name: str = "The file", side: int = SIDE) -> bytes:
    """A picture as an image resource is kept (the module's docstring), its longer side at most
    `side` (an asset's preview is smaller). An animation's first frame. Raises
    `images.NotAnImage` for a file Pillow doesn't read."""
    images.identify(data, name)
    found = provenance.of_bytes(data)
    # A model's mark is kept, as JIG writes it (not another program's packet, which may say more).
    made = provenance.Made(found.kind, found.models) if found else None
    with images.opened(data, name) as opened:
        xmp = opened.info.get("xmp")
        if (
            opened.format == "WEBP"
            and max(opened.size) <= side
            and not getattr(opened, "is_animated", False)
            and not any(opened.info.get(k) for k in _METADATA if k != "xmp")
            and (not xmp or provenance.bare(xmp.decode() if isinstance(xmp, bytes) else xmp))
        ):
            return data
        picture = _srgb(ImageOps.exif_transpose(opened))
        picture.thumbnail((side, side), Image.Resampling.LANCZOS)
        clear = images.transparent(picture)
        picture = picture.convert("RGBA" if clear else "RGB")
        out = io.BytesIO()
        mark = {"xmp": provenance.xmp(made).encode()} if made else {}
        picture.save(out, "WEBP", quality=QUALITY, **mark)
    return out.getvalue()


def _thumbnail(source: Path) -> bytes:
    with Image.open(source) as picture:
        picture.thumbnail((THUMBNAIL, THUMBNAIL), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        picture.save(out, "WEBP", quality=80)
    return out.getvalue()


def _name_of(path: Path) -> dict[str, str]:
    try:
        kept = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(kept, dict):
        return {}
    return {"name": str(kept.get("name") or ""), "description": str(kept.get("description") or "")}


class ImageResources:
    """The folder of image resources."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        # Each record's name and description, for Find Anything, read again when it changes.
        self._names: ReadCache[dict[str, str]] = ReadCache()

    def file(self, found: str) -> Path:
        return self.folder / f"{found}.webp"

    def _meta_path(self, found: str) -> Path:
        return self.folder / f"{found}.json"

    def has(self, found: str) -> bool:
        return bool(references.ID.fullmatch(found)) and self.file(found).is_file()

    def meta(self, found: str) -> dict[str, Any]:
        """Its name, description, catalogue, width and height, and `updated`, its record's
        time."""
        path = self._meta_path(found)
        try:
            kept = json.loads(path.read_text(encoding="utf-8"))
            updated = path.stat().st_mtime
        except (OSError, ValueError):
            kept, updated = {}, self.file(found).stat().st_mtime
        return {
            "name": str(kept.get("name") or found),
            "description": str(kept.get("description") or ""),
            "catalogue": kept.get("catalogue") or None,
            "width": int(kept.get("width") or 0),
            "height": int(kept.get("height") or 0),
            "updated": updated,
        }

    def names(self) -> list[tuple[str, str, str]]:
        """Each one's id, name and description, for Find Anything (`operations/finding.py`): a
        record is read again only when it changes."""
        out: list[tuple[str, str, str]] = []
        paths = []
        for found in self.ids():
            path = self._meta_path(found)
            paths.append(path)
            kept = self._names.get(path, _name_of) or {}
            out.append((found, kept.get("name") or found, kept.get("description") or ""))
        self._names.keep(paths)
        return out

    def meta_kept(self, found: str) -> bool:
        return self._meta_path(found).is_file()

    def set_meta(self, found: str, meta: dict[str, Any]) -> None:
        kept = {k: meta.get(k) for k in FIELDS}
        write_bytes(self._meta_path(found), json.dumps(kept, indent=2).encode())

    def ids(self) -> list[str]:
        if not self.folder.is_dir():
            return []
        return sorted(p.stem for p in self.folder.glob("*.webp") if references.ID.fullmatch(p.stem))

    def add(self, data: bytes) -> str:
        """Keep a clean picture's bytes (`clean`), returning its id."""
        found = references.content_id(data)
        if not self.file(found).is_file():
            write_bytes(self.file(found), data)
        return found

    def thumbnail(self, found: str) -> Path:
        """The small copy for a tile, made the first time it's asked for."""
        path = self.folder / "thumbnails" / f"{found}.webp"
        if not path.is_file():
            write_bytes(path, _thumbnail(self.file(found)))
        return path

    def remove(self, found: str, into: Path) -> None:
        """Move its picture into `into` (the cache's images, where it's kept as long as one
        there is, so undo can bring it back) and forget its record and thumbnail."""
        into.mkdir(parents=True, exist_ok=True)
        shutil.move(self.file(found), into / f"{found}.webp")
        self._meta_path(found).unlink(missing_ok=True)
        (self.folder / "thumbnails" / f"{found}.webp").unlink(missing_ok=True)
