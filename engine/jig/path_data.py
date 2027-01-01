"""Where JIG keeps the user's work and what it installs, in the data folder
(docs/architecture/deployment/running.md#files-and-storage): `DataPaths`, the part of `Paths` for
it."""

from __future__ import annotations

from pathlib import Path

LANGUAGE_MODELS = "llm"  # language models' folder


class DataPaths:
    """Each kind of the user's work and what JIG installs, in `data`: back it up."""

    data: Path

    @property
    def previews(self) -> Path:
        """Assets' preview pictures (docs/library/assets.md#previews), named by content, as their
        metadata names them."""
        return self.data / "previews"

    @property
    def workflows(self) -> Path:
        return self.data / "workflows"

    @property
    def catalogues(self) -> Path:
        """Asset catalogues (docs/library/assets.md), like Blender's `blender_assets.cats.txt`."""
        return self.data / "catalogues.json"

    @property
    def workspaces(self) -> Path:
        """Saved workspaces, saved from the window or imported, offered by its Add Workspace menu
        (docs/library/assets.md#kinds)."""
        return self.data / "workspaces"

    @property
    def imports(self) -> Path:
        """The Imports list: each import's record, its file and copies
        (docs/library/sharing/importing.md#the-imports-list)."""
        return self.data / "imports"

    @property
    def defaults_state(self) -> Path:
        """What each seeded default looked like, to tell unchanged defaults from changed ones
        (docs/library/sharing/defaults.md)."""
        return self.data / "defaults.json"

    @property
    def automations(self) -> Path:
        """Automations, one file each (docs/automation/automations.md)."""
        return self.data / "automations"

    @property
    def automation_state(self) -> Path:
        """When each automation's schedules are next due, and its recent runs."""
        return self.data / "automations-state.json"

    @property
    def marker_key(self) -> Path:
        """The key marker runs set here are signed with (docs/editors/timeline.md)."""
        return self.data / "marker-runs.key"

    @property
    def calendar_state(self) -> Path:
        """When calendars' reminders and event triggers were last looked at, so ones that passed
        while the engine was down are told apart
        (docs/communication/calendar/reminders.md#reminders)."""
        return self.data / "calendar-state.json"

    @property
    def notifications(self) -> Path:
        """The tray's notifications: what's been seen and dismissed, the reminders fired and the
        chats' replies not seen yet (docs/editors/window/tray.md)."""
        return self.data / "notifications.json"

    @property
    def mail_triggers(self) -> Path:
        """Each Mail received trigger's start and the messages it fired for, so each fires once
        (docs/communication/mail/changing-and-sending.md#the-new-mail-trigger)."""
        return self.data / "mail-triggers.json"

    @property
    def untrusted(self) -> Path:
        """What each chat's agents have read from outside, the places each agent has sent to, and
        the files JIG fetched from outside (docs/architecture/safeguards/untrusted-content.md)."""
        return self.data / "untrusted.json"

    @property
    def outgoing(self) -> Path:
        """Each mail account's recipients in the last hour and each paid service's use today
        (docs/architecture/safeguards/what-goes-out.md)."""
        return self.data / "outgoing.json"

    @property
    def notice(self) -> Path:
        """When the first-start notice was answered with I Understand
        (docs/architecture/safeguards/image-safety-check.md#the-notice)."""
        return self.data / "notice.json"

    @property
    def file_triggers(self) -> Path:
        """Each File changed trigger's folder as last seen, so what changed while the engine was
        down is found (docs/architecture/file-watching.md#the-trigger)."""
        return self.data / "file-triggers.json"

    @property
    def tasks(self) -> Path:
        """Task lists, one file each (docs/automation/tasks.md)."""
        return self.data / "tasks"

    @property
    def calendars(self) -> Path:
        """Calendars, one file each (docs/communication/calendar/calendars.md)."""
        return self.data / "calendars"

    @property
    def contacts(self) -> Path:
        """Address books, one file each; their contacts are in the database
        (docs/communication/contacts.md#address-books)."""
        return self.data / "contacts"

    @property
    def mail(self) -> Path:
        """Each mail account's folders and sync state, a file each; its messages are indexed in
        the database (docs/communication/mail/servers-and-syncing.md#folders)."""
        return self.data / "mail"

    @property
    def agents(self) -> Path:
        """Agent assets, one JSON file each (docs/ai/agents/agents.md)."""
        return self.data / "agents"

    @property
    def skills(self) -> Path:
        """Skill assets, a folder each with a SKILL.md (docs/ai/skills/README.md)."""
        return self.data / "skills"

    @property
    def prompts(self) -> Path:
        """Prompt assets, one Markdown file each (docs/ai/prompts.md)."""
        return self.data / "prompts"

    @property
    def chats(self) -> Path:
        """A folder per chat with a picture of its own (docs/editors/chat/chat-editor.md); the chats
        themselves are in the database."""
        return self.data / "chats"

    @property
    def dashboards(self) -> Path:
        """Dashboards, one JSON file each with a folder for its pictures
        (docs/editors/dashboard/dashboards.md)."""
        return self.data / "dashboards"

    @property
    def layouts(self) -> Path:
        """Layouts, one JSON file each (docs/editors/layout-editor/layout-document.md);
        `widgets/` before F20d, moved here as the engine starts (`old_names.moved`)."""
        return self.data / "layouts"

    @property
    def themes(self) -> Path:
        """Themes, one JSON file each (docs/library/themes.md); never the built-in ones."""
        return self.data / "themes"

    @property
    def fonts(self) -> Path:
        """Fonts, one JSON file each and a folder of its files beside it
        (docs/library/fonts.md)."""
        return self.data / "fonts"

    @property
    def sites(self) -> Path:
        """Sites, one JSON file each (docs/library/sites/a-site.md)."""
        return self.data / "sites"

    @property
    def public(self) -> Path:
        """What sites publish, a folder each (docs/library/sites/a-site.md): all the public
        server serves."""
        return self.data / "public"

    @property
    def forms(self) -> Path:
        """What visitors send through sites' forms, waiting for the engine to take it, a folder
        per site (docs/library/sites/forms.md#forms): the one place the public server writes."""
        return self.data / "forms"

    @property
    def projects(self) -> Path:
        """Projects and collections, one JSON file each (docs/library/projects.md)."""
        return self.data / "projects"

    @property
    def database(self) -> Path:
        """JIG's own database server's folder (docs/architecture/database/README.md)."""
        return self.data / "database"

    @property
    def database_lock(self) -> Path:
        """Held by the engine whose database server has the folder open, so a second one reports
        it busy instead of starting another server over it."""
        return self.data / "database.lock"

    @property
    def database_password(self) -> Path:
        """JIG's own database server's root password, made the first time it starts and kept
        readable only by the user (docs/architecture/database/server.md#jigs-own-server)."""
        return self.data / "database.password"

    @property
    def helpers(self) -> Path:
        """On macOS, a pid file for each helper the engine runs, so the next engine ends those a
        killed one left (`process/helpers.py`)."""
        return self.data / "helpers"

    @property
    def runtimes(self) -> Path:
        """JIG's runtimes, installed from Preferences › System (docs/ai/models/runtime.md):
        a folder each, `llama.cpp/`."""
        return self.data / "runtimes"

    @property
    def trash(self) -> Path:
        """JIG's trash: files and folders deleted in JIG, each with where it came from, kept 30
        days (docs/editors/file-browser/trash.md)."""
        return self.data / "trash"

    @property
    def models(self) -> Path:
        """The models JIG runs itself, a folder for each kind (docs/ai/models/runtime.md):
        `llm/` and the image kinds' (`IMAGE_MODEL_KINDS`)."""
        return self.data / "models"

    @property
    def language_models(self) -> Path:
        """llama.cpp's models, GGUF files, with their settings and unfinished downloads."""
        return self.models / LANGUAGE_MODELS

    @property
    def image_resources(self) -> Path:
        """Images kept as resources (docs/graph/images/image-values.md#images-as-resources)."""
        return self.data / "images"
