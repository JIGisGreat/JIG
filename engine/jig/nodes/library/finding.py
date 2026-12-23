"""Find Anything, through the same operation as the command palette
(docs/architecture/operations/window.md#find-anything)."""

from typing import Any

from ...node import Input, Node, Output, node
from ...operations.finding import KINDS, LIMIT, MOST
from .projects import PROJECT


@node(
    "library.find_anything",
    label="Find Anything",
    category="Library",
    cache=False,
    search=("search", "resources", "look up"),
)
class FindAnything(Node):
    """Find what's been made by its name, description and tags, closest first, as the command
    palette does: workflows, behaviours, agents, skills, prompts, dashboards, layouts, themes,
    fonts, image resources, chats (by title), task lists, tasks, events, contacts, automations,
    projects, collections, pages of JIG's docs (by title and what they cover; Search Docs finds what
    they say), and folders and files by name. Each result has its kind, key, id, name, the start of
    its description and its score (higher is closer), and some more by kind: a task's list, an
    event's calendar and start, a contact's address book, a file's path and folder. In a project,
    only what the project has (files in the folders it points to) unless All Projects is on; outside
    one, files in the files folder and every project's. Projects themselves and the docs are always
    found. Found is how many each kind had before Limit. Kinds kept in the database (chats, events,
    contacts) are in Unsearched while it can't be reached."""

    query = Input(str, default="", description="Words to find; empty finds everything, by name")
    kinds = Input(
        "json",
        default=[],
        description=f"A list of the kinds to find, of {', '.join(KINDS)}; [] for all",
    )
    project = Input(
        str,
        default="",
        suggest="projects",
        description=f"{PROJECT}; empty for the one this run is in",
    )
    all_projects = Input(
        bool, default=False, description="Find in every project, not just the run's or Project"
    )
    limit = Input(int, default=LIMIT, min=1, max=MOST, description="The most of each kind to give")
    results = Output("json")
    found = Output("json", description="How many of each kind were found, before Limit")
    count = Output(int)
    unsearched = Output("json", description="The kinds that couldn't be searched")

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        """A chat's title, an event's and a contact's name from a server, and a synced task's
        title are worked out as their own nodes' are (untrusted-content.md)."""
        found = []
        for r in (outputs or {}).get("results") or []:
            kind, name = r.get("kind"), str(r.get("name") or "")
            if kind == "chat":
                found.append({"check": "chat", "chat": str(r.get("id") or "")})
            elif kind == "event":  # its organizer isn't given: "?"
                cal = str(r.get("calendar") or "")
                found.append({"check": "event", "calendar": cal, "organizer": "?", "title": name})
            elif kind == "contact":
                book = str(r.get("address_book") or "")
                found.append({"check": "contact", "book": book, "name": name})
            elif kind == "task":
                found.append({"check": "task", "list": str(r.get("list") or ""), "title": name})
        return found

    async def run(
        self, query: str, kinds: Any, project: str, all_projects: bool, limit: int
    ) -> dict:
        got = await self.ctx.ops.find_anything(
            # Without one, the run's project, read where a deleted one counts as none.
            query,
            kinds or None,
            project,
            all_projects,
            limit,
        )
        return {
            "results": got["results"],
            "found": got["found"],
            "count": len(got["results"]),
            "unsearched": got["unsearched"],
        }
