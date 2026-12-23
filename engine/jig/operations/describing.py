"""Descriptions drafted by a model (docs/library/assets.md#drafting-a-description): an asset as
text, and the Describe Asset workflow run over it. The workflow is a default the user can open
and change; this only gathers what it reads and runs it."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from .. import (
    agents,
    dashboards,
    describing,
    fonts,
    images,
    layouts,
    prompts,
    sharing,
    themes,
)
from ..describing import cut, join, section
from ..document import Workflow
from ..library import parse_key
from ..messages import msg
from .base import Cause, Invalid, NotFound, OperationsBase, _first_error, user
from .showing import EDITORS

# The default workflow the editor's Draft Description runs, and its sockets' ids.
DESCRIBER = "default-describe-asset"


# How Describe Asset's run ended, when it didn't succeed: a sentence each, as translated.
DESCRIBER_ENDED = {
    "failed": msg("Describe Asset failed: {error}"),
    "cancelled": msg("Describe Asset was cancelled: {error}"),
}


class DescribeOps(OperationsBase):
    # ── Drafting a description (docs/library/assets.md#drafting-a-description) ──

    def asset_content(self, key: str, draft: dict[str, Any] | None = None) -> dict[str, Any]:
        """What a model reads about the asset `key` names: its `kind`, `name`, `description` and
        `content`, as text. `draft` is the editor's unsaved document, read in place of the
        saved one: a workflow's whole document, or the fields an agent, layout, dashboard, skill,
        prompt, theme or font has changed; one that isn't valid is refused, as saving it would
        be."""
        try:
            return self._asset_content(key.strip(), draft)
        except ValidationError as e:
            raise Invalid(_first_error(e)) from e

    def _asset_content(self, key: str, draft: dict[str, Any] | None) -> dict[str, Any]:
        if key.startswith(images.PREFIX):
            raise Invalid("an image isn't an asset: it has no content to describe")
        own = (
            (agents.AGENT_PREFIX, self._agent_content),
            (layouts.LAYOUT_PREFIX, self._layout_content),
            (dashboards.DASHBOARD_PREFIX, self._dashboard_content),
            (agents.SKILL_PREFIX, self._skill_content),
            (prompts.PROMPT_PREFIX, self._prompt_content),
            (themes.THEME_PREFIX, self._theme_content),
            (fonts.FONT_PREFIX, self._font_content),
            (sharing.WORKSPACE_PREFIX, self._workspace_content),
        )
        for prefix, read in own:
            if key.startswith(prefix):
                return read(key, draft or {})
        return self._workflow_content(key, draft)

    async def describe_asset(
        self, key: str, draft: dict[str, Any] | None = None, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Run Describe Asset over the asset and wait for it: `description`, what it drafted,
        and the `run`. Nothing is saved; the caller decides what to do with it."""
        about = self.asset_content(key, draft)
        if self.library.load(DESCRIBER) is None:
            raise NotFound(
                "the Describe Asset workflow is missing: add it back in Preferences › Defaults"
            )
        inputs = {k: about[k] for k in ("kind", "name", "description", "content")}
        r = await self.run_workflow(DESCRIBER, inputs, wait=True, cause=cause or user())
        if r.status != "succeeded":
            raise Invalid(
                DESCRIBER_ENDED.get(r.status, DESCRIBER_ENDED["failed"]),
                error=(r.error or {}).get("message") or "",
            )
        outputs = r.outputs or {}
        text = outputs.get("description")
        if not isinstance(text, str):
            text = next((v for v in outputs.values() if isinstance(v, str)), "")
        return {"description": text.strip(), "run": r.id}

    # ── Each kind ─────────────────────────────────────────────────────────────

    def _workflow_content(self, key: str, draft: dict[str, Any] | None) -> dict[str, Any]:
        if draft is not None:
            wf = Workflow.model_validate(draft)
            gid = (parse_key(key) or (wf.id, wf.root))[1]
        else:
            wf_id, gid = self.asset_ref(key)
            found = self.library.load(wf_id)
            if found is None:
                raise NotFound("no workflow {wf_id}", wf_id=repr(wf_id))
            wf = found
        g = wf.groups.get(gid)
        if g is None or g.link is not None:
            raise NotFound("“{name}” has no group {gid} of its own", name=wf.name, gid=repr(gid))
        root = gid == wf.root
        kind = "behaviour" if g.usage == "behaviour" else "workflow" if root else "group"
        return {
            "kind": kind,
            "name": wf.name if root else g.name,
            "description": g.asset.description if g.asset else "",
            "content": describing.workflow(wf, gid, self._node_label),
        }

    def _target_name(self, key: str) -> str:
        return self.source_target(key).get("name") or key

    def _agent_content(self, key: str, draft: dict[str, Any]) -> dict[str, Any]:
        saved = self._agent(key)
        a = agents.Agent.model_validate({**saved.model_dump(mode="json"), **draft})
        system = a.values.get("agent_system") or ""
        if a.prompt:
            p = self.prompts.get(a.prompt)
            system = p.template if p else system
        try:
            tools = [
                t.label + (f": {cut(t.description)}" if t.description else "")
                for t in self.resolve_tools(a.values.get("agent_tools"))
            ]
        except (NotFound, Invalid):
            tools = []
        skills = [
            f"{s.name}: {cut(s.description)}"
            for s in self.resolve_skills(a.values.get("agent_skills"))
        ]
        content = join(
            f"Behaviour: {self._target_name(a.behaviour)}",
            f"System prompt:\n{cut(str(system), 4000)}" if system else "",
            section("Tools", tools),
            section("Skills", skills),
        )
        return {"kind": "agent", "name": a.name, "description": a.description, "content": content}

    def _theme_content(self, key: str, draft: dict[str, Any]) -> dict[str, Any]:
        # A draft's sections are set over the saved ones and checked, as Update Theme's are.
        saved = self._theme(key).model_dump(mode="json")
        t = themes.Theme.model_validate(self._theme_changed(saved, draft) if draft else saved)
        content = join(
            section("Palettes", (f"{k}: {v}" for k, v in t.palettes.items())),
            section("Light", (f"{k}: {v}" for k, v in t.light.items())),
            section("Dark", (f"{k}: {v}" for k, v in t.dark.items())),
            section("Tokens", (f"{k}: {v}" for k, v in t.tokens.items())),
            "Everything else is JIG Default's.",
        )
        return {"kind": "theme", "name": t.name, "description": t.description, "content": content}

    def _font_content(self, key: str, draft: dict[str, Any]) -> dict[str, Any]:
        saved = self._font(key).model_dump(mode="json")
        f = fonts.Font.model_validate({**saved, **draft})
        content = join(
            f"A font family, named in a theme's font families as “{f.name}”.",
            section("Files", (f"{x.style_name}: weight {x.weight}, {x.style}" for x in f.files)),
        )
        return {"kind": "font", "name": f.name, "description": f.description, "content": content}

    def _layout_content(self, key: str, draft: dict[str, Any]) -> dict[str, Any]:
        saved = self._layout(key)
        w = layouts.Layout.model_validate({**saved.model_dump(mode="json"), **draft})
        texts = [
            f"{c.type}: {cut(str(b.value))}"
            for c in w.every_component()
            for b in c.props.values()
            if b.kind == "static" and isinstance(b.value, str) and b.value.strip()
        ]
        content = join(
            section(
                "Parameters",
                (
                    f"{p.name} ({p.type})" + (f": {p.description}" if p.description else "")
                    for p in w.parameters
                ),
            ),
            section(
                "Gives",
                (
                    f"{x.name}" + (f" ({x.type})" if isinstance(x, layouts.Output) else "")
                    for x in (*w.outputs, *w.events)
                ),
            ),
            section(
                "Data from",
                (
                    f"{s.name}: {self._target_name(s.workflow or f'node:{s.node}')}"
                    for s in w.sources
                    if s.chosen
                ),
            ),
            section("Components", (c.type for c in w.every_component())),
            section("Notes", (p.notes for p in w.pages if p.notes.strip())),
            section("Text in it", texts),
        )
        return {"kind": "layout", "name": w.name, "description": w.description, "content": content}

    def _dashboard_content(self, key: str, draft: dict[str, Any]) -> dict[str, Any]:
        saved = self._dashboard(key)
        d = dashboards.Dashboard.model_validate({**saved.model_dump(mode="json"), **draft})

        def placed(p: dashboards.Placement) -> str:
            what = p.source if p.source == "area" else self._source_name(p.source)
            return f"{p.title}: {what}" if p.title else what

        content = section("What it shows", (placed(p) for p in d.placements))
        return {
            "kind": "dashboard",
            "name": d.name,
            "description": d.description,
            "content": content,
        }

    def _workspace_content(self, key: str, draft: dict[str, Any]) -> dict[str, Any]:
        """A saved workspace's editors, each area's or a canvas window's, in order. Walked with
        a stack."""
        ws = {**self.get_workspace(key), **draft}
        shown: list[str] = []
        stack = [ws.get("canvas") or ws.get("root")]
        while stack:
            v = stack.pop()
            if isinstance(v, dict):
                if v.get("kind") == "area":
                    shown.append(EDITORS.get(str(v.get("type")), str(v.get("type"))))
                    continue
                stack.extend(reversed([v[k] for k in ("a", "b", "windows") if k in v]))
            elif isinstance(v, list):
                stack.extend(reversed([w.get("root") for w in v if isinstance(w, dict)]))
        kind = "canvas" if isinstance(ws.get("canvas"), dict) else "workspace"
        return {
            "kind": kind,
            "name": str(ws.get("name") or ""),
            "description": str(ws.get("description") or ""),
            "content": section("Its editors", shown),
        }

    def _source_name(self, source: str) -> str:
        if source.startswith(layouts.LAYOUT_PREFIX):
            w = self.layouts.get(source)
            return f"the widget “{w.name}”" if w else source
        return f"the workflow “{self._target_name(source)}”"

    def _skill_content(self, key: str, draft: dict[str, Any]) -> dict[str, Any]:
        s = self.skills.get(key)
        if s is None:
            raise NotFound("no skill {key}", key=repr(key))
        name = str(draft.get("name") or s.name)
        about = str(draft.get("description", s.description))
        instructions = str(draft.get("instructions", s.instructions))
        content = f"Instructions:\n{cut(instructions, describing.LIMIT)}"
        return {"kind": "skill", "name": name, "description": about, "content": content}

    def _prompt_content(self, key: str, draft: dict[str, Any]) -> dict[str, Any]:
        p = self._prompt(key)
        name = str(draft.get("name") or p.name)
        about = str(draft.get("description", p.description))
        template = str(draft.get("template", p.template))
        variables = section(
            "Variables",
            (v.name + (f": {v.description}" if v.description else "") for v in p.variables),
        )
        content = join(f"Template:\n{cut(template, 8000)}", variables)
        return {"kind": "prompt", "name": name, "description": about, "content": content}
