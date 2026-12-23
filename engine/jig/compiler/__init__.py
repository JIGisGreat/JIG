"""Compile a workflow into an execution plan (docs/graph/execution/running.md#pipeline).

Flattening and pruning happen in one walk. It starts at the root Group Output and follows links
upstream, through Group Input and Group Output nodes and in and out of group instances,
materializing only the nodes it reaches (the *required set*). Nesting depth is unlimited: the walk
uses an explicit stack and loops, never recursion (docs/graph/groups.md#definitions-and-instances).

Flattened nodes are named by path: the ids of the group instances they sit in, then their
own id, joined with "/" (``inst_a/inst_b/node``). Root-level nodes keep their plain id.

Muted nodes and reroutes never run: the walk passes through them, from the output it arrived at to
the input that feeds it (docs/graph/model.md#node-display). Frames have no sockets, so the walk
never reaches them.

A zone (docs/graph/zones/README.md) is one step of the plan around it, its body a plan of its own;
which zone a node is in comes from links (`membership.py`), and its step from `zones.py`.
"""

from .compiling import compile_workflow
from .plan import (
    FlatNode,
    Issue,
    Plan,
    Probe,
    Severity,
    Source,
    Zone,
    errors_in,
    fixed_sockets,
    outside,
    slot,
    socket_of,
)

__all__ = [
    "FlatNode",
    "Issue",
    "Plan",
    "Probe",
    "Severity",
    "Source",
    "Zone",
    "compile_workflow",
    "errors_in",
    "fixed_sockets",
    "outside",
    "slot",
    "socket_of",
]
