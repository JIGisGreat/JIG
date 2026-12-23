"""What goes wrong reaching Docker or Podman, as messages (docs/architecture/i18n/README.md): the
operations give `Unreachable` as `Unavailable`, `Missing` as `NotFound` and `Refused` as
`Invalid`."""

from __future__ import annotations

from ..messages import Said


class Unreachable(Said, Exception):
    """No socket, one JIG may not open, an engine that doesn't answer or is too old, or
    containers turned off by the loopback rule."""


class Missing(Said, LookupError):
    """No container, image, network or volume by that id or name."""


class Refused(Said, ValueError):
    """An action refused: by Docker or Podman (a conflict, such as removing a running container),
    or by JIG, for its own container (docs/editors/containers/managing.md#jigs-own-container)."""
