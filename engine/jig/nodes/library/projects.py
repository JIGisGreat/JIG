"""Project nodes (docs/library/projects.md#operations-and-nodes): projects and collections, and
what's in them, through the same operations as the editors. A Kind menu takes Collection, so
collections need no nodes of their own."""

from typing import Any

from ...messages import Message
from ...node import Input, Items, Node, Output, node
from ...operations.errors import Invalid
from ...settings import Settings
from ...suggest import suggestions
from ..common import FIELDS, RELATIVE, changes_with, name_field

PROJECT = "A project's key (project:<id>) or a collection's (collection:<id>), from List Projects"
RUNS = f"{PROJECT}; empty for the one this run is in"
PARENT = "The key of the project or collection it's in, from List Projects"
PARENTS = (
    "The keys of the projects and collections it's in, from List Projects: a list, or text "
    "with one per line"
)
KIND = [("project", "Project"), ("collection", "Collection")]
COLLECTION = ("kind", ["collection"])
KEYS = (
    "Resources' keys (agent:<id>, lib:<workflow>:<group>, chat:<id>, task:<id>…): a list, text "
    "with one per line, or List Project Items' output"
)
PATHS = (
    "Files' and folders' paths: a list, text with one per line, or List Project Items' output. "
    + RELATIVE
)


def project_for(ctx: Any, project: str) -> str:
    """A node's Project, or when it's empty the project the run is in
    (docs/library/projects.md#runs-carry-their-project)."""
    ref = project.strip() or ctx.project or ""
    if not ref:
        raise Invalid("give a project's key: this run isn't in a project")
    return ref


def texts(value: Any, field: str) -> list[str]:
    """Pointers as a node is given them: a list of them or of items (List Project Items', each
    giving its `field`), or text with one per line."""
    if isinstance(value, str):
        value = value.splitlines()
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list | tuple):
        raise Invalid("give a list, or text with one per line")
    found = (v.get(field, "") if isinstance(v, dict) else v for v in value)
    return [s for s in (str(v).strip() for v in found) if s]


@suggestions("projects")
async def project_keys(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    found = ops.list_projects("project")
    names = {p["key"]: p["name"] for p in found}
    projects, collections = Message("Projects"), Message("Collections")
    out: list[dict[str, Any]] = [
        {"value": p["key"], "label": p["name"], "group": projects} for p in found
    ]
    for c in ops.list_projects("collection"):
        within = ", ".join(names.get(k, "") for k in c["projects"]) or Message("No project")
        out.append({"value": c["key"], "label": c["name"], "group": collections, "detail": within})
    return out


@node("projects.list", label="List Projects", category="Projects", cache=False)
class ListProjects(Node):
    """The projects, each with its key, name and pointers; or with Kind Collection, the
    collections, those in Parent when it's given."""

    kind = Input("enum", options=KIND, default="project", description="Projects or collections")
    parent = Input(
        str,
        default="",
        suggest="projects",
        usage_by_menu=COLLECTION,
        description=f"{PARENT}; empty for every collection",
    )
    projects_out = Output("json", id="projects", name="Projects")
    count = Output(int)

    def run(self, kind: str, parent: str) -> dict:
        found = self.ctx.ops.list_projects(kind, parent if kind == "collection" else "")
        return {"projects": found, "count": len(found)}


@node("projects.get", label="Get Project", category="Projects", cache=False)
class GetProject(Node):
    """A project or collection: its name, parents and pointers."""

    project = Input(str, suggest="projects", description=RUNS)
    out = Output("json", id="info", name="Project")
    name = Output(str)

    def run(self, project: str) -> dict:
        got = self.ctx.ops.get_project(project_for(self.ctx, project))
        return {"info": got, "name": got["name"]}


@node(
    "projects.create",
    label="Create Project",
    category="Projects",
    side_effects="Adds a project or collection",
    search=("collection", "bin"),
)
class CreateProject(Node):
    """A new, empty project, or collection in Parent; Update Project links it into more.
    Outputs its key."""

    kind = Input("enum", options=KIND, default="project", description="A project or a collection")
    project_name = Input(str, id="name", name="Name", default="Project", description="Its name")
    parent = Input(
        str,
        default="",
        suggest="projects",
        usage_by_menu=COLLECTION,
        description=f"{PARENT}; empty for none",
    )
    out = Output(str, id="project", name="Project")

    def run(self, kind: str, name: str, parent: str) -> dict:
        data: dict[str, Any] = {"type": kind, "name": name}
        if kind == "collection" and parent.strip():
            data["parents"] = [parent.strip()]
        done = self.ctx.ops.create_project(data, self.ctx.cause)
        return {"project": done["key"]}


@node(
    "projects.update",
    label="Update Project",
    category="Projects",
    side_effects="Changes a project or collection",
)
class UpdateProject(Node):
    """Change a project or collection: the fields picked as sockets, and Changes, what to set
    (name, and a collection's parents, the keys of every project and collection it's in; none for
    none). Outputs its key."""

    project = Input(str, suggest="projects", description=PROJECT)
    changes = Input(
        "json",
        default={},
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = Items(
        fields=[
            name_field("project"),
            Input(
                "json",
                id="parents",
                default=[],
                description=f"A collection's: {PARENTS}; empty for none",
            ),
        ],
        description=FIELDS,
    )
    out = Output(str, id="project", name="Project")

    def run(self, project: str, changes: Any, fields: dict[str, Any]) -> dict:
        changes = changes_with(changes, fields)
        if "parents" in changes:
            changes["parents"] = texts(changes["parents"] or [], "key")
        done = self.ctx.ops.update_project(project.strip(), changes, self.ctx.cause)
        return {"project": done["key"]}


@node(
    "projects.delete",
    label="Delete Project",
    category="Projects",
    side_effects="Deletes a project or collection",
)
class DeleteProject(Node):
    """Delete a project or collection and the collections in it; what they point to stays.
    Outputs its key."""

    project = Input(str, suggest="projects", description=PROJECT)
    out = Output(str, id="project", name="Project")

    def run(self, project: str) -> dict:
        return {"project": self.ctx.ops.delete_project(project.strip(), self.ctx.cause)}


@node(
    "projects.add",
    label="Add to Project",
    category="Projects",
    side_effects="Changes what's in a project",
)
class AddToProject(Node):
    """Point a project or collection to resources and files; added to a collection, they join
    its project too. Nothing is copied. Outputs its key."""

    project = Input(str, suggest="projects", description=RUNS)
    keys = Input("json", default=[], description=KEYS)
    paths = Input("json", default=[], description=PATHS)
    out = Output(str, id="project", name="Project")

    def run(self, project: str, keys: Any, paths: Any) -> dict:
        done = self.ctx.ops.add_to_project(
            project_for(self.ctx, project), texts(keys, "key"), texts(paths, "path"), self.ctx.cause
        )
        return {"project": done["key"]}


@node(
    "projects.remove",
    label="Remove from Project",
    category="Projects",
    side_effects="Changes what's in a project",
)
class RemoveFromProject(Node):
    """Take resources and files out of a project or collection, never deleting them; out of a
    project, they leave its collections too. Outputs its key."""

    project = Input(str, suggest="projects", description=RUNS)
    keys = Input("json", default=[], description=KEYS)
    paths = Input("json", default=[], description=PATHS)
    out = Output(str, id="project", name="Project")

    def run(self, project: str, keys: Any, paths: Any) -> dict:
        done = self.ctx.ops.remove_from_project(
            project_for(self.ctx, project), texts(keys, "key"), texts(paths, "path"), self.ctx.cause
        )
        return {"project": done["key"]}


@node("projects.list_items", label="List Project Items", category="Projects", cache=False)
class ListProjectItems(Node):
    """What a project or collection points to: each item's key or path, kind and name, and
    whether a file is missing."""

    project = Input(str, suggest="projects", description=RUNS)
    kind = Input(
        str,
        default="",
        description="Only items of this kind (agent, workflow, chat, file, folder…); empty for all",
    )
    items_out = Output("json", id="items", name="Items")
    count = Output(int)

    def run(self, project: str, kind: str) -> dict:
        found = self.ctx.ops.list_project_items(project_for(self.ctx, project), kind)
        return {"items": found, "count": len(found)}
