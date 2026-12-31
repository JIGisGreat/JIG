"""Endpoints: calendars, their events and the agenda (docs/communication/calendar/README.md).
Events are `/api/calendar-events`, `/api/events` being the engine's event socket. Thin adapters over
`Operations`."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.responses import Response
from pydantic import BaseModel

from ..mail.page import page_headers, served
from .common import Engine, aop, op


class CalendarImport(BaseModel):
    # A file's path, or the iCalendar text itself (an upload read by the editor).
    path: str = ""
    text: str = ""


class CalendarExport(BaseModel):
    path: str
    if_exists: str = "overwrite"
    padding: int = 3
    delimiter: str = "."


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    @app.get("/api/calendars")
    def list_calendars() -> dict:
        return {"calendars": ops.list_calendars()}

    @app.post("/api/calendars")
    async def create_calendar(body: dict[str, Any]) -> dict:
        return await aop(ops.create_calendar, body)

    @app.patch("/api/calendars/{calendar_id}")
    async def update_calendar(calendar_id: str, changes: dict[str, Any]) -> dict:
        return await aop(ops.update_calendar, calendar_id, changes)

    @app.delete("/api/calendars/{calendar_id}")
    async def delete_calendar(calendar_id: str, discard: bool = False) -> dict:
        return await aop(ops.delete_calendar, calendar_id, discard=discard)

    @app.post("/api/calendars/{calendar_id}/sync")
    async def sync_calendar(calendar_id: str) -> dict:
        return await aop(ops.sync_calendar, calendar_id)

    @app.post("/api/calendars/{calendar_id}/import")
    async def import_calendar(calendar_id: str, body: CalendarImport) -> dict:
        return await aop(ops.import_calendar, calendar_id, body.path, body.text)

    @app.post("/api/calendars/{calendar_id}/export")
    async def export_calendar(calendar_id: str, body: CalendarExport) -> dict:
        path = await aop(
            ops.export_calendar,
            calendar_id,
            body.path,
            None,
            body.if_exists,
            body.padding,
            body.delimiter,
        )
        return {"path": path}

    @app.get("/api/calendars/{calendar_id}/ics")
    async def calendar_ics(calendar_id: str) -> Response:
        """The calendar as an `.ics` download."""
        cal = op(ops.get_calendar, calendar_id)
        text = await aop(ops.calendar_text, calendar_id)
        name = "".join(ch if ch.isalnum() or ch in " -_" else " " for ch in cal["name"]).strip()
        return Response(
            text,
            media_type="text/calendar",
            headers={"content-disposition": f'attachment; filename="{name or "calendar"}.ics"'},
        )

    @app.get("/api/calendar-events")
    async def list_events(
        calendars: str = "",
        start: str = "",
        end: str = "",
        search: str = "",
        event: str = "",
        attendee: str = "",
        occurrences: str = "all",
    ) -> dict:
        found = await aop(
            ops.list_events, calendars, start, end, search, event, attendee, occurrences
        )
        return {"events": found}

    @app.post("/api/calendar-events")
    async def create_event(body: dict[str, Any]) -> dict:
        return await aop(ops.create_event, body)

    # An event's description as a page for the Event editor's frame, as a message's HTML is:
    # before the event's own path, which would take `/page` as part of its id.
    @app.get("/api/calendar-events/{event_id:path}/page")
    async def event_page(event_id: str, pictures: bool = False) -> Response:
        markup = await aop(ops.event_page, event_id)
        return Response(
            served(markup, pictures),
            media_type="text/html; charset=utf-8",
            headers=page_headers(pictures),
        )

    # An event's id is its UID, which may hold slashes; an occurrence's ends in its start.
    @app.get("/api/calendar-events/{event_id:path}")
    async def get_event(event_id: str) -> dict:
        return await aop(ops.get_event, event_id)

    @app.patch("/api/calendar-events/{event_id:path}")
    async def update_event(event_id: str, changes: dict[str, Any], which: str = "") -> dict:
        return await aop(ops.update_event, event_id, changes, which)

    @app.delete("/api/calendar-events/{event_id:path}")
    async def delete_event(event_id: str, which: str = "") -> dict:
        return await aop(ops.delete_event, event_id, which)

    @app.get("/api/agenda")
    async def agenda(start: str = "", end: str = "") -> dict:
        return {"items": await aop(ops.agenda, start, end)}
