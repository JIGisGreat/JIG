"""A material as a MaterialX document (docs/nodes/materials.md#the-material-value): Surface
Material's shader value, a graph of nodes by id, written as MaterialX 1.39's XML, each node an
element, each input given a constant its `value` and a link its `nodename`; and a document read,
from what this writes or a `.mtlx` file, checked against the libraries' definitions. A value is
walked with a stack, so a material of any depth is written without recursion."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cache
from typing import Any

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from ..images import PREFIX
from ..messages import Said
from . import values as mx
from .definitions import NodeDef, node_defs
from .value_graph import is_link

# The version written, MaterialX's own for its 1.39 releases.
WRITTEN_VERSION = "1.39"
# Colours are linear Rec. 709, as JIG makes them (`values.constant`); an image of colour is
# sRGB, as Blender's Image Texture takes one, one of data as it is.
COLOURSPACE = "lin_rec709"
IMAGE_COLOURSPACE = "srgb_texture"
# What isn't a node in a document, or a nodegraph.
NOT_NODES = frozenset(
    {"input", "output", "nodedef", "nodegraph", "token", "typedef", "implementation", "look"}
    | {"materialassign", "collection", "geominfo", "propertyset", "variantset", "backdrop"}
    | {"unit", "unittypedef", "attributedef", "targetdef", "member", "comment"}
)
# Reading: no entities expanded, nothing fetched, blank text dropped so the same document is
# written the same.
PARSER = etree.XMLParser(
    resolve_entities=False, no_network=True, load_dtd=False, remove_blank_text=True
)


class NotMaterial(Said, ValueError):
    """A value or document that isn't a material MaterialX's definitions describe, and why."""


@dataclass
class Summary:
    """What a material is, for its value (`store.value`): the node type of its surface shader
    (`material.open_pbr_surface`), how many nodes make it, and the images it names."""

    surface: str = ""
    nodes: int = 0
    images: list[str] = field(default_factory=list[str])


def _nodedef(name: Any) -> NodeDef:
    found = node_defs().get(name) if isinstance(name, str) else None
    if found is None:
        raise NotMaterial("{nodedef} isn't one of MaterialX's definitions", nodedef=str(name))
    return found


def _output_type(d: NodeDef, output: Any) -> str:
    for p in d.outputs:
        if p.name == output:
            return p.type
    raise NotMaterial("{nodedef} has no output {output}", nodedef=d.name, output=str(output))


def _ordered(root: Any) -> list[tuple[str, dict[str, Any]]]:
    """Each node of a material's shader value once, by its id, after those it links to, by a
    stack; NotMaterial for a value that isn't a graph of nodes."""
    if not mx.is_shader_value(root) or not isinstance(root["nodes"], dict):
        raise NotMaterial("A material is a Surface Material's output")
    nodes: dict[str, Any] = root["nodes"]
    order: list[tuple[str, dict[str, Any]]] = []
    done: set[str] = set()
    stack: list[tuple[str, bool]] = [(str(root["nodename"]), False)]
    while stack:
        nid, ready = stack.pop()
        if nid in done:
            continue
        node = nodes.get(nid)
        if not isinstance(node, dict) or not isinstance(node.get("inputs"), dict):
            raise NotMaterial("A shader value's inputs are an object")
        if ready:
            done.add(nid)
            order.append((nid, node))
            continue
        stack.append((nid, True))
        for given in reversed(list(node["inputs"].values())):
            if is_link(given) and given["nodename"] not in done:
                stack.append((str(given["nodename"]), False))
    return order


def filenames(root: Any) -> list[tuple[dict[str, Any], str]]:
    """Each image's File in a material's shader value: the inputs holding one, and its name."""
    found: list[tuple[dict[str, Any], str]] = []
    for _, node in _ordered(root):
        d = node_defs().get(str(node.get("nodedef")))
        if d is None:  # JIG's own, a field's, which `written` refuses
            continue
        ports = {p.name: p for p in d.inputs}
        for name, given in node["inputs"].items():
            if name in ports and ports[name].type == "filename" and isinstance(given, str):
                found.append((node["inputs"], name))
    return found


def written(root: Any) -> bytes:
    """Surface Material's shader value as a MaterialX document, each node named by its kind and
    place (`open_pbr_surface1`); NotMaterial if it isn't a material or names what MaterialX's
    definitions don't have."""
    order = _ordered(root)
    d = _nodedef(order[-1][1].get("nodedef"))
    if not any(p.type == "material" for p in d.outputs):
        raise NotMaterial("A material is a Surface Material's output")
    doc = etree.Element("materialx", version=WRITTEN_VERSION, colorspace=COLOURSPACE)
    nodes: dict[str, dict[str, Any]] = root["nodes"]
    names: dict[str, str] = {}
    counts: dict[str, int] = {}
    for nid, node in order:
        d = _nodedef(node.get("nodedef"))
        counts[d.node] = counts.get(d.node, 0) + 1
        name = names[nid] = f"{d.node}{counts[d.node]}"
        kind = d.outputs[0].type if len(d.outputs) == 1 else "multioutput"
        el = etree.SubElement(doc, d.node, name=name, type=kind, nodedef=d.name)
        ports = {p.name: p for p in d.inputs}
        for port, given in node["inputs"].items():
            p = ports.get(port)
            if p is None:
                raise NotMaterial("{nodedef} has no input {input}", nodedef=d.name, input=port)
            inp = etree.SubElement(el, "input", name=port, type=p.type)
            if is_link(given):
                up = _nodedef(nodes[given["nodename"]].get("nodedef"))
                out = given.get("output", "out")
                if (t := _output_type(up, out)) != p.type:
                    raise NotMaterial(
                        "{input} of {nodedef} takes a {type}, not a {given}",
                        input=port, nodedef=d.name, type=p.type, given=t,
                    )  # fmt: skip
                inp.set("nodename", names[given["nodename"]])
                if len(up.outputs) > 1:
                    inp.set("output", str(out))
            else:
                inp.set("value", mx.written(given, p.type))
                if p.type == "filename" and d.outputs[0].type.startswith("color"):
                    inp.set("colorspace", IMAGE_COLOURSPACE)
    return text_of(doc)


def text_of(doc: Any) -> bytes:
    return etree.tostring(doc, xml_declaration=True, encoding="UTF-8", pretty_print=True)


def parsed(data: bytes, name: str = "The material") -> Any:
    """A document's root, checked (`check`); NotMaterial if it isn't one."""
    try:
        doc = etree.fromstring(data, PARSER)
    except etree.XMLSyntaxError as e:
        raise NotMaterial("{name} isn't MaterialX: {error}", name=name, error=str(e)) from e
    check(doc, name)
    return doc


def nodes_of(doc: Any) -> list[Any]:
    """A document's nodes, its own and its nodegraphs'."""
    found: list[Any] = []
    for el in doc:
        if not isinstance(el.tag, str) or el.tag in NOT_NODES:
            if el.tag == "nodegraph":
                found += [n for n in el if isinstance(n.tag, str) and n.tag not in NOT_NODES]
            continue
        found.append(el)
    return found


@cache
def _inputs() -> dict[str, set[str]]:
    """Each node kind the libraries define, and the inputs its definitions give it."""
    found: dict[str, set[str]] = {}
    for d in node_defs().values():
        found.setdefault(d.node, set()).update(p.name for p in d.inputs)
    return found


def check(doc: Any, name: str = "The material") -> None:
    """A document of MaterialX's nodes, as its libraries define them, with a material: each
    node's kind one they define (or the document does), and each input one of its definitions
    has. Includes of other files aren't read."""
    if doc.tag != "materialx":
        raise NotMaterial("{name} isn't MaterialX: it has no <materialx>", name=name)
    if any(isinstance(el.tag, str) and el.tag.endswith("include") for el in doc.iter()):
        raise NotMaterial("{name} includes another file, which isn't read", name=name)
    own = {str(d.get("node")): d for d in doc.iter("nodedef")}
    inputs = {k: set(v) for k, v in _inputs().items()} if own else _inputs()
    for d in own.values():
        inputs.setdefault(str(d.get("node")), set()).update(
            str(i.get("name")) for i in d.iter("input")
        )
    materials = 0
    for el in nodes_of(doc):
        if el.tag not in inputs:
            raise NotMaterial(
                "{name} has a {node} node, which MaterialX {version}'s libraries don't define",
                name=name, node=el.tag, version=WRITTEN_VERSION,
            )  # fmt: skip
        for i in el.iter("input"):
            if i.get("name") not in inputs[el.tag]:
                raise NotMaterial(
                    "{name}'s {node} has no input {input}",
                    name=name, node=el.tag, input=str(i.get("name")),
                )  # fmt: skip
        materials += el.get("type") == "material"
    if not materials:
        raise NotMaterial("{name} has no material in it", name=name)


def file_inputs(doc: Any) -> list[Any]:
    """Each image's File given a value: the inputs of type `filename`, in its nodes and its
    nodegraphs' interfaces."""
    return [i for i in doc.iter("input") if i.get("type") == "filename" and i.get("value")]


def summary(doc: Any) -> Summary:
    """What a document is: its first material's surface shader's kind, how many nodes make it
    (the material's own and its nodegraphs', the material not counted), and its images."""
    nodes = nodes_of(doc)
    by_name = {str(n.get("name")): n for n in doc if isinstance(n.tag, str)}
    surface = ""
    material = next((n for n in nodes if n.get("type") == "material"), None)
    if material is not None:
        for i in material.iter("input"):
            if i.get("type") != "surfaceshader":
                continue
            up = by_name.get(str(i.get("nodename")))
            if up is None and i.get("nodegraph") in by_name:
                graph = by_name[str(i.get("nodegraph"))]
                outs = [o for o in graph.iter("output") if o.get("name") == i.get("output")]
                inner = {str(n.get("name")): n for n in graph}
                up = inner.get(str(outs[0].get("nodename"))) if outs else None
            if up is not None:
                surface = f"material.{up.tag}"
                break
    images = sorted({str(i.get("value")) for i in file_inputs(doc)})
    count = sum(1 for n in nodes if n.get("type") != "material")
    return Summary(surface, count, [i for i in images if i.startswith(PREFIX)])
