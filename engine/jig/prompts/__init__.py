"""Prompt assets (docs/ai/prompts.md).

A **prompt** is a reusable template: a Markdown file in `data/prompts/<id>.md` whose YAML front
matter holds its id, name, variables and the asset metadata, and whose body is the template, in
Format String's syntax (`{name}`, `{{` and `}}` for braces). A placeholder the front matter doesn't
declare is still a variable (a string), so a file written by hand works as it reads. The id in the
front matter goes with the file wherever it's copied or renamed; a file without one is known by
its name.

A workflow uses a prompt as a **linked group** keyed `prompt:<id>` (`as_group`): its interface is
the variables and its contents are Group Input → Format String → Group Output, so it follows the
saved prompt, survives a missing one and can be made local like any linked group
(docs/graph/groups.md#linked-workflows). Everything else (the Fill Prompt node, `/` in a chat) fills
it with `fill`.
"""

from .files import (
    EMPTY,
    ICON,
    NAME,
    PROMPT_PREFIX,
    TYPES,
    Prompt,
    Variable,
    check_variables,
    format_text,
    front_problem,
    named,
    new_id,
    own_id,
    parse,
    placeholders,
    prompt_of,
    read_prompt,
    text,
    variables,
    with_id,
)
from .store import PromptStore
from .using import as_group, fill, interface

__all__ = [
    "EMPTY",
    "ICON",
    "NAME",
    "PROMPT_PREFIX",
    "Prompt",
    "PromptStore",
    "TYPES",
    "Variable",
    "as_group",
    "check_variables",
    "fill",
    "format_text",
    "front_problem",
    "interface",
    "named",
    "new_id",
    "own_id",
    "parse",
    "placeholders",
    "prompt_of",
    "read_prompt",
    "text",
    "variables",
    "with_id",
]
