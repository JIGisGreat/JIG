"""What a package carries: its formats, the kinds of document and their names."""

from __future__ import annotations

import re
import uuid

from ..messages import Said

PACKAGE = "jig.package"
WORKSPACE = "jig.workspace"
# A prompt's own Markdown file, read for an import
# (docs/library/sharing/exporting.md#a-single-prompt).
PROMPT = "jig.prompt"
# 3: a zip with a manifest (docs/library/sharing/packages.md). 4: the same, signed, which only a
# signed package says, so an unsigned one is the same bytes as before and a JIG that reads up to 3
# says a signed one is newer rather than that its signature's entries aren't in the manifest
# (docs/library/sharing/signing.md#whats-signed). JSON packages, read still, are up to 2: every
# kind, `files` as base64, and the package's `kind`.
PACKAGE_VERSION = 3
SIGNED_PACKAGE_VERSION = 4
JSON_VERSION = 2
WORKSPACE_VERSION = 1
# An Iconify name, such as "lucide:house": a workspace tab's icon.
ICON = re.compile(r"[a-z0-9-]+:[a-z0-9-]+")

# What a package is for: "share" (assets with their details, for someone else), "backup"
# (anything, for the user), or "" (an export of some things: a workflow, a workspace).
PACKAGE_KINDS = ("", "share", "backup")

# Kinds a package carries as documents, by `contents` key, in the order they're imported (what's
# used before what uses it). Prompts and skills are their files' text.
DOCUMENT_KINDS = (
    "prompts",
    "skills",
    "workflows",
    "fonts",
    "themes",
    "layouts",
    "agents",
    "dashboards",
    "automations",
    "tasks",
    "workspaces",
)
# The kinds that can be assets, and so be shared (docs/library/assets.md#kinds).
ASSET_KINDS = (
    "workflows",
    "prompts",
    "skills",
    "agents",
    "fonts",
    "themes",
    "layouts",
    "dashboards",
    "workspaces",
)
# What a shared package's author chooses (`items`): assets, and automations, which aren't assets
# but bring what they run (docs/library/sharing/exporting.md#automations-in-a-shared-package), by
# `automation:<id>`.
SHARED_KINDS = (*ASSET_KINDS, "automations")
AUTOMATION_PREFIX = "automation:"
# The prefix of each kind's keys; workflows use link keys (`lib:<workflow>:<group>`).
PREFIXES = {
    "prompts": "prompt:",
    "skills": "skill:",
    "agents": "agent:",
    "fonts": "font:",
    "themes": "theme:",
    "layouts": "layout:",
    "dashboards": "dashboard:",
    "workspaces": "workspace:",
}
# What one of each is called, for messages.
SINGULAR = {
    "workflows": "workflow",
    "prompts": "prompt",
    "skills": "skill",
    "agents": "agent",
    "fonts": "font",
    "themes": "theme",
    "layouts": "layout",
    "dashboards": "dashboard",
    "automations": "automation",
    "tasks": "task list",
    "workspaces": "workspace",
    "chats": "chat",
    "database": "database",
    "projects": "project",
    "calendars": "calendar",
    "contacts": "address book",
}
# Single documents that import on their own, by format.
SINGLE = {
    "jig.workflow": "workflows",
    "jig.workspace": "workspaces",
    "jig.agent": "agents",
    "jig.theme": "themes",
    "jig.font": "fonts",
    "jig.layout": "layouts",
    # A widget from before F20d (`old_names.py`).
    "jig.widget": "layouts",
    "jig.dashboard": "dashboards",
}


CONFLICTS = ("ask", "replace", "keep_both", "skip")


class PackageError(Said, ValueError):
    pass


def free_id(taken: set[str]) -> str:
    while True:
        new = str(uuid.uuid4())
        if new not in taken:
            return new


def words(parts: list[str]) -> str:
    """ "a", "a and b", "a, b and c"."""
    if len(parts) < 2:
        return "".join(parts)
    return f"{', '.join(parts[:-1])} and {parts[-1]}"
