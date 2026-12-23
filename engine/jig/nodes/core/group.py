"""Group Input, Group Output and Group. Their sockets come from the group's interface, not from
the node definition, so they declare none here (docs/graph/model.md#special-nodes). A behaviour's
Agent Input and Agent Output declare theirs, the agent's (docs/ai/agents/behaviours.md)."""

from ...document import AGENT_INPUTS, AGENT_OUTPUTS
from ...node import Input, Node, Output, node


@node(
    "core.group_input",
    label="Group Input",
    category="Group",
    kind="group_input",
    icon="lucide:log-in",
)
class GroupInput(Node):
    """Exposes the group's input sockets. Optional; several copies may exist."""


@node(
    "core.group_output",
    label="Group Output",
    category="Group",
    kind="group_output",
    icon="lucide:log-out",
)
class GroupOutput(Node):
    """The group's results. Evaluation starts here. Exactly one per group."""


@node("core.group", label="Group", category="Group", kind="group", icon="lucide:layers")
class GroupNode(Node):
    """An instance of a group definition. Its sockets are the definition's interface."""


# ── The behaviour's interface ───────────────────────────────────────────


def _agent_outputs() -> dict[str, Output]:
    return {sid: Output(t, id=sid, name=name, description=d) for sid, name, t, d in AGENT_INPUTS}


def _agent_inputs() -> dict[str, Input]:
    return {
        sid: Input(t, id=sid, name=name, description=d, hide_value=True)
        for sid, name, t, d in AGENT_OUTPUTS
    }


AgentInput = node(
    "agent.input",
    label="Agent Input",
    category="Group",
    kind="group_input",
    icon="lucide:message-square-text",
)(
    type(
        "AgentInput",
        (),
        {
            "__doc__": "A behaviour's chat turn and the agent's settings: what the user "
            "said, the conversation so far, and the model, system prompt, tools and skills the "
            "agent was given. Only in behaviours; several copies may exist.",
            "__module__": __name__,
            **_agent_outputs(),
        },
    )
)

AgentOutput = node(
    "agent.output",
    label="Agent Output",
    category="Group",
    kind="group_output",
    icon="lucide:message-square-reply",
)(
    type(
        "AgentOutput",
        (),
        {
            "__doc__": "A behaviour's reply, and the conversation after it. It takes the "
            "Group Output's place: evaluation starts here. Exactly one, in behaviours.",
            "__module__": __name__,
            **_agent_inputs(),
        },
    )
)
