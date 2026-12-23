"""Edges between records: Relate Records, Unrelate and Get Related
(docs/architecture/database/records.md#edges)."""

from typing import Any

from ...node import Input, Node, Output, node
from .records import RECORD, fields_of

EDGE_TABLE = "The table of edges, such as wrote or cites (made if it isn't there)"


@node(
    "database.relate",
    label="Relate Records",
    category="Database",
    side_effects="Adds an edge between records",
)
class RelateRecords(Node):
    """Link one record to another by an edge: a record of its own in a table of edges, from
    From to To, with fields of its own. Both records must be there. Outputs the edge and its
    id."""

    frm = Input(str, id="from", name="From", description=RECORD)
    table = Input(
        str, name="Edge Table", default="links", suggest="database.tables", description=EDGE_TABLE
    )
    to = Input(str, name="To", description=RECORD)
    data = Input("json", default={}, description="The edge's own fields")
    edge = Output("json")
    edge_id = Output(str, id="id", name="ID")

    async def run(self, table: str, to: str, data: Any, **inputs: Any) -> dict:
        e = await self.ctx.ops.relate_records(
            inputs["from"].strip(), table, to.strip(), fields_of(data), self.ctx.cause
        )
        return {"edge": e, "id": e["id"]}


@node(
    "database.unrelate",
    label="Unrelate",
    category="Database",
    side_effects="Deletes edges between records",
)
class Unrelate(Node):
    """Delete the edges of a table from one record to another. Leave From or To empty for every
    such edge to To or from From. One edge by its id is deleted by Delete Record. Outputs the
    edges as they were and how many."""

    frm = Input(str, id="from", name="From", default="", description=RECORD)
    table = Input(
        str, name="Edge Table", default="", suggest="database.tables", description=EDGE_TABLE
    )
    to = Input(str, name="To", default="", description=RECORD)
    edges = Output("json")
    count = Output(int)

    async def run(self, table: str, to: str, **inputs: Any) -> dict:
        gone = await self.ctx.ops.unrelate_records(
            inputs["from"].strip(), table, to.strip(), self.ctx.cause
        )
        return {"edges": gone, "count": len(gone)}


@node("database.get_related", label="Get Related", category="Database", cache=False)
class GetRelated(Node):
    """The records a record is linked to by edges: Out follows its edges to other records, In
    those from other records to it, Both either way. Also From starts from more records too, as
    the Database editor's Graph view does from a table. Depth follows edges from those too.
    Edges are the edges followed between them, those to a record that isn't there left out; More
    is true when Limit, or a record with very many edges, left some out, and Left Out counts the
    records Limit left out."""

    record_id = Input(str, id="id", name="ID", description=RECORD)
    also = Input(
        "json", name="Also From", default=[], description="More records' ids to start from too"
    )
    direction = Input(
        "enum",
        options=[("out", "Out", "edges"), ("in", "In", "edges"), ("both", "Both")],
        description="Which edges to follow: from the record, to it, or both",
    )
    table = Input(
        str,
        name="Edge Table",
        default="",
        suggest="database.tables",
        description="Follow only this table's edges; empty: every table's",
    )
    depth = Input(int, default=1, min=1, max=10, description="How many edges away to go")
    limit = Input(int, default=100, min=1, max=1000, description="The most records to give")
    records = Output("json")
    ids = Output("json", name="IDs")
    edges = Output("json")
    more = Output(bool)
    left = Output(int, name="Left Out")

    async def run(
        self, id: str, also: Any, direction: str, table: str, depth: int, limit: int
    ) -> dict:
        more = [str(x) for x in (also if isinstance(also, list) else [also] if also else [])]
        starts = [x for x in [id.strip(), *more] if x]
        found = await self.ctx.ops.related_records(
            starts if len(starts) != 1 else starts[0],
            direction,
            table.strip(),
            depth=depth,
            limit=limit,
        )
        return {
            "records": found["records"],
            "ids": [r["id"] for r in found["records"]],
            "edges": found["edges"],
            "more": found["more"],
            "left": found["left"],
        }
