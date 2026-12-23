"""MCP, the Model Context Protocol (docs/ai/mcp/README.md): JIG as a client of the user's MCP
servers, through the `mcp` SDK. `servers.py` the servers saved in `settings.json`; `sessions.py` the
sessions open with them; `calls.py` a tool's arguments checked and what it gives back; `oauth.py`
signing in to a server that asks; `offer.py` JIG as a server, what it offers and its endpoint."""

from .calls import AUDIO_PREFIX, Clips, Outcome, arguments_of, failure, unfit
from .oauth import CALLBACK, Grant, Grants, Held, SignIns, own_client
from .offer import PATH, Offer, Serving
from .servers import FIELDS, TRANSPORTS, InvalidServer, McpServer, Servers, fill
from .sessions import McpError, NeedsSignIn, Sessions, Spec

__all__ = [
    "AUDIO_PREFIX",
    "CALLBACK",
    "Grant",
    "Grants",
    "Held",
    "Offer",
    "PATH",
    "Serving",
    "NeedsSignIn",
    "SignIns",
    "own_client",
    "Clips",
    "Outcome",
    "arguments_of",
    "failure",
    "unfit",
    "FIELDS",
    "TRANSPORTS",
    "InvalidServer",
    "McpError",
    "McpServer",
    "Servers",
    "Sessions",
    "Spec",
    "fill",
]
