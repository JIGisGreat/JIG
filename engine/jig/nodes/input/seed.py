"""The Seed node: a seed for random nodes that can move each run (docs/nodes/math.md#seed)."""

from ...node import Input, Node, Output, node
from ...seeds import CONTROLS, TYPE, fresh


@node(TYPE, label="Seed", category="Input", cache=False)
class Seed(Node):
    """A seed for the nodes that take one: Random Value, a model's. Each Run says what it does
    before a run: Fixed keeps it, Increment and Decrement move it by 1, Random picks a new one.
    In the node editor the node shows the seed the last run used; runs elsewhere never change
    the workflow, so only Random gives them a new seed."""

    control = Input(
        "enum",
        name="Each Run",
        options=CONTROLS,
        description="What the seed does before each run",
    )
    seed = Input(int, default=0, min=0, description="The seed it outputs")
    out = Output(int, id="seed", name="Seed")

    def run(self, control: str, seed: int) -> dict:
        # A seed the node editor moved comes as Fixed; any other Random is picked now.
        return {"seed": fresh() if control == "random" else seed}
