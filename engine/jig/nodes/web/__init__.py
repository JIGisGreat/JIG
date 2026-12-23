"""Web nodes (docs/nodes/web.md): requests to web APIs, searches, pages read and
downloads, over `web.py`, whose every request the engine itself refuses (`access.FROM_NODE`).

None is cached, as what a server gives changes between runs. HTTP Request declares side effects,
since a request can change something on the server, so an agent asks before it sends one; Web Search
and Read Page only read, so an agent doesn't ask."""

from . import download, page, request, search

MODULES = (request, search, download, page)
