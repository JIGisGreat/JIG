"""Registering node classes, each validated first, and the registry of the built-in packs."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from types import ModuleType
from typing import NoReturn

from .. import curves
from ..node import MISSING, Input, NodeSpec, Output, TypeFrom, spec_of
from ..suggest import BY, SOURCES
from ..types import MODEL_KINDS, resolve
from .base import RegistryError
from .descriptors import Descriptors

# Number subtypes drawn as a slider over their bounds, as Blender's FACTOR and PERCENTAGE
# (docs/graph/nodes/input-widgets.md#factors).
SLIDERS = ("factor", "percentage", "pixel")


class Registry(Descriptors):
    """Node types and socket types, validated as they're registered, with their descriptors."""

    # ── Registration ─────────────────────────────────────────────────────────

    def register(self, cls: type) -> NodeSpec:
        spec = spec_of(cls)
        if spec is None:
            raise RegistryError(f"{cls.__qualname__} is not decorated with @node")
        if spec.id in self.nodes:
            raise RegistryError(f"duplicate node id {spec.id!r}")
        self._validate(spec)
        self.nodes[spec.id] = spec
        return spec

    def register_module(self, module: ModuleType) -> None:
        """Register every @node class defined in ``module``, in definition order."""
        for obj in list(vars(module).values()):
            if (
                inspect.isclass(obj)
                and obj.__module__ == module.__name__
                and spec_of(obj) is not None
            ):
                self.register(obj)

    # ── Validation ───────────────────────────────────────────────────────────

    def _validate(self, spec: NodeSpec) -> None:
        def fail(msg: str) -> NoReturn:
            raise RegistryError(f"node {spec.id!r}: {msg}")

        if spec.kind in ("node", "preview") and not callable(getattr(spec.cls, "run", None)):
            fail("missing run() method")
        lazy = any(i.lazy for i in spec.inputs) or any(lst.lazy for lst in spec.items)
        if lazy and not callable(getattr(spec.cls, "needs", None)):
            fail("has lazy inputs but no needs() method")
        dependent = any(o.field == "dependent" for o in spec.outputs)
        if dependent and not any(i.field and not i.field_on for i in spec.inputs):
            fail("an output that's a field when one comes in needs an input that takes one")

        value_ids = (
            [p.id for p in spec.properties]
            + [i.id for i in spec.inputs]
            + [i.id for i in spec.items]
        )
        if len(set(value_ids)) != len(value_ids):
            fail("property, input and item list ids must be unique")
        zone = spec.kind in ("zone_input", "zone_output")
        if spec.items and spec.kind != "node" and not zone:
            fail("only ordinary nodes and zones can have item lists")
        if zone != (spec.pair is not None):
            fail("a zone node names its other node's type in pair, and only a zone node does")
        if (spec.kind == "zone_input") != (spec.zone is not None):
            fail("a zone Input names its zone in zone, and only a zone Input does")
        for items in spec.items:
            if (items.carries or items.gathers or items.paired) and not zone:
                fail(f"item list {items.id!r} is a zone's, so it's only on a zone node")
            if items.paired and spec.kind != "zone_input":
                fail(f"item list {items.id!r} is kept on the zone's Output, so it's on an Input")
            if items.carries and items.gathers or (items.carries or items.gathers) and items.output:
                fail(f"item list {items.id!r} carries, gathers or is outputs: only one")
            if items.type_from is not None:
                # Every item has the property's type, so its options are the types allowed.
                prop = next((p for p in spec.properties if p.id == items.type_from), None)
                if prop is None or any(o["value"] not in self.types for o in prop.options):
                    fail(
                        f"item list {items.id!r} takes its type from {items.type_from!r}, "
                        "which must be a property whose options are socket types"
                    )
                items.types = [o["value"] for o in prop.options]
                items.default_type = prop.default
            if items.output and items.lazy:
                fail(f"item list {items.id!r} is outputs, so it can't be lazy")
            if items.output and (items.numbered or items.fields or items.follows or items.menu):
                fail(f"item list {items.id!r} is outputs, so its items are named and typed by hand")
            if items.numbered and (items.fields or items.follows):
                fail(f"item list {items.id!r} is numbered, so it can't have fields or follow text")
            if items.menu is not None:
                # The items' names are the menu's options
                # (docs/graph/nodes/item-lists.md#items-as-a-menu).
                menu = next((i for i in spec.inputs if i.id == items.menu), None)
                if (
                    menu is None
                    or isinstance(menu.type, TypeFrom)
                    or resolve(menu.type, self.types).id != "enum"
                    or menu.options
                    or menu.default is not MISSING
                ):
                    fail(
                        f"item list {items.id!r} is the options of {items.menu!r}, which must "
                        "be an enum input with no options or default of its own"
                    )
                if items.numbered or items.fields or items.follows:
                    fail(f"item list {items.id!r} is a menu, so it's named by hand")
            if not isinstance(items.start, int) and (items.numbered or items.fields):
                fail(f"item list {items.id!r} can't start with named items")
            try:
                allowed = [resolve(t, self.types).id for t in items.types]
                default = resolve(items.default_type, self.types).id
            except TypeError as e:
                fail(f"item list {items.id!r}: {e}")
            if default not in allowed:
                fail(f"item list {items.id!r} default type {default!r} is not allowed")
            if items.follows is not None:
                text = next((i for i in spec.inputs if i.id == items.follows), None)
                if (
                    text is None
                    or isinstance(text.type, TypeFrom)
                    or resolve(text.type, self.types).id != "string"
                ):
                    fail(f"item list {items.id!r} follows {items.follows!r}, not a text input")
            for f in items.fields:
                if not f._id or isinstance(f.type, TypeFrom) or f.multi or f.folder:
                    fail(f"field {f.id!r} of {items.id!r} needs an id and a type of its own")
                try:
                    resolve(f.type, self.types)
                except TypeError as e:
                    fail(f"field {f.id!r}: {e}")
                self._validate_input(spec, f, fail)
        field_ids = [f.id for lst in spec.items for f in lst.fields]
        if len(set(field_ids)) != len(field_ids) or set(field_ids) & set(value_ids):
            fail("field ids must be unique, and not those of inputs or item lists")
        output_ids = [o.id for o in spec.outputs] + [i.id for i in spec.items if i.output]
        if len(set(output_ids)) != len(output_ids):
            fail("output and output item list ids must be unique")

        props = {p.id: p for p in spec.properties}
        for p in spec.properties:
            if p.default not in {o["value"] for o in p.options}:
                fail(f"property {p.id!r} default {p.default!r} is not one of its options")

        for sock in [*spec.inputs, *spec.outputs]:
            if isinstance(sock.type, TypeFrom):
                prop = props.get(sock.type.property)
                if prop is None:
                    fail(f"socket {sock.id!r} takes its type from unknown property")
                bad = [o["value"] for o in prop.options if o["value"] not in self.types]
                if bad:
                    fail(
                        f"property {prop.id!r} drives a socket type but has non-type options {bad}"
                    )
            else:
                try:
                    resolve(sock.type, self.types)
                except TypeError as e:
                    fail(f"socket {sock.id!r}: {e}")

        for inp in spec.inputs:
            self._validate_input(spec, inp, fail)
        for out in spec.outputs:
            self._validate_usage(spec, out, fail)
        self._validate_panels(spec, fail)

    def _validate_panels(self, spec: NodeSpec, fail: Callable[[str], NoReturn]) -> None:
        """Panels (docs/graph/nodes/menus-and-panels.md#panels): each named by its inputs, and its
        toggle one of them that's an on or off or a number."""
        ids = [p.id for p in spec.panels]
        if len(set(ids)) != len(ids) or not all(ids):
            fail("panel ids must be unique and not empty")
        for f in (f for lst in spec.items for f in lst.fields):
            if f.panel is not None:
                fail(f"field {f.id!r} can't be in a panel")
        for inp in spec.inputs:
            if inp.panel is not None and inp.panel not in ids:
                fail(f"input {inp.id!r} is in panel {inp.panel!r}, which the node doesn't have")
        for lst in spec.items:
            if lst.panel is not None and (lst.output or lst.paired):
                fail(f"list {lst.id!r} can't be in a panel: only a node's own input lists can")
            if lst.panel is not None and lst.panel not in ids:
                fail(f"list {lst.id!r} is in panel {lst.panel!r}, which the node doesn't have")
        for p in spec.panels:
            inside = [i for i in spec.inputs if i.panel == p.id]
            if not inside and not any(lst.panel == p.id for lst in spec.items):
                fail(f"panel {p.id!r} has no inputs")
            if p.toggle is None:
                continue
            toggle = next((i for i in inside if i.id == p.toggle), None)
            if (
                toggle is None
                or toggle.multi
                or isinstance(toggle.type, TypeFrom)
                or resolve(toggle.type, self.types).id not in ("bool", "float", "int")
            ):
                fail(
                    f"panel {p.id!r}'s toggle {p.toggle!r} must be a Boolean, Float or Integer "
                    "input in it"
                )

    def _validate_usage(
        self, spec: NodeSpec, sock: Input | Output, fail: Callable[[str], NoReturn]
    ) -> None:
        menus = [*spec.properties, *(i for i in spec.inputs if i.options and i is not sock)]
        for how, by in (("used", sock.usage_by_menu), ("named", sock.names_by_menu)):
            if by is None:
                continue
            menu_id, values = by
            menu = next((m for m in menus if m.id == menu_id), None)
            if menu is None or not menu.options:
                fail(
                    f"{sock.id!r} is {how} by {menu_id!r}, "
                    "which must be an enum input or a property"
                )
            known = {o["value"] for o in menu.options}
            if not values or any(v not in known for v in values):
                fail(f"{sock.id!r} is {how} by values {list(values)} that {menu_id!r} doesn't have")

    def _validate_offered(
        self, spec: NodeSpec, inp: Input, fail: Callable[[str], NoReturn]
    ) -> None:
        """Options offered by a menu's value: its own options, by another menu's values."""
        assert inp.options_by_menu is not None
        menu_id, offered = inp.options_by_menu
        menus = [*spec.properties, *(i for i in spec.inputs if i.options and i is not inp)]
        menu = next((m for m in menus if m.id == menu_id), None)
        if not inp.options or menu is None or not menu.options:
            fail(f"{inp.id!r} offers options by {menu_id!r}, both must be menus")
        known = {o["value"] for o in menu.options}
        mine = {o["value"] for o in inp.options}
        for value, options in offered.items():
            if value not in known or not options or any(o not in mine for o in options):
                fail(f"{inp.id!r} offers {options} for {value!r}, which its menus don't have")

    def _validate_kind_menu(
        self, spec: NodeSpec, inp: Input, fail: Callable[[str], NoReturn]
    ) -> None:
        """A model input's kind from a menu: an enum input of the node offering model kinds."""
        menu = next((i for i in spec.inputs if i.id == inp.subtype_by_menu), None)
        if isinstance(inp.type, TypeFrom) or resolve(inp.type, self.types).id != "model":
            fail(f"input {inp.id!r} takes its kind from a menu, so it must be a model input")
        if menu is None or not menu.options:
            fail(f"input {inp.id!r} takes its kind from {inp.subtype_by_menu!r}, an enum input")
        if any(o["value"] not in ("", *MODEL_KINDS) for o in menu.options):
            fail(f"input {inp.id!r}'s menu {menu.id!r} offers values that aren't model kinds")

    def _validate_input(self, spec: NodeSpec, inp: Input, fail: Callable[[str], NoReturn]) -> None:
        if inp.suggest is not None and inp.suggest not in SOURCES:
            fail(f"input {inp.id!r} suggests from unknown source {inp.suggest!r}")
        if inp.suggest_by is not None and (
            inp.suggest not in BY or not any(i.id == inp.suggest_by for i in spec.inputs)
        ):
            fail(
                f"input {inp.id!r}'s suggest_by must name another input, for a source that "
                "takes one"
            )
        if inp.min is not None and inp.max is not None and inp.min > inp.max:
            fail(f"input {inp.id!r} has min > max")
        if inp.folder is not None:
            folder = next((i for i in spec.inputs if i.id == inp.folder), None)
            if inp.subtype != "file_path" or folder is None or folder.subtype != "dir_path":
                fail(f"input {inp.id!r}'s folder must be a dir_path input of the node")
        if inp.picture is not None and inp.subtype != "file_path":
            fail(f"input {inp.id!r} takes a picture, so it must be a file_path")
        self._validate_usage(spec, inp, fail)
        if inp.options_by_menu is not None:
            self._validate_offered(spec, inp, fail)
        if inp.subtype_by_menu is not None:
            self._validate_kind_menu(spec, inp, fail)
        if inp.connections is not None:
            types = [i.type for i in spec.inputs if not isinstance(i.type, TypeFrom)]
            if not inp.connections or all(resolve(t, self.types).id != "model" for t in types):
                fail(f"input {inp.id!r} names connections, so the node needs a model input")
        if isinstance(inp.type, TypeFrom):
            # A number fits every type a property gives: it fills a vector, as Blender's float
            # to vector does (docs/graph/nodes/writing-nodes.md#socket-types-driven-by-a-property).
            d = inp.default
            if d is not MISSING and (isinstance(d, bool) or not isinstance(d, int | float)):
                fail(f"input {inp.id!r} takes its type from a property, so its default is a number")
            return
        t = resolve(inp.type, self.types)
        if inp.subtype in SLIDERS:
            if t.widget != "number":
                fail(f"input {inp.id!r} is a {inp.subtype}, which only a number input can be")
            if (inp.soft_min if inp.soft_min is not None else inp.min) is None or (
                inp.soft_max if inp.soft_max is not None else inp.max
            ) is None:
                fail(f"input {inp.id!r} is a {inp.subtype}, so it needs a lower and an upper bound")
        elif inp.subtype in MODEL_KINDS:
            if t.id != "model":
                fail(f"input {inp.id!r} offers {inp.subtype} models, which only a model input can")
        elif inp.subtype in curves.CHANNELS:
            if t.id != "curve":
                fail(f"input {inp.id!r} has {inp.subtype} curves, which only a curve input can")
        elif inp.subtype is not None and t.id != "string":
            fail(f"input {inp.id!r} is a {inp.subtype}, which only a text input can be")
        if t.id == "enum":
            if any(lst.menu == inp.id for lst in spec.items):
                return
            if not inp.options:
                fail(f"enum input {inp.id!r} needs options")
            values = {o["value"] for o in inp.options}
            if inp.default is not MISSING and inp.default not in values:
                fail(f"input {inp.id!r} default {inp.default!r} is not one of its options")
        elif inp.default is not MISSING and inp.default is not None:
            ok = isinstance(inp.default, t.python) if t.python else True
            if bool not in t.python and isinstance(inp.default, bool):
                ok = False
            if not ok:
                fail(f"input {inp.id!r} default {inp.default!r} does not match type {t.id!r}")


def default_registry() -> Registry:
    """A registry with all built-in node packs loaded."""
    from ..nodes import BUILTIN_MODULES
    from ..nodes.menu import MENU, PLACES

    reg = Registry()
    reg.menu = list(MENU)
    reg.places = dict(PLACES)
    for module in BUILTIN_MODULES:
        reg.register_module(module)
    return reg
