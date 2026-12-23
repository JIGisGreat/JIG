"""AI nodes (docs/ai/models/README.md): messages, chat and embeddings, the models of any connection,
the Agent node, connections, and JIG's own runtime and models."""

from . import (
    agent,
    chat,
    compare,
    connections,
    messages,
    model_settings,
    models,
    profiles,
    runtimes,
    store,
)

MODULES = (
    messages,
    chat,
    compare,
    models,
    agent,
    connections,
    runtimes,
    store,
    model_settings,
    profiles,
)
