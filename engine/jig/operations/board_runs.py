"""A dashboard's placements run, and workflow forms' last results kept past the session
(docs/editors/dashboard/placements.md#results, `dashboard_results.py`)."""

from __future__ import annotations

import time
from typing import Any

from .. import dashboards, layouts
from ..dashboard_results import KeptResults
from ..event_values import jsonable
from ..runs import BACKGROUND, INTERACTIVE, Run
from .base import Invalid, NotFound, OperationsBase, user


def _keeps(p: dashboards.Placement) -> bool:
    return p.keep_results and p.source != dashboards.AREA_SOURCE


class BoardRunOps(OperationsBase):
    # ── Placements run (docs/editors/dashboard/placements.md) ────────────────────────

    def run_placement(
        self,
        ref: str,
        placement: str,
        inputs: dict[str, Any] | None = None,
        manual: bool = True,
        source: str | None = None,
        secret: list[str] | None = None,
        path: list[str] | None = None,
    ) -> str:
        """Run a workflow form's workflow with its values (`inputs` over the saved ones, for a
        form not yet saved), or one of a placed widget's data sources (`source`) with the inputs
        its bindings give. Run by hand it's an interactive run; by its update mode (on load, a
        timer) a background one, which gives way to the user's (docs/graph/execution/README.md#
        run-priority). `secret`: a widget's inputs given a password's value, kept out of the run's
        records and the log. `path`: for a widget shown inside the placed one, the Widget
        components down to it, from the placed widget's own (docs/editors/layout-editor/README.md#
        a-widget-in-a-widget). A form with Keep Results on keeps what its run gives
        (`_results_of`). Returns the run's id."""
        d = self._dashboard(ref)
        p = d.placement(placement)
        if p is None:
            raise NotFound(
                "“{name}” has no placement {placement}", name=d.name, placement=repr(placement)
            )
        if p.source.startswith(layouts.LAYOUT_PREFIX):
            w = self._layout(p.source)
            if w.type != "widget":
                raise Invalid("“{name}” isn't a widget", name=w.name)
            where = {
                "kind": "dashboard",
                "id": d.id,
                "name": d.name,
                "placement": p.id,
                "title": p.title or w.name,
            }
            w = self.nested_layout(w, path or [])
            return self._run_source(w, source or "", inputs or {}, manual, where, secret)
        if p.source == dashboards.AREA_SOURCE:
            raise Invalid("“{name}” has nothing to run", name=p.title or "the area widget")
        try:
            wf = self.runnable(p.source)
        except (NotFound, Invalid) as e:
            raise Invalid("it can't run: {error}", error=e) from e
        where = {
            "kind": "dashboard",
            "id": d.id,
            "name": d.name,
            "placement": p.id,
            "title": p.title or wf.name,
        }
        values = {**p.values, **(inputs or {})}
        run, issues = self.start_run(
            wf,
            values,
            source=where,
            klass=INTERACTIVE if manual else BACKGROUND,
            place=user(),  # the window's project, where the dashboard is shown
        )
        if run is None:
            errors = "; ".join(i["message"] for i in issues if i["severity"] == "error")
            raise Invalid("“{name}” can't run: {errors}", name=wf.name, errors=errors)
        if _keeps(p):
            pid, ran = p.id, p.source
            run.on_done.append(lambda r: self._results_of(d.id, pid, ran, r))
        return run.id

    # ── Kept results (docs/editors/dashboard/placements.md#results) ──────────────────

    @property
    def kept_results(self) -> KeptResults:
        """Forms' results kept past the session, beside each dashboard's pictures."""
        return KeptResults(self.dashboards)

    def _results_of(self, did: str, pid: str, source: str, run: Run) -> None:
        """A form's run ended: what it gave is kept over the last, if the form still keeps
        them. As the session's are, a failed run's are none, and a stopped one leaves the last. One
        queued before a run that has already ended is older than what's there: it changes
        nothing, as does one of a workflow the form no longer runs."""
        d = self.dashboards.get(did)
        p = d.placement(pid) if d else None
        if p is None or not _keeps(p) or p.source != source:
            return
        if run.status not in ("succeeded", "failed"):
            return
        if not self.kept_results.newest(did, pid, run.queued_at):
            return
        if run.status == "succeeded" and run.outputs is not None:
            outputs = {k: jsonable(v) for k, v in run.outputs.items()}  # as its event gave them
            self.kept_results.keep(did, pid, outputs, time.time(), source)
        elif run.status == "failed":
            self.kept_results.only(did, set(self.kept_results.read(did)) - {pid})

    def _results_only(self, d: dashboards.Dashboard) -> None:
        """A dashboard saved: the forms that don't keep results any more, run another workflow
        or are gone let go of theirs."""
        kept = self.kept_results.read(d.id)
        self.kept_results.only(
            d.id,
            [
                p.id
                for p in d.placements
                if _keeps(p) and kept.get(p.id, {}).get("source") == p.source
            ],
        )

    def _kept_into(self, d: dashboards.Dashboard, placements: list[dict[str, Any]]) -> None:
        """Each form's kept results, as `kept` ({outputs, at}), into a dashboard's info."""
        if not any(_keeps(p) for p in d.placements):
            return
        kept = self.kept_results.read(d.id)
        for p in placements:
            found = kept.get(p["id"]) if p.get("keep_results") else None
            if found and found.get("source") == p["source"]:
                p["kept"] = {"outputs": found["outputs"], "at": found["at"]}
