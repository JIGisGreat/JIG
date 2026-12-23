"""The engine's part of translation's template (docs/architecture/i18n/keys.md#the-template): the
text the editor draws from the registry, which it translates as Blender translates node names. Every
node's label, category, description and side effects, its sockets', properties' and item lists'
names, descriptions and option labels, the socket types' labels, and the Add menu's, each with
the context ``node``, or ``node-<word>`` for a label, a socket's name or an option's label given a
context of its own, where the same English means another thing elsewhere in the nodes.
``python -m jig.i18n`` prints them for ``npm run i18n:template``.

A description keeps its ``{files}``, a value the editor fills in, as the registry's ``text()``
otherwise would.

And the engine's messages (docs/architecture/i18n/engine.md#the-engines-messages): each operation's
error raised with its id written out, found in the source, with the context ``engine`` and used
by its file."""

from __future__ import annotations

import ast
import inspect
import json
import sys
from pathlib import Path
from typing import Any

from .node import Input, Items, NodeSpec, Output, Property
from .registry import MenuEntry, Registry, default_registry
from .registry.descriptors import OTHER

CONTEXT = "node"
MESSAGES = "engine"
# Between a context and its key in a catalogue, as in gettext's files and the editor's
# `catalogueKey()` (src/lib/i18n/translate.ts).
SEPARATOR = "\u0004"


def strings(reg: Registry) -> dict[str, list[str]]:
    """Each string the editor draws from the registry, as its catalogue key, to where it's used:
    ``node:<id>``, ``type:<id>`` or ``menu``, sorted."""
    found: dict[str, set[str]] = {}

    def add(text: str | None, where: str, context: str | None = None) -> None:
        text = inspect.cleandoc(text) if text else ""
        if text.strip():
            found.setdefault(f"{node_context(context)}{SEPARATOR}{text}", set()).add(where)

    for t in reg.types.values():
        add(t.label, f"type:{t.id}")
    for spec in reg.nodes.values():
        _node(spec, lambda text, ctx=None, where=f"node:{spec.id}": add(text, where, ctx))
    for label in [*_menu_labels(reg.menu), OTHER]:
        add(label, "menu")
    for place in reg.places.values():
        for label in place.menu:
            add(label, "menu")
    return {k: sorted(v) for k, v in sorted(found.items())}


def node_context(word: str | None) -> str:
    """The catalogue context of a node's text: ``node``, or ``node-<word>`` for text given a
    context of its own, as the editor's `t.node()` looks it up."""
    return f"{CONTEXT}-{word}" if word else CONTEXT


def _node(spec: NodeSpec, add: Any) -> None:
    add(spec.label, spec.label_context)
    for text in (spec.category, spec.description, spec.side_effects, spec.zone):
        add(text)
    sockets: list[Input | Output | Property] = [*spec.properties, *spec.inputs, *spec.outputs]
    for items in spec.items:
        sockets.extend(items.fields)
    for s in sockets:
        add(s.name, s.context)
        add(s.description)
        for option in getattr(s, "options", None) or []:
            add(option["label"], option.get("context"))
        for name in (getattr(s, "names_by_menu", None) or ("", {}))[1].values():
            add(name)
    for items in spec.items:
        _items(items, add)
    for panel in spec.panels:
        add(panel.name)
        add(panel.description)


def _items(items: Items, add: Any) -> None:
    for text in (items.name, items.description, items.hint, items.item_name):
        add(text)


def _menu_labels(entries: list[MenuEntry]) -> list[str]:
    """The submenus' labels, walked with a stack."""
    out: list[str] = []
    stack = list(entries)
    while stack:
        e = stack.pop()
        if isinstance(e, tuple):
            out.append(e[0])
            stack.extend(e[1])
    return out


# What every message is: an error raised with its id (`messages.py`).
SAID: tuple[str, str] = ("messages", "Said")
# A message id chosen before it's raised or said, and what the engine says that isn't an error.
MSG: tuple[str, str] = ("messages", "msg")
MESSAGE: tuple[str, str] = ("messages", "Message")
# A message with plural forms, its English pair written out: said, or chosen before it's said.
PLURALS: tuple[tuple[str, str], ...] = (("messages", "counted"), ("messages", "plural"))
# A message with a context word of its own, its second text: its key is `engine-<context>`.
CONTEXTUAL: tuple[str, str] = ("messages", "contextual")
PACKAGE = Path(__file__).parent

Name = tuple[str, str]  # a module and a name in it


def messages(root: Path = PACKAGE) -> dict[str, list[str]]:
    """Each message raised with its id written out, as its catalogue key, to the files that raise
    it (``engine/jig/…``), sorted: the first text written out given to an error that is a
    ``Said``, defined as one or deriving from one, however its module imports it, or to
    ``msg``, ``Message``, ``counted`` or ``plural``."""
    return {k: sorted(used) for k, (used, _) in sorted(_found(root).items())}


def plurals(root: Path = PACKAGE) -> dict[str, str]:
    """Each message with plural forms, as its catalogue key, to its English plural: the second
    text written out given to ``counted`` or ``plural``
    (docs/architecture/i18n/engine.md#plurals)."""
    return {k: many for k, (_, many) in sorted(_found(root).items()) if many}


def _found(root: Path) -> dict[str, tuple[set[str], str]]:
    modules = _Modules(root)
    said = modules.said()
    found: dict[str, tuple[set[str], str]] = {}
    for mod, (path, tree) in modules.trees.items():
        where = f"engine/jig/{path.relative_to(root).as_posix()}"
        for n in ast.walk(tree):
            if not isinstance(n, ast.Call):
                continue
            named = modules.named(mod, n.func)
            if named not in said and named not in (MSG, MESSAGE, CONTEXTUAL, *PLURALS):
                continue
            texts = [a.value for a in n.args if isinstance(a, ast.Constant)]
            texts = [t for t in texts if isinstance(t, str)]
            text = texts[0] if texts else ""
            many = texts[1] if named in PLURALS and len(texts) > 1 else ""
            context = MESSAGES
            if named == CONTEXTUAL and len(texts) > 1:
                context = f"{MESSAGES}-{texts[1]}"
            if text.strip():
                used, was = found.setdefault(f"{context}{SEPARATOR}{text}", (set(), many))
                used.add(where)
                if many and not was:
                    found[f"{context}{SEPARATOR}{text}"] = (used, many)
    return found


class _Modules:
    """The package's modules as written: what each defines and imports, so a name used in one is
    followed to the class it is."""

    def __init__(self, root: Path):
        self.trees: dict[str, tuple[Path, ast.Module]] = {}
        for path in sorted(root.rglob("*.py")):
            parts = path.relative_to(root).with_suffix("").parts
            mod = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
            self.trees[mod] = (path, ast.parse(path.read_text(encoding="utf-8")))
        self.classes: dict[Name, list[ast.expr]] = {}
        self.imports: dict[Name, Name] = {}
        for mod, (path, tree) in self.trees.items():
            package = mod if path.name == "__init__.py" else mod.rpartition(".")[0]
            for n in ast.walk(tree):
                if isinstance(n, ast.ClassDef):
                    self.classes[(mod, n.name)] = n.bases
                elif isinstance(n, ast.ImportFrom) and n.level:
                    base = package.split(".") if package else []
                    base = base[: len(base) - (n.level - 1)] if n.level > 1 else base
                    target = ".".join([*base, *(n.module.split(".") if n.module else [])])
                    for a in n.names:
                        self.imports[(mod, a.asname or a.name)] = (target, a.name)

    def resolve(self, mod: str, name: str) -> Name:
        """Where a name used in a module is defined: a module's own name for a module."""
        seen: set[Name] = set()
        at = (mod, name)
        while at in self.imports and at not in seen:
            seen.add(at)
            target, attr = self.imports[at]
            sub = f"{target}.{attr}" if target else attr
            if sub in self.trees and (target, attr) not in self.classes:
                return (sub, "")
            at = (target, attr)
        return at

    def named(self, mod: str, e: ast.expr) -> Name | None:
        if isinstance(e, ast.Name):
            return self.resolve(mod, e.id)
        if isinstance(e, ast.Attribute) and isinstance(e.value, ast.Name):
            owner, name = self.resolve(mod, e.value.id)
            if not name and owner in self.trees:
                return self.resolve(owner, e.attr)
        return None

    def said(self) -> set[Name]:
        """Every class that is a ``Said``."""
        said: set[Name] = {SAID}
        grew = True
        while grew:
            grew = False
            for (mod, cls), bases in self.classes.items():
                if (mod, cls) not in said and any(self.named(mod, b) in said for b in bases):
                    said.add((mod, cls))
                    grew = True
        return said


def main() -> None:
    found: dict[str, Any] = {**strings(default_registry()), **messages()}
    for key, many in plurals().items():
        found[key] = {"plural": many, "used": found[key]}
    json.dump(dict(sorted(found.items())), sys.stdout, ensure_ascii=False, indent="\t")
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
