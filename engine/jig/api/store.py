"""Endpoints: the model store, JIG's own models (docs/ai/models/model-store.md). Thin adapters
over `Operations` (docs/architecture/operations/README.md)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from pydantic import BaseModel

from .common import Engine, aop, op


class NewDownload(BaseModel):
    # A repository (hf.co/owner/name), a link to a GGUF or safetensors file, or a Civitai model.
    source: str
    # Which of its models: a name, quantization or path; empty when there's one. For a language
    # model in safetensors, the quantization it's converted to.
    file: str = ""
    # Whether a model to convert may run its own code, which the user allowed after a warning
    # (docs/ai/models/converting.md#its-own-code); never a node's.
    own_code: bool = False


class ModelNotes(BaseModel):
    # One of JIG's models, or an image model file by its folder and file.
    name: str
    # The user's notes on it; empty takes them out.
    notes: str


class ModelFile(BaseModel):
    # A GGUF or safetensors file in the files folder.
    path: str


def add(app: FastAPI, engine: Engine) -> None:
    ops = engine.ops

    @app.get("/api/store")
    async def local_models() -> dict:
        return await ops.local_models()

    @app.get("/api/store/images/info")
    async def image_model_info(name: str) -> dict:
        return await aop(ops.image_model_info, name)

    @app.get("/api/store/browse")
    async def browse_models(source: str) -> dict:
        return await aop(ops.browse_models, source)

    # Starting and stopping a download are on the event loop, where its task runs.

    @app.post("/api/store/downloads")
    async def start_model_download(body: NewDownload) -> dict:
        return await aop(ops.start_model_download, body.source, body.file, own_code=body.own_code)

    @app.post("/api/store/downloads/{name:path}/resume")
    async def resume_model_download(name: str) -> dict:
        return op(ops.resume_model_download, name)

    @app.post("/api/store/downloads/{name:path}/stop")
    async def stop_model_download(name: str) -> dict:
        return op(ops.stop_model_download, name)

    @app.delete("/api/store/downloads/{name:path}")
    async def discard_model_download(name: str) -> dict:
        return await aop(ops.discard_model_download, name)

    @app.post("/api/store/import")
    async def import_model(body: ModelFile) -> dict:
        return await aop(ops.import_model, body.path)

    @app.put("/api/store/upload")
    async def upload_model(request: Request, name: str) -> dict:
        """The body is the file's bytes, written as they come: a model is gigabytes."""
        return await aop(ops.upload_model, name, request.stream())

    @app.delete("/api/store/models/{name:path}")
    async def delete_model(name: str) -> dict:
        return await aop(ops.delete_model, name)

    @app.get("/api/store/models/{name}/settings")
    async def model_settings(name: str) -> dict:
        return await aop(ops.model_settings, name)

    @app.patch("/api/store/models/{name}/settings")
    async def set_model_settings(name: str, body: dict[str, Any]) -> dict:
        """The settings to change, null putting one back to its default."""
        return await aop(ops.set_model_settings, name, body)

    @app.put("/api/store/notes")
    async def set_model_notes(body: ModelNotes) -> dict:
        return op(ops.set_model_notes, body.name, body.notes)
