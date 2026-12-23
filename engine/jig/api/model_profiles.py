"""Endpoints: model profiles (docs/ai/models/nodes.md#model-profiles), as Preferences › AI › Model
Profiles and the Profile menus show them. Thin adapters over `Operations`."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel

from .common import Engine, op


class NewProfile(BaseModel):
    name: str = ""
    description: str = ""
    models: list[str] = []
    options: dict[str, Any] = {}
    # Kept when it's free: undoing a delete makes it again under its own id.
    id: str = ""


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    # With `model` (empty for the default chat model), each says whether it's for that model.
    @app.get("/api/models/profiles")
    def list_model_profiles(model: str | None = None) -> dict:
        return {
            "profiles": op(ops.list_model_profiles, model),
            "options": ops.model_profile_options(),
        }

    @app.post("/api/models/profiles")
    def create_model_profile(body: NewProfile) -> dict:
        return op(
            ops.create_model_profile,
            body.name,
            body.description,
            body.models,
            body.options,
            id=body.id,
        )

    @app.patch("/api/models/profiles/{profile_id}")
    def update_model_profile(profile_id: str, changes: dict[str, Any]) -> dict:
        return op(ops.update_model_profile, profile_id, changes)

    @app.delete("/api/models/profiles/{profile_id}")
    def delete_model_profile(profile_id: str) -> dict:
        return op(ops.delete_model_profile, profile_id)
