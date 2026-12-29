"""Dashboard nodes (docs/editors/dashboard/dashboards.md#nodes): dashboards as data, through the
same operations as the Dashboard editor (docs/architecture/operations/README.md). Which dashboard
Home shows is window state, with no node."""

from typing import Any

from ...node import Input, Items, Node, Output, node
from ...settings import Settings
from ...suggest import suggestions
from ..common import (
    FIELDS,
    PICTURE,
    catalogue_field,
    changes_with,
    description_field,
    icon_field,
    name_field,
)

DASHBOARD = "A dashboard's key (dashboard:<id>), from List Dashboards"


@suggestions("dashboards")
async def dashboard_keys(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    return [{"value": d["key"], "label": d["name"]} for d in ops.list_dashboards()]


@node("dashboards.list", label="List Dashboards", category="Dashboards", cache=False)
class ListDashboards(Node):
    """The dashboards: each one's key, name, description, grid, placements and background."""

    dashboards_out = Output("json", id="dashboards", name="Dashboards")
    count = Output(int)

    def run(self) -> dict:
        found = self.ctx.ops.list_dashboards()
        return {"dashboards": found, "count": len(found)}


@node("dashboards.get", label="Get Dashboard", category="Dashboards", cache=False)
class GetDashboard(Node):
    """A dashboard, with what each of its workflow forms runs."""

    dashboard = Input(str, suggest="dashboards", description=DASHBOARD)
    out = Output("json", id="info", name="Dashboard")
    name = Output(str)

    def run(self, dashboard: str) -> dict:
        got = self.ctx.ops.get_dashboard(dashboard.strip())
        return {"info": got, "name": got["name"]}


@node("dashboards.check_wires", label="Check Dashboard Wires", category="Dashboards", cache=False)
class CheckDashboardWires(Node):
    """Whether a dashboard's wires loop now, after a widget's interface changed: outputs the
    wire that makes the loop, empty when none does."""

    dashboard = Input(str, suggest="dashboards", description=DASHBOARD)
    loops = Output(bool, name="Loops")
    wire = Output(str, name="Wire")

    def run(self, dashboard: str) -> dict:
        got = self.ctx.ops.check_dashboard_wires(dashboard.strip())
        return {"loops": bool(got["loop"]), "wire": got["loop"] or ""}


@node(
    "dashboards.create",
    label="Create Dashboard",
    category="Dashboards",
    side_effects="Adds a dashboard",
)
class CreateDashboard(Node):
    """A new, empty dashboard. Outputs its key."""

    dashboard_name = Input(
        str, id="name", name="Name", default="Dashboard", description="The dashboard's name"
    )
    description = Input(str, multiline=True, description="What it's for")
    columns = Input(int, default=12, min=1, max=48, description="How many columns its grid has")
    out = Output(str, id="dashboard", name="Dashboard")

    def run(self, name: str, description: str, columns: int) -> dict:
        data = {"name": name, "description": description, "columns": columns}
        done = self.ctx.ops.create_dashboard(data, self.ctx.cause)
        return {"dashboard": done["key"]}


@node(
    "dashboards.update",
    label="Update Dashboard",
    category="Dashboards",
    side_effects="Changes a dashboard",
)
class UpdateDashboard(Node):
    """Change a dashboard: the fields picked as sockets, and Changes, what to set (name,
    description, catalogue, icon, columns, row_height, gap, placements (the whole list),
    keep_author (true: a viewer's changes last their session), parameters (the whole list, each
    {id, name, type, default, description}), background (merged: picture, dim, blur, and layers,
    its effects bottom to top, each {id, effect, and its settings})). A placement's `header`:
    false hides its header outside Edit mode; a workflow form's `keep_results`: true keeps its
    last run's results past the session (Get Dashboard gives them as its `kept`). A placement's
    wires:
    `bindings`, its inputs by id, each {kind: placement, placement, output} (another placement's
    id and output) or {kind: param, param} (one of the dashboard's parameters); `actions`, each
    {event, placement, do} (run, refresh, or an area widget's action) or {event, placement,
    input, value}. logic: its wiring's logic nodes, the whole list, each {id, type
    (logic.compare, logic.boolean_math or logic.switch), properties (Switch's data_type;
    Compare's, float for a and b or string for a_string and b_string, equal or not_equal), values
    (its inputs' own), bindings (as a placement's; a placement binding may name a logic node)}.
    Outputs its key."""

    dashboard = Input(str, suggest="dashboards", description=DASHBOARD)
    changes = Input(
        "json",
        default={},
        approvals_inside=True,
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = Items(
        fields=[
            name_field("dashboard"),
            description_field("dashboard"),
            catalogue_field(),
            icon_field(),
            Input(
                int,
                id="columns",
                default=12,
                min=1,
                max=48,
                description="How many columns its grid has",
            ),
            Input(
                int,
                id="row_height",
                default=64,
                min=24,
                max=400,
                description="How tall a row of its grid is, in pixels",
            ),
            Input(
                int,
                id="gap",
                default=8,
                min=0,
                max=64,
                description="The space between widgets, in pixels",
            ),
            Input(
                "json",
                id="placements",
                default=[],
                approvals_inside=True,
                description="Every widget placed on it, the whole list, as Get Dashboard gives it",
            ),
            Input(
                bool,
                id="keep_author",
                name="Keep Author's State",
                default=False,
                description="What a viewer changes lasts their session, and isn't saved",
            ),
            Input(
                "json",
                id="parameters",
                default=[],
                description="Its parameters, the whole list, each set where it's shown",
            ),
            Input(
                "json",
                id="logic",
                default=[],
                description="Its wiring's logic nodes, the whole list, as Get Dashboard gives them",
            ),
            Input(
                "json",
                id="background",
                default={},
                description="Its background, merged: picture, dim, blur, and layers, its effects",
            ),
        ],
        description=FIELDS,
    )
    out = Output(str, id="dashboard", name="Dashboard")

    def run(self, dashboard: str, changes: Any, fields: dict[str, Any]) -> dict:
        changes = changes_with(changes, fields, ("catalogue", "icon"))
        done = self.ctx.ops.update_dashboard(dashboard.strip(), changes, self.ctx.cause)
        return {"dashboard": done["key"]}


@node(
    "dashboards.delete",
    label="Delete Dashboard",
    category="Dashboards",
    side_effects="Deletes a dashboard",
)
class DeleteDashboard(Node):
    """Delete a dashboard. Outputs its key."""

    dashboard = Input(str, suggest="dashboards", description=DASHBOARD)
    out = Output(str, id="dashboard", name="Dashboard")

    def run(self, dashboard: str) -> dict:
        return {"dashboard": self.ctx.ops.delete_dashboard(dashboard.strip(), self.ctx.cause)}


@node(
    "dashboards.set_picture",
    label="Set Dashboard Picture",
    category="Dashboards",
    side_effects="Changes a dashboard's picture",
)
class SetDashboardPicture(Node):
    """Copy a picture, a file or an image such as a resource, into the dashboard's folder and
    show it behind its widgets; an empty path removes it. Outputs its key."""

    dashboard = Input(str, suggest="dashboards", description=DASHBOARD)
    path = Input(
        str,
        subtype="file_path",
        picture="shown",
        description=PICTURE,
    )
    out = Output(str, id="dashboard", name="Dashboard")

    def run(self, dashboard: str, path: str) -> dict:
        given = path.strip() or None
        done = self.ctx.ops.set_dashboard_picture(dashboard.strip(), given, self.ctx.cause)
        return {"dashboard": done["key"]}
