"""Looking before downloading (docs/ai/models/model-store.md): what a repository, a Git
repository or a link names and offers, read before anything is downloaded: its GGUF models, its
image model files, or a language model in safetensors to convert
(docs/ai/models/converting.md). `store.py` lists it, `downloads.py`
downloads it."""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator
from typing import Any, NamedTuple
from urllib.parse import urlsplit

from ..messages import Message
from ..runtimes import civitai, gguf, git_models, hub, hub_convert, hub_images
from .base import Invalid, NotFound, Unavailable
from .model_card import ModelCardOps


class Looked(NamedTuple):
    """What a repository or link offers (`LookingOps._look`): its GGUF models (`found`), its
    image model files (`images`), or both, or a language model in safetensors to convert
    (`convert`), how a listed file's header is read (`peek`), and a Git repository's listing,
    its clone there until it's closed (`listing`)."""

    src: hub.Source | None
    found: list[hub.Entry]
    images: dict[str, Any] | None
    peek: hub.Peek | None
    listing: git_models.Listing | None = None
    convert: hub_convert.Convertible | None = None


class LookingOps(ModelCardOps):
    # ── Looking before downloading ──────────────────────────────────────────

    def _source(self, text: str) -> hub.Source:
        """What `text` names: a Git repository on a host whose addresses are Git's, else a hub's
        repository or a link (`hub.parse`), Hugging Face's always the hub's."""
        endpoint = hub.hub_address(self.environ())
        if (src := git_models.parse(text, endpoint=endpoint)) is not None:
            return src
        try:
            return hub.parse(text, endpoint)
        except hub.SourceError as e:
            raise Invalid(str(e)) from e

    async def _files_of(
        self, text: str, src: hub.Source, stack: contextlib.AsyncExitStack
    ) -> tuple[hub.Source, list[dict[str, Any]], hub.Peek, git_models.Listing | None]:
        """A repository's or link's files, and how their headers are read. An address on another
        host is asked as a hub, then as Git, then taken as a link (a page naming a revision there
        is asked as Git first); a Git repository's clone is kept until `stack` closes, its
        headers read through it."""
        environ = self.environ()
        # A page of a repository's on another host (/src/branch/main/…), not a link to a file.
        maybe = git_models.parse(text, any_host=True) if src.url else None
        if maybe and maybe.revision and await git_models.answers(maybe, environ):
            src = maybe
        if not src.git:
            try:
                return src, await hub.files(src, environ), hub.peeker(src, environ), None
            except hub.SourceError as e:
                maybe = None
                if not src.url and urlsplit(src.hub).hostname not in hub.HUB_HOSTS:
                    maybe = git_models.parse(text, any_host=True)
                if maybe is None or not await git_models.answers(maybe, environ):
                    raise Unavailable(str(e)) from e
                src = maybe
        try:
            listing = await stack.enter_async_context(
                git_models.listing(src, environ, self.paths.tmp)
            )
        except hub.SourceError as e:
            raise Unavailable(str(e)) from e
        return src, listing.files, listing.peek, listing

    @contextlib.asynccontextmanager
    async def _look(self, text: str, want: str = "") -> AsyncIterator[Looked]:
        """What a repository or link offers: its GGUFs and its image model files (`_beside`
        when both; not read when `want` names a GGUF), a Civitai model's all the latter. Its
        headers can be read until it's closed (a Git repository's through its clone)."""
        if civitai.is_link(text):
            yield Looked(None, [], await self._civitai_offers(text), None)
            return
        async with contextlib.AsyncExitStack() as stack:
            src, listed, peek, listing = await self._files_of(text, self._source(text), stack)
            found = hub.models(src, listed)
            offers = None
            convert = None
            if not found:
                try:
                    read = hub_convert.reader(peek, listing)
                    base = hub_convert.base_reader(self.environ())
                    convert = await hub_convert.offer(src, listed, read, base)
                except hub.SourceError as e:
                    raise Unavailable(str(e)) from e
                # A language model's, unless llama.cpp can't convert it and it may be an image's.
                if convert and not (convert.error and hub_images.image_files(src, listed)):
                    yield Looked(src, [], None, peek, listing, convert)
                    return
            # A quantization asked for, or a GGUF named, needs no image files read.
            ggufs = bool(src.tag or (want and hub.chosen(found, want)))
            if not ggufs and (images := hub_images.image_files(src, listed)):
                offers = await self._hub_offers(src, images, peek)
                if found:
                    offers, found = await self._beside(offers, found, peek)
            if offers is not None and not found:
                yield Looked(src, [], offers, peek, listing)
                return
            if src.url and not found:
                raise Invalid(
                    "{shown} isn't a GGUF or safetensors file: JIG's runtimes run those",
                    shown=src.shown,
                )
            if not found:
                what = f"of {src.tag}" if src.tag else "GGUF or safetensors"
                raise NotFound(
                    "{shown} has no {what} files. llama.cpp runs GGUF files: look for a "
                    "repository whose name ends in -GGUF",
                    shown=src.shown,
                    what=what,
                )
            yield Looked(src, found, offers, peek, listing)

    async def _model_header(
        self, e: hub.Entry, peek: hub.Peek
    ) -> tuple[dict[str, Any], Message | str | None]:
        """A model's metadata from its first file's header, or why it couldn't be read, its
        message kept so the editor can translate it."""
        try:
            return (await peek(e.files[0], gguf.read_stream))[0], None
        except hub.SourceError as err:
            return {}, Message.taken(str(err), err.said())
