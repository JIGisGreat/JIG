"""What JIG can rebuild, in the cache folder
(docs/architecture/deployment/running.md#files-and-storage): `CachePaths`, the part of `Paths` for
it."""

from __future__ import annotations

from pathlib import Path


class CachePaths:
    """Scratch space and what runs made, by content, in `cache`: safe to delete while the engine
    is stopped."""

    cache: Path

    @property
    def mail_bodies(self) -> Path:
        """Messages' bodies, kept as they're opened
        (docs/communication/mail/servers-and-syncing.md#messages)."""
        return self.cache / "mail"

    @property
    def tmp(self) -> Path:
        return self.cache / "tmp"

    @property
    def images(self) -> Path:
        """Images runs made or read, by their content
        (docs/graph/images/image-values.md#references)."""
        return self.cache / "images"

    @property
    def media(self) -> Path:
        """Media's recipes for models, by content
        (docs/graph/images/image-values.md#media-as-references)."""
        return self.cache / "media"

    @property
    def proxies(self) -> Path:
        """Media encoded for the browser to play (docs/nodes/media/recipes.md#playing-media)."""
        return self.cache / "proxies"

    @property
    def peaks(self) -> Path:
        """Sounds' waveforms, for drawing them (docs/editors/sequencer.md#waveforms)."""
        return self.cache / "peaks"

    @property
    def frames(self) -> Path:
        """Strips' frames, for their thumbnails (docs/editors/sequencer.md#thumbnails)."""
        return self.cache / "frames"

    @property
    def synth(self) -> Path:
        """Notes played by the synth, as WAVs (docs/nodes/notes.md#the-synth)."""
        return self.cache / "synth"

    @property
    def geometry(self) -> Path:
        """Geometry runs made or read, by its content (docs/nodes/geometry/the-value.md)."""
        return self.cache / "geometry"

    @property
    def materials(self) -> Path:
        """Materials runs made or read, MaterialX documents by their content
        (docs/nodes/materials.md#the-material-value)."""
        return self.cache / "material"

    @property
    def geometry_thumbnails(self) -> Path:
        """3D files' thumbnails the editor drew (docs/editors/file-browser/previews.md#3d-files)."""
        return self.cache / "geometry-thumbnails"

    @property
    def tensors(self) -> Path:
        """The image nodes' conditionings and latents (docs/ai/models/generating-images.md)."""
        return self.cache / "tensors"

    @property
    def deleted_records(self) -> Path:
        """A deleted calendar's events and address book's contacts, kept to undo the deletion
        after a restart (docs/communication/calendar/operations.md)."""
        return self.cache / "deleted"
