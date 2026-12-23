"""The HTTP API's endpoints, a module per domain as `operations/` has its parts. Each
module's `add` registers its endpoints on the app; `create_app` builds the engine they
share."""

from __future__ import annotations

from fastapi import FastAPI

from . import (
    account,
    accounts,
    ai,
    asset_libraries,
    automation,
    boards,
    calendars,
    contacts,
    containers,
    conversations,
    database,
    docs,
    documents,
    files,
    finding,
    fonts,
    geometry,
    images,
    mail,
    mcp,
    model_profiles,
    notes,
    notice,
    notifications,
    packages,
    projects,
    proxies,
    running,
    runtimes,
    sequences,
    showing,
    sign_in_screen,
    signing,
    sites,
    speech,
    spreadsheets,
    ssh,
    store,
    system,
    themes,
    window,
    workflows,
    workspaces,
)
from .common import Engine, Refused, refused, while_open


def add_routes(app: FastAPI, engine: Engine) -> None:
    """Register every endpoint. The order is the routes' order, which matters where one
    path could match another's."""
    app.add_exception_handler(Refused, refused)
    account.add(app, engine)
    sign_in_screen.add(app, engine)
    notice.add(app, engine)
    system.add(app, engine)
    window.add(app, engine)
    runtimes.add(app, engine)
    accounts.add(app, engine)
    ssh.add(app, engine)
    signing.add(app, engine)
    containers.add(app, engine)
    calendars.add(app, engine)
    contacts.add(app, engine)
    mail.add(app, engine)
    notifications.add(app, engine)
    store.add(app, engine)
    model_profiles.add(app, engine)
    files.add(app, engine)
    spreadsheets.add(app, engine)
    images.add(app, engine)
    geometry.add(app, engine)
    proxies.add(app, engine)
    notes.add(app, engine)
    sequences.add(app, engine)
    speech.add(app, engine)
    database.add(app, engine)
    workflows.add(app, engine)
    asset_libraries.add(app, engine)
    packages.add(app, engine)
    workspaces.add(app, engine)
    running.add(app, engine)
    automation.add(app, engine)
    ai.add(app, engine)
    mcp.add(app, engine)
    boards.add(app, engine)
    themes.add(app, engine)
    fonts.add(app, engine)
    sites.add(app, engine)
    projects.add(app, engine)
    conversations.add(app, engine)
    finding.add(app, engine)
    showing.add(app, engine)
    docs.add(app, engine)
    documents.add(app, engine)


__all__ = ["Engine", "add_routes", "while_open"]
