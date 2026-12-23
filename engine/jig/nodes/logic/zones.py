"""Repeat, For Each and State: loops and kept state as Blender's zones, a pair of nodes
with the body between them, run once per pass (docs/graph/zones/README.md). The compiler makes each
zone one step and the executor runs its passes; neither node runs on its own."""

from ...node import Input, Items, Node, Output, node

# What a zone's items may be: every type a value can have, Any by default.
ZONE_TYPES = [
    "any",
    "float",
    "int",
    "bool",
    "string",
    "colour",
    "vector2",
    "vector3",
    "vector4",
    "json",
    "image",
    "media",
    "geometry",
    "material",
    "messages",
    "tools",
    "skills",
]
STATE = "Values carried from each pass to the next, each named and typed by hand"
LOOP = ("loop", "iterate", "while", "for")


@node(
    "logic.repeat_input",
    label="Repeat Input",
    category="Logic",
    kind="zone_input",
    pair="logic.repeat_output",
    zone="Repeat Zone",
    search=LOOP,
)
class RepeatInput(Node):
    """Where a Repeat zone starts: its body, the nodes linked from here to Repeat Output, runs
    Iterations times, each pass from what the one before gave. Iteration is the pass, from 0."""

    iterations = Input(int, default=1, min=0, description="How many passes, or the most")
    state = Items(
        types=ZONE_TYPES,
        item_name="Value",
        carries=True,
        paired=True,
        description=STATE,
    )
    iteration = Output(int, description="The pass, counting from 0")


@node(
    "logic.repeat_output",
    label="Repeat Output",
    category="Logic",
    kind="zone_output",
    pair="logic.repeat_input",
    search=LOOP,
)
class RepeatOutput(Node):
    """Where a Repeat zone ends: each value is the next pass's, and after the last pass, the
    zone's. With Continue off, the pass is the last (a while loop)."""

    state = Items(types=ZONE_TYPES, item_name="Value", carries=True, start=1, description=STATE)
    keep_going = Input(
        bool,
        id="continue",
        name="Continue",
        default=True,
        description="Whether another pass runs after this one, up to Iterations",
    )


@node(
    "logic.for_each_input",
    label="For Each Input",
    category="Logic",
    kind="zone_input",
    pair="logic.for_each_output",
    zone="For Each Zone",
    search=(*LOOP, "each", "map"),
)
class ForEachInput(Node):
    """Where a For Each zone starts: its body, the nodes linked from here to For Each Output,
    runs once per item of List, with the item as Element and its place as Index. List takes any
    output: a list of any kind (JSON, images, messages…) goes item by item, and anything else
    is a list of one."""

    values = Input(
        "any",
        id="list",
        name="List",
        default=[],
        description="The list to go over: a value that isn't a list is one item",
    )
    at_once = Input(int, default=1, min=1, description="How many passes may run at the same time")
    element = Output("any", description="The item this pass is for")
    index = Output(int, description="The item's place in the list, from 0")


@node(
    "logic.for_each_output",
    label="For Each Output",
    category="Logic",
    kind="zone_output",
    pair="logic.for_each_input",
    search=(*LOOP, "each", "map"),
)
class ForEachOutput(Node):
    """Where a For Each zone ends: each result's values, one per item, gathered into a list in
    the list's order."""

    results = Items(
        types=ZONE_TYPES,
        item_name="Result",
        gathers=True,
        start=1,
        description="Values each pass gives, each gathered into a list",
    )


STATE_SEARCH = ("state", "counter", "running total", "since last run", "simulation")
KEPT = "Values kept from one run to the next, each named and typed by hand"


@node(
    "logic.state_input",
    label="State Input",
    category="Logic",
    kind="zone_input",
    pair="logic.state_output",
    zone="State Zone",
    search=STATE_SEARCH,
)
class StateInput(Node):
    """Where a State zone starts: its body, the nodes linked from here to State Output,
    runs once a run, from the values the last run kept, each item's starting value until
    a run has kept one. Each Key keeps a state of its own."""

    key = Input(
        str,
        default="",
        description="Which saved state to use, each key keeping its own: linked from what a run "
        "is about, such as a feed's address, each feed takes up where its own last run left off",
    )
    reset = Input(
        bool,
        default=False,
        description="Whether to start again from the starting values, as the first run does",
    )
    state = Items(
        types=ZONE_TYPES,
        item_name="Value",
        carries=True,
        paired=True,
        description=KEPT,
    )
    since_last_run = Output(
        float, description="Seconds since the last run kept the state, 0 at first"
    )
    last_run = Output(
        str,
        description="When the last run that kept the state ran, as ISO 8601; empty at first",
    )
    run_count = Output(int, description="How many runs have kept the state, from 0")


@node(
    "logic.state_output",
    label="State Output",
    category="Logic",
    kind="zone_output",
    pair="logic.state_input",
    search=STATE_SEARCH,
    keeps=True,
)
class StateOutput(Node):
    """Where a State zone ends: each value is the state's next, and the zone's. With Skip
    on, the state passes through as it came, and the body doesn't run."""

    state = Items(types=ZONE_TYPES, item_name="Value", carries=True, start=1, description=KEPT)
    skip = Input(
        bool,
        default=False,
        description="Whether the state passes through unchanged, without running the body",
    )
