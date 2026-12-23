"""Looking up node types and checking a workflow, for an agent building one
(docs/ai/building-workflows.md): the node types as the editor is given them, and what a run
would refuse, through the operations the editor's search and warnings use."""

from typing import Any

from ...node import Input, Node, Output, node


@node(
    "workflows.find_node_types",
    label="Find Node Types",
    category="Workflows",
    cache=False,
    search=("nodes", "search", "look up"),
)
class FindNodeTypes(Node):
    """Find the node types a workflow can use by words, as the Add menu's search finds them:
    each word in a type's label, id, category or description. Each found has its id (the
    `type` a workflow's document gives a node), label, category and the first sentence of its
    description, the closest first. Describe Node Type gives one's sockets."""

    query = Input(str, description="Words for what the node does; empty lists every node type")
    limit = Input(int, default=20, min=1, max=1000, description="The most node types to find")
    found = Output("json")
    count = Output(int)

    def run(self, query: str, limit: int) -> dict:
        found = self.ctx.ops.find_node_types(query, limit)
        return {"found": found, "count": len(found)}


@node(
    "workflows.describe_node_type",
    label="Describe Node Type",
    category="Workflows",
    cache=False,
)
class DescribeNodeType(Node):
    """A node type as the node editor is given it (docs/graph/nodes/README.md), to write a node of
    it in a workflow's document: its label and description, its properties, inputs and outputs,
    each with its id (what a link and a node's values name), type, default and options, and
    its item lists. A node's values are its inputs' and properties', by id."""

    type_id = Input(
        str,
        id="type",
        name="Type",
        description="The node type's id, from Find Node Types, or its label",
    )
    described = Output("json", id="node", name="Node")

    def run(self, type: str) -> dict:
        return {"node": self.ctx.ops.describe_node_type(type)}


@node("workflows.check", label="Check Workflow", category="Workflows", cache=False)
class CheckWorkflow(Node):
    """Check a workflow without saving or running it: a document, as Save Workflow takes one,
    or a saved workflow. It's filled in and checked as Save Workflow does, then compiled as a
    run is, for what a run would refuse: a link between types that don't convert, an input that
    must be linked, a cycle, no Group Output. OK is true when nothing would stop it; Problems
    has each `{message, what, fix, group, node, socket, path, severity}`, warnings too."""

    document = Input(
        "json",
        default={},
        description="The workflow's document, as Save Workflow takes one; empty to check the "
        "saved workflow",
    )
    workflow = Input(
        str,
        suggest="workflows",
        description="A saved workflow's id, checked when there's no document; with one, the id "
        "it's checked as",
    )
    ok = Output(bool, name="OK")
    problems = Output("json")

    def run(self, document: Any, workflow: str) -> dict:
        return self.ctx.ops.check_workflow(document, workflow)
