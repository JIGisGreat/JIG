/* Editing a layout (layouts.svelte.ts): its component tree, data sources and interface
   (parameters, outputs, events), each an undo step through `updateLayout`. Bindings to what's
   removed are cleared with it, and events that named it are unset. */

import { newName, t } from '#lib/i18n/i18n.svelte.ts';
import type { Binding } from '#lib/graph/bindings.ts';
import type { ListItemField } from '#lib/graph/list-items.ts';
import { loadLayoutDoc, updateLayout, type DataSource, type LayoutComponent, type LayoutEvent, type LayoutInfo, type LayoutOutput, type LayoutPage, type LayoutParameter } from './layouts.svelte.ts';
import { describe, holds } from './components.ts';
import { newBox } from './page-geometry.ts';
import { newId, subtree, walk } from './tree.ts';
import { duplicated } from './copies.ts';
import { placeMany } from './place-many.ts';

const plain = <T>(v: T): T => $state.snapshot(v) as T;

/** Through JSON, quicker than a snapshot for hundreds of components. */
const copyList = (w: LayoutInfo): LayoutComponent[] => JSON.parse(JSON.stringify(w.components));

/** Bindings that name something gone (a removed control, data source or parameter) go back to
    their value, so nothing points nowhere. */
function unbind(b: Binding, gone: { components?: Set<string>; sources?: Set<string>; params?: Set<string> }): boolean {
	return (
		(b.kind === 'control' && !!gone.components?.has(b.component ?? '')) ||
		((b.kind === 'output' || b.kind === 'options') && !!gone.sources?.has(b.source ?? '')) ||
		(b.kind === 'param' && !!gone.params?.has(b.param ?? ''))
	);
}

type Pruned = {
	components: LayoutComponent[];
	sources: DataSource[];
	outputs: LayoutOutput[];
	events: LayoutEvent[];
	/** A Layout's other pages, theirs pruned too. */
	pages?: LayoutPage[];
};

function pruneList(components: LayoutComponent[], gone: Parameters<typeof unbind>[1]): void {
	for (const c of components) {
		for (const [k, b] of Object.entries(c.props)) if (unbind(b, gone)) delete c.props[k];
		for (const [k, b] of Object.entries(c.params ?? {})) if (unbind(b, gone)) delete c.params![k];
		for (const a of Object.values(c.on)) a.run = a.run.filter((s) => !gone.sources?.has(s));
	}
}

function prune(w: LayoutInfo, components: LayoutComponent[], gone: Parameters<typeof unbind>[1]): Pruned {
	pruneList(components, gone);
	const pages: LayoutPage[] | undefined = w.onPage ? JSON.parse(JSON.stringify(w.pages)) : undefined;
	for (const p of pages ?? []) if (p.id !== w.onPage) pruneList(p.components, gone);
	const sources = w.sources.map(({ target: _t, ...s }) => {
		const out = plain(s);
		for (const [k, b] of Object.entries(out.inputs)) if (unbind(b, gone)) delete out.inputs[k];
		return out;
	});
	const outputs = plain(w.outputs ?? []).map((o) => (o.value && unbind(o.value, gone) ? { ...o, value: null } : o));
	// An event whose control or data source is gone never happens, but stays, with what's wired to it.
	const events = plain(w.events ?? []).map((e) =>
		gone.components?.has(e.component ?? '') || gone.sources?.has(e.source ?? '') ? { ...e, component: null, event: null, source: null } : e
	);
	return { components, sources, outputs, events, ...(pages ? { pages } : {}) };
}

/** On a fixed-size page, a component on the page itself has a place, unless it's to flow (one
    added after one that flows), and one inside another none: what's inside is laid out as a
    widget's is (docs/editors/layout-editor/pages.md#fixed-size-pages). */
function placed(w: LayoutInfo, list: LayoutComponent[], c: LayoutComponent, flows = false): void {
	if (c.parent) {
		delete c.box;
		delete c.slot; // only what's on a Page or a Web Template itself fills a slot
	} else if (w.page && !c.box && !flows) c.box = newBox(w.page, list.flatMap((x) => (x.box && x !== c ? [x.box] : [])));
}

/** Add a component: inside the selected one when it's a container, else after it; a Widget
    component showing `widget`. Returns its id. */
export async function addComponent(w: LayoutInfo, type: string, selected: string | null, widget?: string, slot?: string | null): Promise<string> {
	const list = copyList(w);
	const sel = list.find((c) => c.id === selected);
	const c: LayoutComponent = { id: newId(), type, parent: null, props: {}, on: {}, ...(widget ? { widget } : {}) };
	if (sel && holds(sel)) {
		c.parent = sel.id;
		list.push(c);
	} else if (sel) {
		c.parent = sel.parent;
		list.splice(list.indexOf(sel) + 1, 0, c);
	} else list.push(c);
	// A Page's own, or a Web Template's in its parent, fills the slot of the one it's added
	// after, or the slot chosen (docs/library/sites/building-a-site.md#slots).
	const fills = sel && !holds(sel) ? sel.slot : sel ? null : slot;
	if ((w.type === 'page' || w.type === 'web_template') && !c.parent && fills) c.slot = fills;
	// After one on the page that flows, it flows under it; after one with a place, it's placed.
	placed(w, list, c, !!sel && !sel.parent && !sel.box);
	await updateLayout(w, { components: list }, t('Add {component}', { component: describe(type).label }));
	return c.id;
}

/** The selected that aren't inside another selected, in the tree's order: what moves, since
    what's inside one comes with it. */
function tops(list: LayoutComponent[], ids: string[]): LayoutComponent[] {
	const chosen = new Set(ids);
	const byId = new Map(list.map((c) => [c.id, c]));
	const inside = (c: LayoutComponent) => {
		for (let p = c.parent; p; p = byId.get(p)?.parent ?? null) if (chosen.has(p)) return true;
		return false;
	};
	return walk(list).map((r) => r.c).filter((c) => chosen.has(c.id) && !inside(c));
}

const siblingsOf = (list: LayoutComponent[], c: LayoutComponent) => list.filter((x) => x.parent === c.parent);
const isContainer = (c: LayoutComponent | undefined) => holds(c);

/** What the selected can do: move up or down past a sibling that isn't selected, in (into the
    container just above, not selected) or out of their container. */
export function canMove(list: LayoutComponent[], ids: string[]): { up: boolean; down: boolean; in: boolean; out: boolean } {
	const chosen = new Set(ids);
	const top = tops(list, ids);
	const near = (c: LayoutComponent, by: -1 | 1) => {
		const s = siblingsOf(list, c);
		return s[s.indexOf(c) + by];
	};
	const free = (x: LayoutComponent | undefined) => !!x && !chosen.has(x.id);
	return {
		up: top.some((c) => free(near(c, -1))),
		down: top.some((c) => free(near(c, 1))),
		in: top.some((c) => free(near(c, -1)) && isContainer(near(c, -1))),
		out: top.some((c) => !!c.parent)
	};
}

/** Remove components and what's inside them, as one step. */
export function removeComponents(w: LayoutInfo, ids: string[]): Promise<LayoutInfo | null> | null {
	const gone = new Set<string>();
	for (const id of ids) for (const x of subtree(w.components, id)) gone.add(x);
	if (!gone.size) return null;
	const kept = copyList(w).filter((c) => !gone.has(c.id));
	const name = ids.length === 1
		? t('Remove {component}', { component: describe(w.components.find((c) => c.id === ids[0])?.type ?? '').label })
		: t(['Remove {n} Component', 'Remove {n} Components'], { n: ids.length });
	return updateLayout(w, prune(w, kept, { components: gone }), name, false, true);
}

/** Duplicate: a copy of each, with what's inside it, right after it, as one step
    (./copies.ts). The copies' ids, to select them. */
export async function duplicateComponents(w: LayoutInfo, ids: string[]): Promise<string[]> {
	const { list, made } = duplicated(copyList(w), ids);
	if (!made.length) return [];
	const name = ids.length === 1
		? t('Duplicate {component}', { component: describe(w.components.find((c) => c.id === ids[0])?.type ?? '').label })
		: t(['Duplicate {n} Component', 'Duplicate {n} Components'], { n: ids.length });
	return (await updateLayout(w, { components: list }, name)) ? made : [];
}

/** Move components before (-1) or after (1) their neighbours in the same container, as one step.
    A selected one doesn't pass another, so a run of them moves together. */
export function moveComponents(w: LayoutInfo, ids: string[], by: -1 | 1): Promise<LayoutInfo | null> | null {
	const list = copyList(w);
	const chosen = new Set(ids);
	const order = tops(list, ids);
	if (by > 0) order.reverse();
	let moved = false;
	for (const tp of order) {
		const c = list.find((x) => x.id === tp.id)!;
		const s = siblingsOf(list, c);
		const other = s[s.indexOf(c) + by];
		if (!other || chosen.has(other.id)) continue;
		const i = list.indexOf(c);
		const j = list.indexOf(other);
		[list[i], list[j]] = [list[j], list[i]];
		moved = true;
	}
	return moved ? updateLayout(w, { components: list }, by < 0 ? t('Move Up') : t('Move Down')) : null;
}

/** Each into the container just above it, as its last component, as one step. Selected ones
    one after another go into the same container, in order. */
export function indentComponents(w: LayoutInfo, ids: string[]): Promise<LayoutInfo | null> | null {
	const list = copyList(w);
	const chosen = new Set(ids);
	let moved = false;
	for (const tp of tops(list, ids)) {
		const c = list.find((x) => x.id === tp.id)!;
		const s = siblingsOf(list, c);
		const above = s[s.indexOf(c) - 1];
		if (!above || chosen.has(above.id) || !isContainer(above)) continue;
		list.splice(list.indexOf(c), 1);
		c.parent = above.id;
		delete c.box;
		list.push(c);
		moved = true;
	}
	return moved ? updateLayout(w, { components: list }, t('Move In')) : null;
}

/** Each out of its container, just after it, keeping their order, as one step. */
export function outdentComponents(w: LayoutInfo, ids: string[]): Promise<LayoutInfo | null> | null {
	const list = copyList(w);
	let moved = false;
	// From the last, each just after its container, so they keep their order.
	for (const tp of tops(list, ids).reverse()) {
		const c = list.find((x) => x.id === tp.id)!;
		const parent = list.find((x) => x.id === c.parent);
		if (!parent) continue;
		list.splice(list.indexOf(c), 1);
		c.parent = parent.parent;
		if (!c.parent && parent.slot) c.slot = parent.slot;
		list.splice(list.indexOf(parent) + 1, 0, c);
		placed(w, list, c);
		moved = true;
	}
	return moved ? updateLayout(w, { components: list }, t('Move Out')) : null;
}

/** A component dragged in the toolbar's tree. */
export const COMPONENT_DRAG_TYPE = 'application/x-jig-component';

/** Move components, with what's inside them, into `parent` (a container, or null for the widget's
    own column), together and in the tree's order, before `before` there or last: a drop in the
    tree, as one step (./place-many.ts). Nothing moves into itself. */
export function dropComponents(w: LayoutInfo, ids: string[], parent: string | null, before: string | null): Promise<LayoutInfo | null> | null {
	const done = placeMany(copyList(w), ids, parent, before, holds, (list, c) => placed(w, list, c));
	if (!done) return null;
	const name = done.moved.length === 1
		? t('Move {component}', { component: describe(done.moved[0].type).label })
		: t(['Move {n} Component', 'Move {n} Components'], { n: done.moved.length });
	return updateLayout(w, { components: done.list }, name);
}

/** Set (or, with undefined, clear) one of a component's property bindings. */
export function setProp(w: LayoutInfo, id: string, prop: string, b: Binding | undefined, name = t('Change Property')): Promise<LayoutInfo | null> {
	const list = copyList(w);
	const c = list.find((x) => x.id === id);
	if (!c) return Promise.resolve(null);
	if (b) c.props[prop] = b;
	else delete c.props[prop];
	return updateLayout(w, { components: list }, name);
}

/** Hide `ids` (Visible off), or show them with `on`; with none, show every component hidden so;
    as one step (H and Alt+H, the tree's eyes, docs/editors/layout-editor/layout.md#visible). One
    bound to something is left to it. */
export function setVisible(w: LayoutInfo, ids: string[] | null, on = !ids): Promise<LayoutInfo | null> | null {
	const list = copyList(w);
	const typed = (c: LayoutComponent) => !c.props.visible || c.props.visible.kind === 'static';
	const hit = list.filter((c) => typed(c) && (!ids || ids.includes(c.id)) && (c.props.visible?.value === false) === on);
	if (!hit.length) return null;
	for (const c of hit) {
		if (on) delete c.props.visible;
		else c.props.visible = { kind: 'static', value: false };
	}
	const n = hit.length;
	return updateLayout(w, { components: list }, !ids ? t('Show Hidden Components') : on ? t(['Show Component', 'Show {n} Components'], { n }) : t(['Hide Component', 'Hide {n} Components'], { n }));
}

/** The slot of its Web Template that a Page's own components fill, by name; null, Content
    (docs/library/sites/building-a-site.md#slots). */
export function setSlot(w: LayoutInfo, ids: string[], slot: string | null): Promise<LayoutInfo | null> {
	const list = copyList(w);
	for (const c of list) {
		if (!ids.includes(c.id) || c.parent) continue;
		if (slot) c.slot = slot;
		else delete c.slot;
	}
	return updateLayout(w, { components: list }, t('Change Slot'));
}

/** Set (or, with undefined, clear) one of a Widget or Repeat component's parameter bindings. */
export function setParam(w: LayoutInfo, id: string, param: string, b: Binding | undefined, name = t('Change Parameter')): Promise<LayoutInfo | null> {
	const list = copyList(w);
	const c = list.find((x) => x.id === id);
	if (!c) return Promise.resolve(null);
	const params = { ...(c.params ?? {}) };
	if (b) params[param] = b;
	else delete params[param];
	c.params = params;
	return updateLayout(w, { components: list }, name);
}

/** Show another widget in a Widget or Repeat component: its parameters' bindings start again. */
export function setNested(w: LayoutInfo, id: string, widget: string): Promise<LayoutInfo | null> {
	const list = copyList(w);
	const c = list.find((x) => x.id === id);
	if (!c || c.widget === widget) return Promise.resolve(null);
	c.widget = widget;
	c.params = {};
	return updateLayout(w, { components: list }, t('Change Widget'));
}

/** What a control's event runs: data sources, by id. */
export function setAction(w: LayoutInfo, id: string, event: string, run: string[]): Promise<LayoutInfo | null> {
	const list = copyList(w);
	const c = list.find((x) => x.id === id);
	if (!c) return Promise.resolve(null);
	if (run.length) c.on[event] = { run };
	else delete c.on[event];
	return updateLayout(w, { components: list }, t('Change Action'));
}

// ── Data sources and parameters ──────────────────────────────────────────────

const copySources = (w: LayoutInfo): DataSource[] => w.sources.map(({ target: _t, ...s }) => plain(s));

export async function addSource(w: LayoutInfo): Promise<string> {
	const n = w.sources.length + 1;
	// Only when asked, as a workflow runs only when asked, until the user says otherwise.
	const s: DataSource = { id: newId(), name: n === 1 ? newName('Data') : newName('Data {n}', { n: String(n) }), workflow: '', inputs: {}, update: 'manual', every: 300 };
	await updateLayout(w, { sources: [...copySources(w), s] }, t('Add Data Source'));
	return s.id;
}

/** Change a data source; a new workflow drops input bindings it doesn't take, and fetches its
    target. */
export async function updateSource(w: LayoutInfo, id: string, change: Partial<DataSource>, name = t('Change Data Source')): Promise<void> {
	const sources = copySources(w).map((s) => (s.id === id ? { ...s, ...change } : s));
	const done = await updateLayout(w, { sources }, name);
	if (done && !w.editing && (change.workflow !== undefined || change.node !== undefined)) await loadLayoutDoc(w.id);
}

export function removeSource(w: LayoutInfo, id: string): Promise<LayoutInfo | null> {
	const gone = new Set([id]);
	const pruned = prune(w, copyList(w), { sources: gone });
	return updateLayout(w, { ...pruned, sources: pruned.sources.filter((s) => s.id !== id) }, t('Remove Data Source'));
}

export function addParameter(w: LayoutInfo): Promise<LayoutInfo | null> {
	const n = w.parameters.length + 1;
	const p: LayoutParameter = { id: newId(), name: n === 1 ? newName('Parameter') : newName('Parameter {n}', { n }), type: 'string', default: '', description: '' };
	return updateLayout(w, { parameters: [...plain(w.parameters), p] }, t('Add Parameter'));
}

/** A component of `type` added at the end with its property `prop` bound to the parameter named
    `name`, which is made, of `kind`, if there's none of that name: one undo step. What a web
    template is given (docs/library/sites/building-a-site.md#what-a-web-template-is-given). */
export async function addBound(w: LayoutInfo, name: string, kind: string, type: string, prop: string, fields?: ListItemField[], also?: { visible?: boolean; props?: Record<string, unknown> }): Promise<string> {
	const plainName = (x: string) => x.replace(/[\s_-]+/g, '').toLowerCase();
	const params = plain(w.parameters);
	let p = params.find((x) => plainName(x.name) === plainName(name) || plainName(x.id) === plainName(name));
	if (!p) {
		p = { id: newId(), name, type: kind, default: kind === 'json' || kind === 'list' ? [] : '', description: '', ...(fields?.length ? { fields } : {}) };
		params.push(p);
	}
	const list = copyList(w);
	const c: LayoutComponent = { id: newId(), type, parent: null, props: { [prop]: { kind: 'param', param: p.id } }, on: {} };
	if (also?.visible) c.props.visible = { kind: 'param', param: p.id };
	for (const [k, value] of Object.entries(also?.props ?? {})) c.props[k] = { kind: 'static', value };
	list.push(c);
	placed(w, list, c, true);
	await updateLayout(w, { parameters: params, components: list }, t('Add {component}', { component: describe(type).label }));
	return c.id;
}

export function updateParameter(w: LayoutInfo, id: string, change: Partial<LayoutParameter>, name = t('Change Parameter')): Promise<LayoutInfo | null> {
	return updateLayout(w, { parameters: plain(w.parameters).map((p) => (p.id === id ? { ...p, ...change } : p)) }, name);
}

export function removeParameter(w: LayoutInfo, id: string): Promise<LayoutInfo | null> {
	const gone = { params: new Set([id]) };
	const surface = Object.fromEntries(Object.entries(plain(w.surface ?? {})).filter(([, b]) => !unbind(b, gone)));
	return updateLayout(w, { ...prune(w, copyList(w), gone), surface, parameters: plain(w.parameters).filter((p) => p.id !== id) }, t('Remove Parameter'));
}

// ── Outputs and events ───────────────────────────────────────────────────────

export function addOutput(w: LayoutInfo): Promise<LayoutInfo | null> {
	const n = (w.outputs ?? []).length + 1;
	const o: LayoutOutput = { id: newId(), name: n === 1 ? newName('Output') : newName('Output {n}', { n }), type: 'string', description: '', value: null };
	return updateLayout(w, { outputs: [...plain(w.outputs ?? []), o] }, t('Add Output'));
}

export function updateOutput(w: LayoutInfo, id: string, change: Partial<LayoutOutput>, name = t('Change Output')): Promise<LayoutInfo | null> {
	return updateLayout(w, { outputs: plain(w.outputs ?? []).map((o) => (o.id === id ? { ...o, ...change } : o)) }, name);
}

export function removeOutput(w: LayoutInfo, id: string): Promise<LayoutInfo | null> {
	return updateLayout(w, { outputs: plain(w.outputs ?? []).filter((o) => o.id !== id) }, t('Remove Output'));
}

export function addEvent(w: LayoutInfo): Promise<LayoutInfo | null> {
	const n = (w.events ?? []).length + 1;
	const e: LayoutEvent = { id: newId(), name: n === 1 ? newName('Event') : newName('Event {n}', { n }), description: '', component: null, event: null, source: null };
	return updateLayout(w, { events: [...plain(w.events ?? []), e] }, t('Add Event'));
}

export function updateEvent(w: LayoutInfo, id: string, change: Partial<LayoutEvent>, name = t('Change Event')): Promise<LayoutInfo | null> {
	return updateLayout(w, { events: plain(w.events ?? []).map((e) => (e.id === id ? { ...e, ...change } : e)) }, name);
}

export function removeEvent(w: LayoutInfo, id: string): Promise<LayoutInfo | null> {
	return updateLayout(w, { events: plain(w.events ?? []).filter((e) => e.id !== id) }, t('Remove Event'));
}
