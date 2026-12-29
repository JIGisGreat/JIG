"""Filling a layout as it's rendered (docs/editors/layout-editor/running-and-rendering.md#filling):
its parameters' values, given and for each item of a mail merge, and its data sources run with them,
as the Layout Editor runs those that run when it's shown, so the print page draws what they gave.
Render Layout's part (`rendering.py`)."""

from __future__ import annotations

import asyncio
from typing import Any

from .. import layouts
from ..bindings import Binding, control_is
from ..coercion import to_list
from ..layout_interface import Parameter
from ..sites import post_lists
from .base import Cause, Invalid, OperationsBase

# How many copies of its pages a mail merge makes at most.
MAX_ITEMS = 1000
# How many data sources of the widgets inside Widget and Repeat components a copy runs at most,
# and how many of those widgets it looks into: those past them are drawn without running theirs.
MOST_INNER_RUNS = 200
MOST_INNER = 2000
# A binding with nothing to give: the workflow's input takes its own default.
_NONE = object()
# What a value for a Web Template's parameter, around a site's page, is named by: this, the
# template's id, a `/` and the parameter's id (`template/<id>/<parameter>`). What spans pages is
# given to each template so (docs/library/sites/building-a-site.md#slots). One without the
# template's id, from before E140, is the innermost template's.
TEMPLATE = "template/"


def template_value(t: layouts.Layout, pid: str) -> str:
    """The name of a value given the template `t`'s parameter `pid`."""
    return f"{TEMPLATE}{t.id}/{pid}"


def _plain(text: str) -> str:
    """A name as parameters are matched by it: case, spaces, `_` and `-` aside."""
    return "".join(c for c in text.lower() if c not in " _-")


def _item_keys(item: dict[str, Any], params: list[Parameter]) -> dict[str, str]:
    """The field of an object that sets each parameter, by the parameter's id: one of its id, or
    its id or name matched; a parameter it has no field for isn't in it."""
    keys: dict[str, str] = {}
    for k in item:
        keys.setdefault(_plain(str(k)), k)
    out: dict[str, str] = {}
    for p in params:
        k = p.id if p.id in item else keys.get(_plain(p.id), keys.get(_plain(p.name)))
        if k is not None:
            out[p.id] = k
    return out


def _item_values(item: Any, params: list[Parameter]) -> dict[str, Any]:
    """What an item of a mail merge sets, by parameter id, as a Repeat's item does
    (src/lib/editors/layout/items.ts): an object's fields the parameters of their id or name, and
    anything else the first parameter."""
    if item is None:
        return {}
    if not isinstance(item, dict):
        return {params[0].id: item} if params else {}
    return {pid: item[k] for pid, k in _item_keys(item, params).items()}


def _listed(params: list[Parameter], values: dict[str, Any]) -> dict[str, Any]:
    """Values with those of List parameters made lists
    (docs/editors/layout-editor/interface-and-bindings.md#list-parameters): a post's field of text
    its lines, so a list given as text reaches a Repeat."""
    lists = {p.id for p in params if p.type == "list"}
    return {k: to_list(v) if k in lists and v is not None else v for k, v in values.items()}


def _split_template(
    values: Any, chain: list[layouts.Layout]
) -> tuple[Any, dict[str, dict[str, Any]]]:
    """Values given a layout, less those for the parameters of the Web Templates around it
    (`template/<id>/<parameter>`), and those by each template's key and parameter's id; one
    naming no template's id is the innermost's."""
    if not isinstance(values, dict):
        return values, {}
    own = {k: v for k, v in values.items() if not str(k).startswith(TEMPLATE)}
    theirs: dict[str, dict[str, Any]] = {}
    first = chain[0].key if chain else ""
    for k, v in values.items():
        rest = str(k)
        if not rest.startswith(TEMPLATE):
            continue
        tid, _, pid = rest[len(TEMPLATE) :].rpartition("/")
        key = f"{layouts.LAYOUT_PREFIX}{tid}" if tid else first
        if key:
            theirs.setdefault(key, {})[pid] = v
    return own, theirs


class FillOps(OperationsBase):
    def _render_values(self, w: layouts.Layout, values: Any) -> dict[str, Any]:
        """Parameters' values by id, given by id or name (as Repeat's items are matched: case,
        spaces, `_` and `-` aside)."""
        if values in (None, ""):
            return {}
        if not isinstance(values, dict):
            raise Invalid("Parameters is an object of the layout's parameters' values")
        by = {_plain(p.id): p.id for p in w.parameters}
        by |= {_plain(p.name): p.id for p in w.parameters}
        out: dict[str, Any] = {}
        for key, value in values.items():
            id = by.get(_plain(str(key)))
            if id is None:
                names = ", ".join(p.name for p in w.parameters) or "none"
                raise Invalid(
                    "{layout} has no parameter {name}: it has {list}",
                    layout=w.name,
                    name=repr(key),
                    list=names,
                )
            out[id] = value
        return out

    def _render_items(self, items: Any) -> list[Any]:
        """A mail merge's items; none given, the pages once."""
        if items is None or items == "":
            return [None]
        if not isinstance(items, list):
            raise Invalid("Items is a list, the pages drawn once for each")
        if not items:
            raise Invalid("Items is empty: there's nothing to render")
        if len(items) > MAX_ITEMS:
            raise Invalid(
                "Items has {n} items: a render makes {max} copies at most",
                n=len(items),
                max=MAX_ITEMS,
            )
        return items

    def _template_values(
        self, w: layouts.Layout, values: dict[str, Any], templates: list[layouts.Layout]
    ) -> dict[str, Any]:
        """What each template `w` is drawn with is given, by its key: its parameters' values,
        from the layout's parameters of the same name, given or else their defaults, as the layout
        itself is drawn with them (a Page's List set by hand,
        docs/editors/layout-editor/interface-and-bindings.md#list-parameters)."""
        named = {
            _plain(p.name): values.get(p.id, p.default)
            for p in w.parameters
            if p.id in values or p.default is not None
        }
        return {
            t.key: {p.id: named[_plain(p.name)] for p in t.parameters if _plain(p.name) in named}
            for t in templates
        }

    async def _filled(
        self,
        w: layouts.Layout,
        values: Any,
        items: Any,
        cause: Cause | None,
        chain: list[layouts.Layout] | None = None,
    ) -> list[dict[str, Any]]:
        """Each copy of a layout's pages the print page draws, one per item: its parameters'
        values, each Document Template's, and what its data sources and theirs gave. A site's
        page drawn in `chain`, the Web Templates around it, innermost first
        (docs/library/sites/building-a-site.md#templates-in-templates), has them in place of
        Document Templates, each given what `values` names `template/<its id>/<its parameter's id>`
        too."""
        values, listed = post_lists.split(values)
        values, spanned = _split_template(values, chain or [])
        given = self._render_values(w, values)
        # What each Posts list shows, by its layout's key and its path
        # (docs/library/sites/building-a-site.md#posts-lists).
        lists = {f"{layouts.LAYOUT_PREFIX}{lid}": got for lid, got in listed.items()}
        rows = self._render_items(items)
        templates = (
            list(chain)
            if chain
            else [
                t
                for t in (self.layouts.get(k) for k in w.templates())
                if t is not None and t.type == "page_template"
            ]
        )

        async def copy(item: Any) -> dict[str, Any]:
            own = _listed(w.parameters, {**given, **_item_values(item, w.parameters)})
            under = self._template_values(w, own, templates)
            for t in chain or []:
                under[t.key] = {**spanned.get(t.key, {}), **under[t.key]}
            under = {t.key: _listed(t.parameters, under.get(t.key, {})) for t in templates}
            ran = await asyncio.gather(
                self._run_shown(w, own, cause),
                *(self._run_shown(t, under.get(t.key, {}), cause) for t in templates),
            )
            inner = await asyncio.gather(
                self._run_inner(w, own, ran[0], cause),
                *(
                    self._run_inner(t, under.get(t.key, {}), r, cause)
                    for t, r in zip(templates, ran[1:], strict=True)
                ),
            )
            return {
                "values": own,
                "templates": under,
                "sources": ran[0],
                "template_sources": {t.key: r for t, r in zip(templates, ran[1:], strict=True)},
                "inner": inner[0],
                "template_inner": {
                    t.key: r for t, r in zip(templates, inner[1:], strict=True) if r
                },
                **({"lists": lists} if lists else {}),
            }

        return list(await asyncio.gather(*(copy(item) for item in rows)))

    async def _run_shown(
        self, w: layouts.Layout, values: dict[str, Any], cause: Cause | None
    ) -> dict[str, Any]:
        """Run a layout's data sources that run when it's shown (on load or on a timer), with its
        parameters' `values`: what each gave, by its id. One given another's output runs after
        it; a loop of them runs with what's there. A source that fails fails the render."""
        shown = [s for s in w.sources if s.update != "manual" and s.chosen]
        ids = {s.id for s in shown}
        done: dict[str, Any] = {}
        pending = shown
        while pending:
            unrun = ids - done.keys()
            ready = [
                s
                for s in pending
                if not any(
                    b.kind == "output" and b.source in unrun - {s.id} for b in s.inputs.values()
                )
            ] or pending
            got = await asyncio.gather(
                *(self._run_filled(w, s, values, done, cause) for s in ready)
            )
            done |= {s.id: out for s, out in zip(ready, got, strict=True)}
            pending = [s for s in pending if s not in ready]
        return done

    async def _run_inner(
        self, w: layouts.Layout, values: dict[str, Any], ran: dict[str, Any], cause: Cause | None
    ) -> dict[str, dict[str, Any]]:
        """Run the data sources that run when shown of the widgets inside `w`'s Widget and Repeat
        components, however deep, a level at a time (each one's parameters can come from what
        holds it): what each gave, by the path of components down to it, a Repeat's item by its
        index (`c4`, `c7/2`, `c4/c9`), as the editor names their scopes
        (src/lib/editors/layout/instance.svelte.ts). Past `MOST_INNER_RUNS`, a widget is drawn
        without running its own."""
        out: dict[str, dict[str, Any]] = {}
        left = MOST_INNER_RUNS
        seen = skipped = 0
        level: list[tuple[str, layouts.Layout, dict[str, Any], dict[str, Any]]] = [
            ("", w, values, ran)
        ]
        while level and seen < MOST_INNER:
            found: list[tuple[str, layouts.Layout, dict[str, Any]]] = []
            for path, at, vals, done in level:
                for c in at.every_component():
                    if c.type not in layouts.WIDGET_COMPONENTS or not c.widget:
                        continue
                    inner = self.layouts.get(c.widget)
                    if inner is None or inner.type != "widget":
                        continue
                    here = f"{path}/{c.id}" if path else c.id
                    given = {
                        k: v
                        for k, b in c.params.items()
                        if (v := self._fill_value(at, b, vals, done)) is not _NONE
                    }
                    if c.type == "widget":
                        found.append((here, inner, given))
                        continue
                    items = c.props.get("items")
                    rows = self._fill_value(at, items, vals, done) if items is not None else None
                    for i, item in enumerate(rows if isinstance(rows, list) else []):
                        found.append(
                            (
                                f"{here}/{i}",
                                inner,
                                {**given, **_item_values(item, inner.parameters)},
                            )
                        )
            found = found[: MOST_INNER - seen]
            seen += len(found)
            runs: list[Any] = []
            for _, inner, given in found:
                n = sum(1 for s in inner.sources if s.update != "manual" and s.chosen)
                runs.append(self._run_shown(inner, given, cause) if n and n <= left else None)
                skipped += n > left
                left -= n if n <= left else 0
            got = await asyncio.gather(*(r for r in runs if r is not None))
            gave = iter(got)
            level = []
            for (path, inner, given), r in zip(found, runs, strict=True):
                done = next(gave) if r is not None else {}
                if done:
                    out[path] = done
                level.append((path, inner, given, done))
        if skipped:
            self.log.warning(
                f"{skipped} widgets in “{w.name}” were drawn without running their data sources: "
                f"a render runs {MOST_INNER_RUNS} of theirs at most",
                source="jig",
            )
        return out

    async def _run_filled(
        self,
        w: layouts.Layout,
        s: layouts.DataSource,
        values: dict[str, Any],
        done: dict[str, Any],
        cause: Cause | None,
    ) -> dict[str, Any]:
        """One data source run for a render and waited for, the run that renders lending its
        turn: its outputs."""
        assert self.runs is not None
        inputs: dict[str, Any] = {}
        for k, b in s.inputs.items():
            v = self._fill_value(w, b, values, done)
            if v is not _NONE:
                inputs[k] = v
        where = {"kind": "layout", "id": w.id, "name": w.name, "source": s.id}
        run = self.runs.get(self._run_source(w, s.id, inputs, True, where))
        assert run is not None
        await self.runs.wait_for((cause or {}).get("run"), run)
        if run.status != "succeeded":
            error = (run.error or {}).get("message") or run.status
            raise Invalid(
                "“{name}” couldn't be filled: its data source “{source}” failed: {error}",
                name=w.name,
                source=s.name,
                error=error,
            )
        return run.outputs or {}

    def _fill_value(
        self, w: layouts.Layout, b: Binding, values: dict[str, Any], done: dict[str, Any]
    ) -> Any:
        """A data source input's or a widget's parameter's value as rendered: a parameter's, a
        source's output or menu options, or a control's as it starts (its Value, typed or a
        parameter's); `_NONE` for nothing."""
        if b.kind == "static":
            return b.value
        if b.kind == "param":
            if b.param in values:
                return values[b.param]
            p = next((p for p in w.parameters if p.id == b.param), None)
            return p.default if p is not None else _NONE
        if b.kind == "output":
            return done.get(b.source or "", {}).get(b.output or "", _NONE)
        if b.kind == "options":
            return self.source_options(w, b.source or "", b.input or "")
        if b.kind == "control":
            c = next((c for c in w.every_component() if c.id == b.component), None)
            start = c.props.get("value") if c is not None else None
            v = _NONE
            if start is not None and start.kind in ("static", "param"):
                v = self._fill_value(w, start, values, done)
            if b.equals is not None:
                return control_is(None if v is _NONE else v, b.equals)
            return v
        return _NONE
