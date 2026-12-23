"""Docker's and Podman's containers on the machine JIG runs on (docs/editors/containers/README.md):
`rule.py` when JIG may reach them at all, the loopback rule; `discovery.py` where the socket is;
`client.py` the Engine API over it with `httpx2`, its version checked and Docker told from
Podman; `listing.py` each kind's fields and a page of them; `reading.py` each kind listed and
inspected; `own.py` JIG's own container; `acting.py` a container's actions and a stack's;
`creating.py` Add Container's short form; `pulling.py` an image pulled, its progress added up;
`managing.py` images, networks and volumes removed, pruned and made; `ordering.py` a listing
searched, narrowed and sorted before its pages; `watching.py` the event stream and a container's
stats followed; `logs.py` a container's output read and followed; `execs.py` a process run in
one through the exec API, and `console.py` a console, a Terminal session over it; `errors.py`
what goes wrong, as messages."""

from . import acting, console, creating, execs, logs, managing, ordering, pulling, watching
from .client import MIN_API, Api, Daemon, session
from .discovery import Candidate, Socket, candidates, find, probe, tried
from .errors import Missing, Refused, Unreachable
from .listing import MOST, PAGE, page
from .own import Hints, hints, own_id
from .reading import KINDS, containers, inspected, listed
from .rule import ENABLE, containers_allowed

__all__ = [
    "ENABLE",
    "KINDS",
    "MIN_API",
    "MOST",
    "PAGE",
    "Api",
    "Candidate",
    "Daemon",
    "Hints",
    "Missing",
    "Refused",
    "Socket",
    "Unreachable",
    "acting",
    "candidates",
    "containers",
    "console",
    "containers_allowed",
    "creating",
    "execs",
    "find",
    "hints",
    "inspected",
    "listed",
    "logs",
    "managing",
    "ordering",
    "own_id",
    "page",
    "probe",
    "pulling",
    "session",
    "tried",
    "watching",
]
