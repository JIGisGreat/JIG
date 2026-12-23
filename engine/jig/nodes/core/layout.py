"""Layout nodes, as in Blender's Add › Layout menu (JIG's Utilities › Layout). Neither runs: the
compiler follows a reroute's link straight through, and a frame is only a box drawn around other
nodes (docs/graph/model.md#special-nodes)."""

from ...node import Input, Node, Output, node


@node("core.reroute", label="Reroute", category="Layout", kind="reroute")
class Reroute(Node):
    """A point on a link, for tidying long links. Takes the type of what's linked into it."""

    input = Input("any", hide_value=True)
    output = Output("any")


@node("core.frame", label="Frame", category="Layout", kind="frame")
class Frame(Node):
    """A labelled box around nodes. Nodes in a frame move with it."""
