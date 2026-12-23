"""Preview: shows a value computed anyway (docs/PHILOSOPHY.md#graph-principles, principle 3)."""

from ...node import Input, Node, node


@node("utility.preview", label="Preview", category="Utility", kind="preview", icon="lucide:eye")
class Preview(Node):
    """Shows the value on its input. An observer: it never causes evaluation
    (docs/graph/execution/running.md#previews-are-observers)."""

    value = Input("any", hide_value=True)

    def run(self, value) -> dict:
        return {}
