"""Play Media (docs/architecture/operations/window.md#play-media): a workflow, an agent or a script
plays Media's sound in the window: a `media` event on `/api/events`, for the window the request
or run came from, or the one used most recently from none (an automation's run). What the
window plays is what a Preview plays (`media_playback`, docs/nodes/media/recipes.md#playing-media):
the file as it is, or a proxy of its sound alone, made in the cache while the window waits."""

from __future__ import annotations

from typing import Any

from .. import media
from .base import Cause, Invalid, user
from .notifying import NotifyOps
from .proxies import ProxyOps


class PlayMediaOps(NotifyOps, ProxyOps):
    async def play_media(self, value: Any, cause: Cause | None = None) -> dict[str, Any]:
        """Play Media's sound (a recipe, or a path) in the window of the request or run that
        asks, or the one used most recently from none (an automation's run, or a tab closed
        since; `_last_used`), and only there, under the
        master volume, in place of what it was playing. A video's sound alone: seeing it is the
        Media Player's. Mute decides there; Do Not Disturb doesn't, since it's played on purpose.
        Returns the recipe and `heard`, whether a window took it."""
        cause = cause or user()
        try:
            recipe = media.recipe(value, self.paths.files)
        except media.Invalid as e:
            raise Invalid(str(e)) from e
        playback = await self.media_playback(recipe, sound=True)
        name = media.title(recipe)
        window = self._window_of(cause)
        if window is None or not self._windows[window]:
            window = self._last_used()
        if window is not None:
            event = {"type": "media", "window": window, "name": name, "playback": playback}
            for listener in list(self.listeners):
                listener(event)
        self._log_once(f"Played “{name}”", cause)
        return {"media": recipe, "heard": window is not None}
