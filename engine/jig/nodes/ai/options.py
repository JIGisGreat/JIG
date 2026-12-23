"""The Options field list Chat and Agent share (docs/ai/models/nodes.md#options): every setting a
connection may send, each dimmed for the connections that don't."""

from typing import Any

from ...node import Input, Items
from ...providers import KINDS

CONTEXT = (
    "The tokens the model sees at once. 0 uses what fits on this machine for a model that runs "
    "here, else its runtime's default; either way, a prompt that doesn't fit fails rather than "
    "losing its start"
)
DESCRIPTION = (
    "Settings for the model, picked with Add Option. One not picked isn't sent, so the model's "
    "own applies; one the model's connection doesn't use is dimmed"
)

# The options whose 0 means "not sent", and the one a field's id names otherwise.
UNSET_AT_ZERO = ("top_k", "max_tokens", "context")
OPTION_OF = {"context_length": "context"}


def uses(option: str) -> tuple[str, ...]:
    """The kinds of connection that send an option
    (docs/graph/nodes/menus-and-panels.md#inputs-a-connection-uses)."""
    return tuple(k for k, p in KINDS.items() if option in p.options)


def options_list(panel: str | None = None) -> Items:
    """Chat's and Agent's Options: a field list of every setting a connection may send, in the
    node's `panel` when given (Agent's Advanced)."""

    def field(t: Any, id: str, description: str, **kw: Any) -> Input:
        return Input(
            t, id=id, description=description, connections=uses(OPTION_OF.get(id, id)), **kw
        )

    return Items(
        id="options",
        item_name="Option",
        panel=panel,
        description=DESCRIPTION,
        fields=[
            field(
                float,
                "temperature",
                "How varied the reply is: 0 picks the likeliest words, higher is freer",
                default=0.8,
                min=0.0,
                soft_max=2.0,
                step=0.05,
            ),
            field(
                float,
                "top_p",
                "Choose among the likeliest words whose chances add up to this: lower is safer",
                name="Top P",
                default=0.9,
                min=0.0,
                max=1.0,
                step=0.01,
            ),
            field(
                int,
                "top_k",
                "Choose among this many of the likeliest words; 0 isn't sent",
                name="Top K",
                default=40,
                min=0,
            ),
            field(
                float,
                "min_p",
                "Leave out words less likely than this share of the likeliest one's",
                name="Min P",
                default=0.05,
                min=0.0,
                max=1.0,
                step=0.01,
            ),
            field(
                int,
                "max_tokens",
                "The reply's length at most, in tokens; 0 isn't sent, so the model's own applies",
                default=0,
                min=0,
            ),
            field(int, "context_length", CONTEXT, default=0, min=0),
            field(
                str,
                "stop",
                "Text that ends the reply where the model writes it, one per line",
                default="",
                multiline=True,
            ),
            field(
                float,
                "repeat_penalty",
                "Less of the words it has just written: 1 is none, higher is less",
                default=1.0,
                min=0.0,
                soft_max=2.0,
                step=0.05,
            ),
            field(
                int,
                "repeat_last_n",
                "How many of the last tokens Repeat Penalty looks back over: 0 for none; not "
                "picked, the model's own",
                name="Repeat Window",
                default=64,
                min=0,
            ),
            field(
                float,
                "presence_penalty",
                "Less of any word it has used already: 0 is none",
                default=0.0,
                soft_min=-2.0,
                soft_max=2.0,
                step=0.1,
            ),
            field(
                float,
                "frequency_penalty",
                "Less of a word the more often it has used it: 0 is none",
                default=0.0,
                soft_min=-2.0,
                soft_max=2.0,
                step=0.1,
            ),
            field(
                float,
                "typical_p",
                "Choose among the words about as likely as the model expects: lower is narrower, "
                "1 is off",
                name="Typical P",
                default=0.95,
                min=0.0,
                max=1.0,
                step=0.01,
            ),
            field(
                float,
                "top_n_sigma",
                "Choose among the words within this many standard deviations of the likeliest: "
                "lower is safer",
                name="Top N Sigma",
                default=1.0,
                min=0.0,
                soft_max=5.0,
                step=0.1,
            ),
            field(
                float,
                "xtc_probability",
                "How often XTC leaves out the likeliest words, for less predictable writing: 0 is "
                "never",
                name="XTC Probability",
                default=0.5,
                min=0.0,
                max=1.0,
                step=0.01,
            ),
            field(
                float,
                "xtc_threshold",
                "The chance above which XTC leaves a word out, all but the least likely of those "
                "above it",
                name="XTC Threshold",
                default=0.1,
                min=0.0,
                max=0.5,
                step=0.01,
            ),
            field(
                float,
                "dry_multiplier",
                "How strongly DRY keeps it from repeating whole phrases: 0 is off",
                name="DRY Multiplier",
                default=0.8,
                min=0.0,
                soft_max=2.0,
                step=0.05,
            ),
            field(
                float,
                "dry_base",
                "How much faster DRY's penalty grows as a repeat gets longer",
                name="DRY Base",
                default=1.75,
                min=1.0,
                soft_max=4.0,
                step=0.05,
            ),
            field(
                int,
                "dry_allowed_length",
                "The longest repeat, in tokens, DRY lets through",
                name="DRY Allowed Length",
                default=2,
                min=1,
            ),
            field(
                int,
                "dry_penalty_last_n",
                "How many of the last tokens DRY looks back over: 0 for none; not picked, the "
                "whole context",
                name="DRY Window",
                default=1024,
                min=0,
            ),
            field(
                "enum",
                "mirostat",
                "Keep the reply's surprise near Mirostat Tau, in place of Top K, Top P and the "
                "other choosers",
                options=[("1", "Mirostat"), ("2", "Mirostat 2.0")],
                default="2",
            ),
            field(
                float,
                "mirostat_tau",
                "The surprise Mirostat aims for: lower is more focused",
                name="Mirostat Tau",
                default=5.0,
                min=0.0,
                soft_max=10.0,
                step=0.1,
            ),
            field(
                float,
                "mirostat_eta",
                "How quickly Mirostat corrects toward its aim",
                name="Mirostat Eta",
                default=0.1,
                min=0.0,
                max=1.0,
                step=0.01,
            ),
            field(
                float,
                "dynatemp_range",
                "How far the temperature may move either side of Temperature, lower where the "
                "model is sure: 0 keeps it fixed",
                name="Dynamic Temperature",
                default=0.5,
                min=0.0,
                soft_max=2.0,
                step=0.05,
            ),
            field(
                float,
                "dynatemp_exponent",
                "How Dynamic Temperature follows the model's certainty: higher keeps it low longer",
                name="Dynamic Temperature Exponent",
                default=1.0,
                min=0.0,
                soft_max=4.0,
                step=0.1,
            ),
            field(
                str,
                "grammar",
                "A GBNF grammar the reply must follow, as llama.cpp writes them; not with tools",
                default="",
                multiline=True,
            ),
            field(
                str,
                "logit_bias",
                "Words made likelier or less likely, one per line: the word, a colon, and how "
                "much, from -100 to 100, or never",
                default="",
                multiline=True,
            ),
            field(
                "enum",
                "effort",
                "How much a reasoning model thinks before it answers",
                options=[("low", "Low"), ("medium", "Medium"), ("high", "High")],
                default="medium",
            ),
        ],
    )
