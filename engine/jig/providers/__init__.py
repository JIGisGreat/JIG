"""Providers and connections (docs/ai/models/connections.md): how the engine reaches models.

`base.py` is the interface every kind of provider has; `ollama.py` Ollama's adapter, and
`openai.py`, `anthropic.py` and `google.py` online services' over what they share,
`service.py`, with `messages.py` pairing tool results with their calls; `connections.py` the
connections saved in Preferences and the provider each makes, and `memory.py` what a model
costs to run. Tests swap `TRANSPORT` in the module that looks it up (`providers.ollama`, or
`providers.service` for the online services)."""

from .base import Options, Provider, ProviderError, Reply, Unreachable, Unsupported
from .connections import KINDS, Connection, Connections, InvalidConnection

__all__ = [
    "KINDS",
    "Connection",
    "Connections",
    "InvalidConnection",
    "Options",
    "Provider",
    "ProviderError",
    "Reply",
    "Unreachable",
    "Unsupported",
]
