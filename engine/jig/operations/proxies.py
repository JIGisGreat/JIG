"""Playing Media in the browser (docs/nodes/media/recipes.md#playing-media), over
`media/proxies.py`: a file the browser plays is sent as it is, and anything else is encoded as a
proxy in the cache, once, while it's first shown, its progress announced as `proxies` changes. A
proxy is the cache's, not the user's data, so it has no node: Save Media is how a workflow writes
Media. A sound's peaks, for its waveform, are the cache's too (`media/peaks.py`)."""

from __future__ import annotations

import asyncio
import contextlib
import functools
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .. import files, media
from ..media import peaks, proxies, thumbnails
from ..messages import said_of
from .base import Invalid, Unavailable
from .media import MediaOps

# How often a proxy's progress is announced, in seconds.
PROGRESS_EVERY = 0.25
# Thumbnails FFmpeg draws at once: a folder of videos shown asks for them all together.
THUMBNAILS_AT_ONCE = 3
# Proxies FFmpeg encodes at once: the rest wait their turn, at progress 0.
PROXIES_AT_ONCE = 2
# Sounds FFmpeg reads for their peaks at once: a sequence shown asks for every strip's.
PEAKS_AT_ONCE = 2


@dataclass
class Proxying:
    """A proxy being made, or one that failed, until it's asked for again."""

    task: asyncio.Task | None = None
    progress: float = 0.0
    error: Exception | None = None
    said: float = field(default=0.0)


class ProxyOps(MediaOps):
    _thumbnailing: asyncio.Semaphore | None = None
    _proxying: asyncio.Semaphore | None = None
    _peaking: asyncio.Semaphore | None = None

    @functools.cached_property
    def peaks(self) -> media.Peaks:
        """Sounds' peaks in the cache, and those being read."""
        return media.Peaks(self.paths.peaks)

    @functools.cached_property
    def frames(self) -> media.Frames:
        """Strips' frames in the cache, and those being drawn."""
        return media.Frames(self.paths.frames)

    async def media_playback(
        self, value: Any, size: int = 0, sound: bool = False
    ) -> dict[str, Any]:
        """How the browser plays Media (a recipe, or a path): `file`, the source as it is, when
        the recipe has no steps and the browser plays it; otherwise `proxy`, its id, made now
        if it isn't yet (`ready` false, its progress announced), at `size` percent (25, 50, 75
        or 100; 0 for the smallest at least 640 wide). With what it gives: its length, size,
        frame rate, and whether it has video and sound. With `sound`, for its sound alone (Play
        Media's): a proxy is its sound alone, and Media with no sound is an error."""
        env = self._program_env()
        try:
            recipe = media.recipe(value, self.paths.files)
            infos = await self._probed(recipe, env)
            shape = proxies.shape(recipe, infos)
        except media.Invalid as e:
            raise Invalid(str(e)) from e
        except media.MediaError as e:
            raise Unavailable(str(e)) from e
        if not shape["video"] and not shape["audio"]:
            raise Invalid("{name} has no video or sound to play", name=media.title(recipe))
        if sound and not shape["audio"]:
            raise Invalid("{name} has no sound to play", name=media.title(recipe))
        source = recipe.get("source")
        if not recipe["steps"] and source and proxies.playable(Path(source), infos[source]):
            return {"file": source, "ready": True, **shape}
        if sound:
            # Its sound alone, an M4A, named apart from the video's proxies by its size, 0.
            shape = {**shape, "video": False, "width": 0, "height": 0, "frame_rate": 0}
        pct = 0 if sound else proxies.size_for(shape["width"], size)
        found = proxies.proxy_id(recipe, pct)
        out = {"proxy": found, "size": pct, **shape}
        if self.proxies.shown(found) is not None:
            return {**out, "ready": True, "progress": 1.0}
        job = self.proxies.making.get(found)
        if job is not None and job.error is not None:
            # Said once, then tried again the next time it's asked for.
            del self.proxies.making[found]
            raise Unavailable(
                "The proxy for {name} couldn't be made: {error}",
                name=media.title(recipe),
                error=str(job.error),
            )
        if job is None:
            job = self.proxies.making[found] = Proxying()
            job.task = asyncio.create_task(
                self._queued_proxy(found, recipe, infos, shape, pct, job)
            )
        return {**out, "ready": False, "progress": job.progress}

    def media_proxy(self, found: str) -> Path:
        """A proxy's file, to send, its time set to now since it's being shown."""
        path = self.proxies.shown(found)
        if path is None:
            raise Invalid("There's no proxy {id}: it was swept, so ask for it again", id=found)
        return path

    async def media_thumbnail(self, path: str | Path, size: int = 256) -> bytes:
        """A video's frame as a JPEG `size` pixels on its longer side, not kept: the File
        Browser's thumbnails and a collection's (`media/thumbnails.py`)."""
        env = self._program_env()
        try:
            source = media.source(self.paths.files, path)
            info = await media.probe(source, env)
            if not info["width"]:
                raise Invalid("{name} has no video to draw", name=source.name)
            return await self._draw_frame(source, thumbnails.moment(info["duration"]), size, env)
        except media.Invalid as e:
            raise Invalid(str(e)) from e
        except (media.MediaError, OSError) as e:
            raise Unavailable(str(e)) from e

    async def media_frame(self, path: str | Path, at: float, size: int = 128) -> bytes:
        """A video's frame `at` seconds in, or a picture, as a JPEG `size` pixels on its longer
        side, drawn once and kept in the cache: the Video Sequencer's thumbnails in strips."""
        env = self._program_env()
        try:
            source = media.source(self.paths.files, path)
            found = thumbnails.frame_id(source, at, size)
            return await self.frames.made(
                found, lambda: self._keep_frame(source, found, at, size, env)
            )
        except media.Invalid as e:
            raise Invalid(str(e)) from e
        except (media.MediaError, OSError) as e:
            raise Unavailable(str(e)) from e

    async def _keep_frame(
        self, source: Path, found: str, at: float, size: int, env: dict[str, str]
    ) -> bytes:
        info = await media.probe(source, env)
        if not info["width"]:
            raise media.Invalid("{name} has no video to draw", name=source.name)
        # Within the video, a frame short of its end, which has none after it to draw.
        length = info["video_duration"] or info["duration"]
        rate = info["frame_rate"] or 25
        at = min(max(at, 0.0), max(length - 1 / rate, 0.0))
        data = await self._draw_frame(source, at, size, env)
        await asyncio.to_thread(self.frames.write, self.frames.path(found), data)
        return data

    async def _draw_frame(self, source: Path, at: float, size: int, env: dict[str, str]) -> bytes:
        """FFmpeg's JPEG of the frame at `at` seconds, a few drawn at once."""
        fd, out = files.temporary(self.paths.cache / "thumbnail.jpg")
        os.close(fd)
        argv = thumbnails.argv(media.program(env), source, out, at, size)
        self._thumbnailing = self._thumbnailing or asyncio.Semaphore(THUMBNAILS_AT_ONCE)
        try:
            async with self._thumbnailing:
                result = await media.run(argv, env, self.paths.cache, timeout=media.QUICK)
            if result.exit_code != 0 or not out.stat().st_size:
                raise media.MediaError(media.reason(result, source=source))
            return out.read_bytes()
        finally:
            out.unlink(missing_ok=True)

    async def media_peaks(self, path: str | Path) -> bytes:
        """A file's first sound as peaks, read once and kept in the cache: each hundredth of a
        second's lowest, highest and RMS, a byte each from -127 to 127 (`media/peaks.py`)."""
        env = self._program_env()
        try:
            source = media.source(self.paths.files, path)
            found = peaks.peaks_id(source)
            return await self.peaks.made(found, lambda: self._read_peaks(source, found, env))
        except media.Invalid as e:
            raise Invalid(str(e)) from e
        except (media.MediaError, OSError) as e:
            raise Unavailable(str(e)) from e

    async def _read_peaks(self, source: Path, found: str, env: dict[str, str]) -> bytes:
        info = await media.probe(source, env)
        if not info.get("audio_codec"):
            raise media.Invalid("{name} has no sound to draw", name=source.name)
        reading = peaks.Reading()
        self._peaking = self._peaking or asyncio.Semaphore(PEAKS_AT_ONCE)
        async with self._peaking:
            result = await media.run(
                peaks.argv(media.program(env), source), env, source.parent, on_bytes=reading.feed
            )
        if result.exit_code != 0:
            raise media.MediaError(media.reason(result, source=source))
        data = reading.peaks()
        await asyncio.to_thread(self.peaks.write, self.peaks.path(found), data)
        return data

    async def sweep_media(self) -> int:
        """Delete the cache's recipes nothing has used for an hour, the proxies nothing has
        shown for one but those being made, and the peaks, frames and synth's sounds nothing has
        asked for in one; returns how many went."""
        gone = await self._sweep_unused(self.recipes, media.PREFIX)
        making = {k for k, job in self.proxies.making.items() if job.error is None}
        gone += await self.proxies.sweep_unused(lambda: making)
        gone += await self.peaks.sweep_unused(lambda: set(self.peaks.making))
        gone += await self.rendered.sweep_unused(set)
        return gone + await self.frames.sweep_unused(lambda: set(self.frames.making))

    async def _queued_proxy(self, *args: Any) -> None:
        """`_make_proxy` once a turn is free, PROXIES_AT_ONCE encoding at once."""
        self._proxying = self._proxying or asyncio.Semaphore(PROXIES_AT_ONCE)
        async with self._proxying:
            await self._make_proxy(*args)

    async def _make_proxy(
        self,
        found: str,
        recipe: dict[str, Any],
        infos: dict[str, dict[str, Any]],
        shape: dict[str, Any],
        pct: int,
        job: Proxying,
    ) -> None:
        video = shape["video"]
        target = self.proxies.path(found, video)
        env = self._program_env()
        tmp: Path | None = None
        scratch: list[Path] = []

        def progress(fraction: float | None, _: str) -> None:
            job.progress = fraction or 0.0
            now = time.monotonic()
            if now - job.said >= PROGRESS_EVERY:
                job.said = now
                self._changed("proxies", proxy={"id": found, "progress": job.progress})

        try:
            fd, tmp = files.temporary(target)
            os.close(fd)
            plan = await media.plan(
                proxies.proxy_recipe(recipe, shape["width"], pct),
                infos,
                target,
                tmp,
                env,
                video_codec="h264" if video else "auto",
                quality=proxies.QUALITY,
                speed="realtime",
                hardware="cpu",
                extra=proxies.EXTRA if video else "",
            )
            scratch = plan.scratch
            await media.encode(plan, env, self.paths.cache, progress)
            files.publish(tmp, target)
        except (media.MediaError, OSError) as e:
            job.error = e
            self.log.warning(f"Couldn't make a proxy of {media.title(recipe)}: {e}")
            self._changed("proxies", proxy={"id": found, "error": str(e), "error_said": said_of(e)})
            return
        finally:
            if tmp is not None:
                with contextlib.suppress(OSError):
                    tmp.unlink(missing_ok=True)
            for path in scratch:
                path.unlink(missing_ok=True)
        self.proxies.making.pop(found, None)
        self._changed("proxies", proxy={"id": found, "ready": True, "progress": 1.0})
