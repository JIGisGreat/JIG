"""MaterialX's definitions made JIG's nodes (docs/nodes/materials.md#the-nodes): each node one node
type, `material.<node>`, its definitions for each set of types one node with a Type property, as
Blender's Mix has, an input of a type only some of them have hidden for the rest. Its inputs take
a constant from their widget or a linked value, or a shader value, as their MaterialX type is
(`values.py`); a uniform one, which MaterialX doesn't let a node feed, takes only a constant, a
menu where it offers values. Its outputs are shader values, the node and what it was given."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache
from typing import Any

from ..fields.value import retyped
from ..node import MISSING, Input, Node, Output, Property, node
from ..types import BUILTIN_TYPES
from . import merged
from . import values as mx
from .definitions import NodeDef, Port, descriptions, node_defs
from .names import DESCRIBED, LABEL_CONTEXTS, NODES, TYPES, canadian, named
from .panels import panels

# What's made a node: stdlib's nodes but its organizing Dot (JIG has reroutes), its volume
# material (no volume shader is) and Ramp's own helper; and the surfaces, their helpers left to
# their graphs.
LIBRARIES = {
    "stdlib/stdlib_defs.mtlx": None,
    "bxdf/open_pbr_surface.mtlx": {"open_pbr_surface"},
    "bxdf/standard_surface.mtlx": {"standard_surface"},
    "bxdf/gltf_pbr.mtlx": None,
}
LEFT_OUT = {"dot", "volumematerial", "ramp_gradient"}
# The node whose output is a material, kept as a MaterialX document.
MATERIAL = "surfacematerial"
# Inputs of shaders no node made gives, left off the nodes that take them.
SHADERS = {"displacementshader", "volumeshader", "lightshader", "BSDF", "EDF", "VDF"}
# Each MaterialX node group's place in the Material menu, and its nodes' category, which gives
# their header's colour as Blender's shader nodes have theirs.
MENUS = {
    "pbr": "Surface",
    "material": "Surface",
    "shader": "Surface",
    "texture2d": "Texture",
    "texture3d": "Texture",
    "procedural": "Procedural",
    "procedural2d": "Procedural",
    "procedural3d": "Procedural",
    "geometric": "Geometric",
    "application": "Geometric",
    "math": "Math",
    "adjustment": "Adjustment",
    "compositing": "Compositing",
    "channel": "Channel",
    "conditional": "Conditional",
    "convolution2d": "Convolution",
}
CATEGORIES = {"Surface": "Shader", "Texture": "Texture", "Procedural": "Texture"}
# The menus whose nodes start on a colour.
COLOURED = ("Texture", "Procedural", "Compositing", "Adjustment")
# The order of a Type property's options, by the type each gives.
ORDER = ["float", "integer", "boolean", "color3", "color4", "vector2", "vector3", "vector4"]
TYPE = "data_type"
TYPES_BY_ID = {t.id: t for t in BUILTIN_TYPES}


@dataclass
class Made:
    """A node to make: MaterialX's node, its definitions in Type's order, and the default's."""

    node: str
    variants: list[NodeDef]
    default: str = ""
    # A node of its own made of some of a node's Types (Mix Shader, of Mix's Shader).
    own: str = ""

    @property
    def id(self) -> str:
        return f"material.{self.own or self.node}"

    @property
    def menu(self) -> str:
        return "Surface" if self.own else MENUS.get(self.variants[0].group, "Math")

    @property
    def label(self) -> str:
        return NODES.get(self.own or self.node) or named(self.own or self.node)

    @property
    def legacy(self) -> bool:
        return not self.own and merged.legacy(self.node)


def _fits(d: NodeDef) -> bool:
    """Whether a definition has a socket for every port: no matrix, its outputs values."""
    ports = [p for p in d.inputs if p.type not in SHADERS]
    return all(p.type in mx.SOCKETS for p in ports) and all(p.type in mx.OUTPUTS for p in d.outputs)


def _rank(d: NodeDef) -> tuple[int, int]:
    out = d.outputs[0].type
    plain = all(
        p.type in (out, "float", "integer", "boolean", "filename", "string") for p in d.inputs
    )
    return (ORDER.index(out) if out in ORDER else len(ORDER), 0 if plain else 1)


def made() -> list[Made]:
    """The nodes to make, in the libraries' order, each one's definitions in Type's order, by the
    type each gives. The default is a colour's for textures, patterns, adjustments and compositing,
    else the first, as Blender's shader nodes start."""
    found: dict[str, Made] = {}
    for d in node_defs().values():
        only = LIBRARIES.get(d.library, set())
        if d.library not in LIBRARIES or (only is not None and d.node not in only):
            continue
        if d.node in LEFT_OUT or not _fits(d):
            continue
        found.setdefault(d.node, Made(d.node, [])).variants.append(d)
    for m in found.values():
        m.variants.sort(key=_rank)
        colour = MENUS.get(m.variants[0].group) in COLOURED
        first = next((v for v in m.variants if colour and v.outputs[0].type == "color3"), None)
        m.default = (first or m.variants[0]).variant
    # Blender's Mix Shader, as Mix itself is JIG's own (`merged.py`).
    shaders = [v for v in found["mix"].variants if v.outputs[0].type == "surfaceshader"]
    found["mix_shader"] = Made("mix", shaders, shaders[0].variant, own="mix_shader")
    return list(found.values())


@cache
def by_node() -> dict[str, Made]:
    """The nodes made, by MaterialX's name (`mix`; Mix Shader by `mix_shader`)."""
    return {m.own or m.node: m for m in made()}


def sockets(m: Made) -> tuple[dict[tuple[str, str], str], dict[tuple[str, str], str], dict]:
    """A node's socket ids by each port's name and type, its inputs' and its outputs', and
    its inputs by id: what a workflow saved with it names."""
    keys = {d.name: d.variant for d in m.variants}
    inputs, in_ids = _inputs(m, keys)
    _, out_ids = _outputs(m, keys)
    return in_ids, out_ids, {i.id: i for i in inputs}


def _variant_labels(m: Made) -> dict[str, str]:
    """Each definition's option on Type: the type it gives, and where two give the same, the
    types of the inputs that tell them apart in brackets, "Colour (Float)"."""
    labels: dict[str, str] = {}
    for d in m.variants:
        same = [v for v in m.variants if v.outputs[0].type == d.outputs[0].type]
        out = TYPES[d.outputs[0].type]
        if len(same) == 1:
            labels[d.variant] = out
            continue
        mine = {p.name: p.type for p in d.inputs}
        differ = [
            n
            for n, t in mine.items()
            if any({p.name: p.type for p in v.inputs}.get(n) != t for v in same)
        ]
        kinds = list(dict.fromkeys(TYPES.get(mine[n], mine[n]) for n in differ))
        labels[d.variant] = f"{out} ({', '.join(kinds)})" if kinds else out
    return labels


def _description(m: Made, port: str | None = None, doc: str | None = None) -> str:
    """A node's or port's description: MaterialX's specification's, its definition's own, JIG's
    where neither says (`names.DESCRIBED`), or what the specification says of a port of the
    same name on another node (the glTF images' `file`, from Image's)."""
    said = descriptions().get(m.node, {})
    text = said.get("ports", {}).get(port) if port else said.get("doc")
    ours = DESCRIBED.get(m.node, {})
    text = text or doc or ours.get(port or "")
    number = re.fullmatch(r"(\D+)(\d+)", port or "")
    if not text and number:
        text = ours.get(number.group(1) + "#", "").replace("#", number.group(2))
    if not text and port:
        text = next((d["ports"][port] for d in descriptions().values() if port in d["ports"]), None)
    return canadian(text or "")


def _bounds(p: Port, number: bool) -> dict[str, Any]:
    if not number:
        return {}

    def num(key: str) -> float | None:
        v = p.get(key)
        try:
            return float(v) if v is not None and "," not in v else None
        except ValueError:
            return None

    lo, hi = num("uimin"), num("uimax")
    out: dict[str, Any] = {"min": lo, "max": hi, "soft_min": num("uisoftmin")}
    out["soft_max"] = num("uisoftmax")
    if p.type == "float" and lo == 0 and hi == 1:
        out["subtype"] = "factor"
    return out


def _menu(p: Port) -> list[tuple[str, str]] | None:
    if not p.get("enum") or p.type not in ("string", "integer"):
        return None
    return [(o.strip(), named(o.strip())) for o in str(p.get("enum")).split(",")]


def _socket(p: Port) -> tuple[str, Any]:
    """An input's socket type and its default as its widget shows it."""
    menu = _menu(p)
    if menu is not None:
        values = [v for v, _ in menu]
        # The values its menu's options stand for, when it has them; otherwise the options'.
        raw = p.get("enumvalues")
        given = [v.strip() for v in str(raw).split(",")] if raw else values
        at = given.index(p.value.strip()) if p.value and p.value.strip() in given else 0
        return "enum", values[min(at, len(values) - 1)]
    t = mx.SOCKETS[p.type]
    if p.type == "surfaceshader":
        return t, {}  # nothing linked, nothing given, as MaterialX leaves it unconnected
    if p.type == "filename":
        return t, ""
    if p.value is None:  # none of its own: its type's, which gives nothing until it's changed
        return t, TYPES_BY_ID[t].default
    value = mx.parsed(p.value, p.type)
    if p.type in ("color3", "color4"):
        value = mx.shown(value, p.type)
    return t, value


def _inputs(m: Made, keys: dict[str, str]) -> tuple[list[Input], dict[tuple[str, str], str]]:
    """The node's inputs, one for each name and type its definitions have, and each port's
    socket id by (name, type)."""
    kinds: dict[str, list[str]] = {}
    users: dict[tuple[str, str], list[str]] = {}
    first: dict[tuple[str, str], Port] = {}
    for d in m.variants:
        for p in d.inputs:
            if p.type in SHADERS:
                continue
            kinds.setdefault(p.name, [])
            if p.type not in kinds[p.name]:
                kinds[p.name].append(p.type)
            users.setdefault((p.name, p.type), []).append(keys[d.name])
            first.setdefault((p.name, p.type), p)
    ids: dict[tuple[str, str], str] = {}
    inputs: list[Input] = []
    for (name, kind), p in first.items():
        sid = name if len(kinds[name]) == 1 else f"{name}_{kind}"
        ids[(name, kind)] = sid
        t, default = _socket(p)
        used = users[(name, kind)]
        extra: dict[str, Any] = _bounds(p, t in ("float", "int"))
        inputs.append(
            Input(
                t,
                id=sid,
                name=canadian(p.get("uiname") or named(name)),
                description=_description(m, name, p.get("doc")) or None,
                default=default,
                options=_menu(p),
                hide_value=p.get("defaultgeomprop") is not None,
                usage_by_menu=(TYPE, used) if len(used) < len(m.variants) else None,
                field=_takes_field(p),
                **{k: v for k, v in extra.items() if v is not None},
            )
        )
    return inputs, ids


def _outputs(m: Made, keys: dict[str, str]) -> tuple[list[Output], dict[tuple[str, str], str]]:
    kinds: dict[str, list[str]] = {}
    users: dict[tuple[str, str], list[str]] = {}
    for d in m.variants:
        for p in d.outputs:
            kinds.setdefault(p.name, [])
            if p.type not in kinds[p.name]:
                kinds[p.name].append(p.type)
            users.setdefault((p.name, p.type), []).append(keys[d.name])
    ids: dict[tuple[str, str], str] = {}
    outputs: list[Output] = []
    for (name, kind), used in users.items():
        sid = name if len(kinds[name]) == 1 else f"{name}_{kind}"
        ids[(name, kind)] = sid
        label = TYPES[kind] if name == "out" else named(name)
        outputs.append(
            Output(
                mx.SOCKETS[kind],
                id=sid,
                name=label,
                description=_description(m, name) or None,
                usage_by_menu=(TYPE, used) if len(used) < len(m.variants) else None,
                field="source" if kind in mx.VALUES else None,
            )
        )
    return outputs, ids


def _takes_field(p: Port) -> bool:
    """Whether an input takes a field (docs/graph/fields.md#fields-into-materials): every value
    input but a uniform one, which MaterialX doesn't let a node feed."""
    return p.type in mx.VALUES and p.get("uniform") != "true"


def _given(p: Port, value: Any, inp: Input) -> Any:
    """What a port is given in the shader value, or MISSING for its default: a shader value as it
    is, a constant as its type's, a menu's option as the value MaterialX gives it."""
    if mx.is_shader_value(value):
        return retyped(value, p.type) if p.type in mx.VALUES else value
    if p.type == "surfaceshader":
        return MISSING
    if inp.options:
        if value == inp.default:
            return MISSING
        names = [o["value"] for o in inp.options]
        given = [v.strip() for v in (p.get("enumvalues") or "").split(",") if v.strip()]
        at = names.index(value) if value in names else 0
        return mx.parsed(given[at], p.type) if given else value
    if value is None or value == inp.default or inp.hide_value:
        return MISSING
    if p.type == "filename":
        return value or MISSING
    if inp.default is MISSING and p.type == "string" and value == "":
        return MISSING
    return mx.constant(value, p.type)


def _node_class(m: Made, module: str) -> type:
    keys = {d.name: d.variant for d in m.variants}
    labels = _variant_labels(m)
    inputs, in_ids = _inputs(m, keys)
    outputs, out_ids = _outputs(m, keys)
    by_id = {i.id: i for i in inputs}
    variants = {d.variant: d for d in m.variants}
    default = m.default

    def _ports(values: dict[str, Any]) -> tuple[NodeDef, dict[str, Any]]:
        d = variants.get(values.get(TYPE) or default, variants[default])
        given: dict[str, Any] = {}
        for p in d.inputs:
            if (sid := in_ids.get((p.name, p.type))) is None:
                continue
            if (v := _given(p, values.get(sid), by_id[sid])) is not MISSING:
                given[p.name] = v
        return d, given

    def _made(d: NodeDef, given: dict[str, Any]) -> dict[str, Any]:
        # The outputs of the other types aren't shown, and give nothing.
        made = {out_ids[(p.name, p.type)]: mx.node_value(d.name, given, p.name) for p in d.outputs}
        return dict.fromkeys(out_ids.values()) | made

    def run(self: Node, **values: Any) -> dict[str, Any]:
        return _made(*_ports(values))

    files = {p.name for d in m.variants for p in d.inputs if p.type == "filename"}

    async def kept(self: Node, **values: Any) -> dict[str, Any]:
        d, given = _ports(values)
        if m.node == MATERIAL:  # kept in the cache as its document (docs/nodes/materials.md)
            ops, cause = self.ctx.ops, self.ctx.cause
            out = _made(d, given)
            return {k: await ops.keep_material(v, cause=cause) for k, v in out.items()}
        # Its picture read in first, so what's worked out from it follows the file.
        for name in (n for n in files if isinstance(given.get(n), str)):
            given[name] = await self.ctx.ops.image_reference(given[name], cause=self.ctx.cause)
        return _made(d, given)

    made_run = kept if m.node == MATERIAL or files else run
    attrs: dict[str, Any] = {"__module__": module, "__doc__": _node_doc(m), "run": made_run}
    if len(m.variants) > 1:
        attrs[TYPE] = Property(
            options=[(d.variant, labels[d.variant]) for d in m.variants],
            default=default,
            id=TYPE,
            name="Type",
            description="The type of value it works on",
        )
    for i, sock in enumerate([*inputs, *outputs]):
        attrs[f"s{i}"] = sock
    name = "".join(w.capitalize() for w in (m.own or m.node).split("_")) or "MaterialXNode"
    cls = type(name, (Node,), attrs)
    return node(
        m.id,
        label=m.label,
        category=CATEGORIES.get(m.menu, "Material"),
        search=(m.node,),
        legacy=m.legacy,
        cache=not files,
        panels=panels(m.variants, inputs, in_ids),
        label_context=LABEL_CONTEXTS.get(m.own or m.node),
    )(cls)


def _node_doc(m: Made) -> str:
    return _description(m, doc=m.variants[0].attrs.get("doc")) or (f"MaterialX's {m.node} node.")


def classes(module: str) -> list[type]:
    """A node class for each node made, given `module`'s name, to be registered from there."""
    return [_node_class(m, module) for m in made()]
