"""Media (docs/nodes/media/README.md): reading media files, and saving Media as a file or its frames
as pictures, over `media.py`. Only the Media nodes use them for now; a save is logged, and
announces its folder so browsers showing it refresh. And Media as references, `media:<id>`, at
the edge where a model sees it (docs/graph/images/image-values.md#media-as-references): made for a
tool's result, taken back in a tool's arguments, kept by a chat, and swept as images are."""

from __future__ import annotations

import asyncio
import os
import shutil
import tempfile
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from .. import files, media, provenance
from .base import Cause, Invalid, NotFound, OperationsBase, Taken, Unavailable, _os_message

Progress = Callable[[float | None, str], None] | None


class MediaOps(OperationsBase):
    def media_reference(self, recipe: Any) -> str:
        """Media as a reference, `media:<id>`, its recipe kept in the cache."""
        return self.recipes.put(recipe)

    def chat_media(self, chat: str | None) -> list[Path]:
        """Where a chat keeps the recipes its messages name, to look in after the cache."""
        return [self.chats.files(chat) / "media"] if chat else []

    def media_from_references(self, value: Any, chat: str | None = None) -> Any:
        """A model's Media with each reference in it as its recipe, looked for in the cache,
        then in the folder of the chat the run is for."""
        also = self.chat_media(chat)
        try:
            return media.resolved(value, lambda found: self.recipes.get(found, also))
        except media.Invalid as e:
            raise NotFound(str(e)) from e

    def keep_chat_media(self, chat: str, texts: Iterable[str]) -> None:
        """Keep a copy in a chat's folder of each recipe its messages name, so a reference a
        chat holds still works after the cache has let it go."""
        found = set().union(*(media.ids_in(t) for t in texts))
        if found:
            self.recipes.copy(found, self.chat_media(chat)[0])

    async def _probed(
        self,
        recipe: dict[str, Any],
        env: dict[str, str],
        cause: Cause | None = None,
        scratch_input: Path | None = None,
    ) -> dict[str, dict[str, Any]]:
        """What FFprobe says of each file a recipe reads, by path, a few at a time; for a run or
        an agent, none of them one of JIG's own (`_keep_out`), since FFmpeg reads them all, but
        `scratch_input`, a file of JIG's own scratch folder written for this call."""
        ours = None
        if scratch_input is not None:
            ours = Path(os.path.realpath(scratch_input))
            if not ours.is_relative_to(os.path.realpath(self.paths.tmp)):
                raise ValueError(f"{scratch_input} isn't in JIG's scratch folder")
        read = [Path(p) for p in media.files_read(recipe)]
        self._keep_out(cause, *(p for p in read if Path(os.path.realpath(p)) != ours), reading=True)
        limit = asyncio.Semaphore(8)

        async def one(path: str) -> tuple[str, dict[str, Any]]:
            async with limit:
                return path, await media.probe(Path(path), env)

        return dict(await asyncio.gather(*(one(p) for p in media.leaves(recipe))))

    async def media_info(self, path: str | Path, cause: Cause | None = None) -> dict[str, Any]:
        """What a media file holds (`media.probe`): its length, its video's size and frame rate,
        its sound's, and every stream; for a run or an agent, never one of JIG's own files."""
        try:
            found = media.source(self.paths.files, path)
            self._keep_out(cause, found, reading=True)
            return await media.probe(found, self._program_env())
        except media.Invalid as e:
            raise Invalid(str(e)) from e
        except media.MediaError as e:
            raise Unavailable(str(e)) from e

    async def load_media(self, path: str | Path, cause: Cause | None = None) -> dict[str, Any]:
        """A media file as Media, with no steps, once FFprobe has read it."""
        found = media.recipe(str(path), self.paths.files)
        await self.media_info(found["source"], cause)
        return found

    def media_pictures(self, folder: str | Path, cause: Cause | None = None) -> list[str]:
        """Images to Video's pictures from a folder (`media.folder_pictures`), never one of
        JIG's own for a run or an agent."""
        where = self.path(folder)
        self._keep_out(cause, where)
        try:
            return media.folder_pictures(where)
        except media.Invalid as e:
            raise Invalid(str(e)) from e

    async def save_media(
        self,
        value: Any,
        folder: str = "",
        name: str = "output.mp4",
        *,
        container: str = "file",
        if_exists: str = "overwrite",
        padding: int = 3,
        delimiter: str = ".",
        video_codec: str = "auto",
        audio_codec: str = "auto",
        quality: float = media.QUALITY,
        speed: str = "good",
        hardware: str = "auto",
        extra: str = "",
        timeout: float = 0,
        on_progress: Progress = None,
        cause: Cause | None = None,
        scratch_input: Path | None = None,
    ) -> tuple[Path, str]:
        """Encode Media (a recipe, or a path) into `folder` as `name`, its kind of file from
        `container` (media.FORMATS: `file`, the extension; `source`, the source's), written
        beside it and renamed into place when it's done. Returns the file and the video encoder
        used (empty for none). `scratch_input`: a file JIG wrote in its own scratch folder for
        this call (a voice note's recording), read whoever the cause, as nothing else there is."""
        if if_exists not in files.REPLACE:
            raise Invalid(
                "If Exists is one of {list}, not {if_exists}",
                list=", ".join(files.REPLACE),
                if_exists=repr(if_exists),
            )
        env = self._program_env()
        try:
            recipe = media.recipe(value, self.paths.files)
            infos = await self._probed(recipe, env, cause, scratch_input)
            first = (media.leaves(recipe) or [""])[0]
            name = media.named(name, container, first)
            target = files.join(self.paths.files, folder, name)
            media.container(target)
        except (media.Invalid, ValueError) as e:
            raise Invalid(str(e)) from e
        except media.MediaError as e:
            raise Unavailable(str(e)) from e
        try:
            if if_exists == "number":
                target = files.numbered(target, padding, delimiter)
            self._keep_out(cause, target)
            files.check_replace(target, if_exists)
            made = self._made(target)
            fd, tmp = files.temporary(target)
            os.close(fd)
        except (OSError, ValueError) as e:
            raise Invalid(_os_message(e)) from e
        scratch: list[Path] = []
        try:
            plan = await media.plan(
                recipe,
                infos,
                target,
                tmp,
                env,
                video_codec=video_codec,
                audio_codec=audio_codec,
                quality=quality,
                speed=speed,
                hardware=hardware,
                extra=extra,
                tags=provenance.media_tags(await asyncio.to_thread(_mark, recipe, infos)),
            )
            scratch = plan.scratch
            await media.encode(plan, env, target.parent, on_progress, timeout)
            try:
                files.check_replace(target, if_exists)
                files.publish(tmp, target)
            except OSError as e:
                raise Invalid(_os_message(e)) from e
        except media.Invalid as e:
            raise Invalid(str(e)) from e
        except media.MediaError as e:
            raise Unavailable(str(e)) from e
        finally:
            tmp.unlink(missing_ok=True)
            for path in scratch:
                path.unlink(missing_ok=True)
        how = ", ".join(e for e in (plan.video, plan.audio) if e)
        self._files_changed(
            f"Saved {media.title(recipe)} as {target} ({how})", cause, target, made=made
        )
        return target, plan.video

    async def extract_frames(
        self,
        value: Any,
        folder: str = "",
        name: str = "frame_####",
        *,
        mode: str = "rate",
        time: float = 0.0,
        every: int = 1,
        rate: float = 1.0,
        format: str = "png",
        quality: int = 90,
        overwrite: bool = True,
        timeout: float = 0,
        on_progress: Progress = None,
        cause: Cause | None = None,
    ) -> list[Path]:
        """Save Media's frames as pictures in `folder`, named from `name` as Blender names an
        image sequence (`media.frame_name`): the one at `time` seconds (`mode` one), every
        `every`th, or `rate` a second. They're written to a hidden folder beside them and moved
        into place when FFmpeg has finished; with `overwrite` off, a picture already there is an
        error and none are moved. Returns the pictures, in order."""
        env = self._program_env()
        try:
            recipe = media.recipe(value, self.paths.files)
            infos = await self._probed(recipe, env, cause)
            pattern = media.frame_name(name, format, mode != "one")
            target = files.join(self.paths.files, folder, pattern)
        except (media.Invalid, ValueError) as e:
            raise Invalid(str(e)) from e
        except media.MediaError as e:
            raise Unavailable(str(e)) from e
        where = target.parent
        self._keep_out(cause, where, holding=True)
        try:
            made = self._made(where)
            where.mkdir(parents=True, exist_ok=True)
            work = Path(tempfile.mkdtemp(prefix=".frames.", suffix=".jig-tmp", dir=where))
        except OSError as e:
            raise Invalid(_os_message(e)) from e
        scratch: list[Path] = []
        try:
            plan = await media.plan_frames(
                recipe,
                infos,
                work / target.name,
                env,
                mode=mode,
                time=time,
                every=every,
                rate=rate,
                format=format,
                quality=quality,
            )
            scratch = plan.scratch
            await media.encode(plan, env, where, on_progress, timeout)
            pictures = sorted(work.iterdir())
            saved = [where / p.name for p in pictures]
            for path in saved:
                if path.is_dir():
                    raise Invalid("{path} is a folder", path=path)
                if not overwrite and path.exists():
                    raise Taken("{path} exists and Overwrite is off", path, path=path)
            try:
                for picture, path in zip(pictures, saved, strict=True):
                    files.publish(picture, path)
            except OSError as e:
                raise Invalid(_os_message(e)) from e
        except media.Invalid as e:
            raise Invalid(str(e)) from e
        except media.MediaError as e:
            raise Unavailable(str(e)) from e
        finally:
            shutil.rmtree(work, ignore_errors=True)
            for path in scratch:
                path.unlink(missing_ok=True)
        first = media.title(recipe)
        count = f"{len(saved)} frame{'s' if len(saved) != 1 else ''}"
        self._files_changed(f"Saved {count} of {first} in {where}", cause, where, made=made)
        return saved


def _mark(recipe: dict[str, Any], infos: dict[str, dict[str, Any]]) -> provenance.Made | None:
    """The model's mark what a recipe reads carries, joined (`provenance.joined`): a picture's or
    a WAV's in the file, every picture of a sequence's, another's in its tags
    (docs/architecture/safeguards/generated-media.md)."""

    def one(path: str) -> provenance.Made | None:
        if Path(path).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".exr", ".wav"):
            return provenance.of_file(path)
        return provenance.from_tags((infos.get(path) or {}).get("tags") or {})

    return provenance.joined(one(p) for p in media.files_read(recipe))
