/* A widget's runtime (layouts.svelte.ts): where each binding's value comes from, its controls'
   values and its data sources' runs, kept per **scope** for the session (a placement on a
   dashboard, or the Layout Editor's canvas), so every area showing the same placement shows the
   same values and runs its data sources once. */

import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { untrack } from 'svelte';
import { report } from '#lib/app/engine.svelte.ts';
import { results, runInto, type FormResult, type Place } from '#lib/editors/dashboard/dashboards.svelte.ts';
import { controlIs, type Binding } from '#lib/graph/bindings.ts';
import { shownOptions } from '#lib/graph/sockets.ts';
import type { Option } from '#lib/graph/types.ts';
import type { LayoutComponent, LayoutInfo } from './layouts.svelte.ts';
import { sourceKey } from './layout-types.ts';
import { sourceTarget } from './source-targets.svelte.ts';
import { describe, type PropDesc } from './components.ts';
import { surfaceOf } from './layout.ts';
import { fieldsOf } from './items.ts';
import { everyComponent } from './tree.ts';
import { convert, empty } from './values.ts';
import { problem, type Problem } from './checks.ts';
import { isBlank, sampleFor } from '../sites/given-samples.ts';
import { listedPosts, listNote, listSite, openListed } from '../sites/post-lists.svelte.ts';
import { POST_LISTS, postQuery, seeded } from './post-list.ts';
import { findLayout } from './layouts.svelte.ts';

/** Controls' values, by scope and component id. */
export const controls = $state<Record<string, Record<string, unknown>>>({});

/** The controls whose problems show, by scope and component id: once the user has left one or
    fired its event, or an event that reads it has waited for it. */
export const touched = $state<Record<string, Record<string, true>>>({});

/** Forget the controls' values and touches of the scopes gone (a deleted chat's, a placement's
    no longer there), as their owners drop their instances. */
export function dropScopes(gone: (scope: string) => boolean): void {
	for (const scope of Object.keys(controls)) if (gone(scope)) delete controls[scope];
	for (const scope of Object.keys(touched)) if (gone(scope)) delete touched[scope];
}

/** How a scope runs a data source: the URL and body that start it (a placement's endpoint, or
    the widget's own for the editor's canvas), and on a dashboard the placement, whose runs by
    hand say when they end. For a widget shown inside another, `path` is the Widget components
    down to it from the outermost and `inner` the widget whose source it is
    (docs/editors/layout-editor/interface-and-bindings.md#a-widget-in-a-widget). */
export type Starter = (
	source: string,
	inputs: Record<string, unknown>,
	manual: boolean,
	path?: string[],
	inner?: LayoutInfo
) => { path: string; body: Record<string, unknown>; place?: Place };

export const resultKeyOf = (scope: string, source: string) => `${scope}#${source}`;

/** A widget shown in one scope: what its bindings give, its controls, and running its data
    sources. Made per component that shows it; the state it reads is the scope's, shared. */
export class WidgetInstance {
	protected readonly widget: () => LayoutInfo | undefined;
	protected readonly params: () => Record<string, unknown>;
	readonly scope: string;
	protected readonly starter: () => Starter;
	/** The keys of the widgets it's shown inside, the outermost first. */
	readonly within: string[];
	/** Drawn to be rendered (the print page,
	    docs/editors/layout-editor/running-and-rendering.md#rendering): its data sources aren't run,
	    nor those of the widgets inside it. */
	readonly still: boolean;
	/** The Layout Editor's canvas: a web template's components bound to a parameter that's empty
	    show a sample instead, never on a published page
	    (docs/editors/layout-editor/web-pages.md#samples-while-its-built). */
	readonly samples: boolean;

	constructor(
		widget: () => LayoutInfo | undefined,
		params: () => Record<string, unknown>,
		scope: string,
		starter: () => Starter,
		within: string[] = [],
		still = false,
		samples = false
	) {
		this.widget = widget;
		this.params = params;
		this.scope = scope;
		this.starter = starter;
		this.within = within;
		this.still = still;
		this.samples = samples;
	}

	/** The widget a Widget component shows (`widget`), in a scope inside this one: its
	    parameters what the component's bindings give here, its sources run through this one's
	    starter, so a placement's are the dashboard's. A Repeat's, one for each item, has a scope
	    of its own per item (`index`), the item's fields setting the parameters they name over
	    the bindings (docs/editors/layout-editor/interface-and-bindings.md#one-for-each-item). */
	inner(c: () => LayoutComponent, widget: () => LayoutInfo | undefined, item?: { index: number; value: () => unknown }): WidgetInstance {
		const id = untrack(c).id;
		const starter = (): Starter => (source, inputs, manual, path = [], inner) =>
			this.starter()(source, inputs, manual, [id, ...path], inner ?? widget());
		const params = item ? () => ({ ...this.paramsOf(c(), widget()), ...this.itemOf(item.value(), widget()) }) : () => this.paramsOf(c(), widget());
		const scope = item ? `${this.scope}/${id}/${item.index}` : `${this.scope}/${id}`;
		return new WidgetInstance(widget, params, scope, starter, [...untrack(() => this.within), untrack(() => this.def?.key) ?? ''], this.still);
	}

	/** What an item sets, converted to its parameters' types. */
	private itemOf(item: unknown, inner: LayoutInfo | undefined): Record<string, unknown> {
		const ps = inner?.parameters ?? [];
		const got = fieldsOf(item, ps);
		return Object.fromEntries(Object.entries(got).map(([k, v]) => [k, convert(v, ps.find((p) => p.id === k)?.type ?? 'any')]));
	}

	/** A Widget component's parameters' values here, converted to their types: bound to
	    something with no value yet, empty, as a property is. */
	private paramsOf(c: LayoutComponent, inner: LayoutInfo | undefined): Record<string, unknown> {
		const out: Record<string, unknown> = {};
		for (const [id, b] of Object.entries(c.params ?? {})) {
			const type = inner?.parameters.find((p) => p.id === id)?.type ?? 'any';
			const v = this.value(b);
			if (v !== undefined) out[id] = convert(v, type);
			else if (b.kind !== 'static') out[id] = empty(type);
		}
		return out;
	}

	/** What it's made of, for an instance made from it (a Repeat's item, ./item-instance.svelte.ts). */
	get parts(): { widget: () => LayoutInfo | undefined; params: () => Record<string, unknown>; starter: () => Starter } {
		return { widget: this.widget, params: this.params, starter: this.starter };
	}

	/** The scope a dashboard's wires know it by: its own; a repeated component's, the widget's. */
	get wireScope(): string {
		return this.scope;
	}

	get def(): LayoutInfo | undefined {
		return this.widget();
	}

	/** Every component it draws: its own and its pages' (./tree.ts). */
	get components(): LayoutComponent[] {
		const w = this.def;
		return w ? everyComponent(w) : [];
	}

	/** A parameter's value here: the placement's, else its default. */
	param(id: string): unknown {
		const p = this.def?.parameters.find((x) => x.id === id);
		const set = this.params()[id];
		return set !== undefined ? set : p?.default;
	}

	result(source: string): FormResult | undefined {
		return results[resultKeyOf(this.scope, source)];
	}

	/** A data source's menu input's options, as its target says, before any run (its labels the
	    engine's, translated); undefined until the target comes, or for an input with none. */
	menu(source: string, input: string): Option[] | undefined {
		const s = this.def?.sources.find((x) => x.id === source);
		const options = s && sourceTarget(s)?.hints?.[input]?.options;
		return options?.length ? shownOptions(options) : undefined;
	}

	/** A binding's value (undefined when what it names is gone or hasn't run). */
	value(b: Binding | undefined): unknown {
		if (!b) return undefined;
		switch (b.kind) {
			case 'static':
				return b.value;
			case 'param':
				return this.param(b.param ?? '');
			case 'output':
				return this.result(b.source ?? '')?.outputs?.[b.output ?? ''];
			case 'options':
				return this.menu(b.source ?? '', b.input ?? '');
			case 'control': {
				const v = this.control(b.component ?? '');
				return b.equals === undefined ? v : controlIs(v, b.equals);
			}
			default:
				return undefined;
		}
	}

	/** A component's property, converted to its type. Unbound, its default; bound to something
	    with no value yet (a data source that hasn't run), empty, so nothing looks like a result
	    before there is one. */
	prop(c: LayoutComponent, id: string): unknown {
		const props = describe(c.type).props;
		if (id === 'items' && POST_LISTS.has(c.type) && this.bound(props, c.props, 'source') === 'posts') return this.posts(c);
		return this.bound(props, c.props, id);
	}

	/** A Posts list's items (docs/library/sites/building-a-site.md#posts-lists): on a published page
	    what the engine gave it; elsewhere the posts it would list now, asked of the engine, and on the
	    Layout Editor's canvas samples while there are none. */
	posts(c: LayoutComponent): unknown[] {
		if (this.scope.startsWith('publish')) return seeded[`${this.scope}/${c.id}`] ?? [];
		return listedPosts(this.outer(), postQuery((id) => this.prop(c, id)), this.scope.startsWith('layout:'));
	}

	/** The outermost layout this instance is drawn in, whose site a Posts list lists and whose
	    language a Language Switcher shows. */
	outer() {
		return this.within.length ? findLayout(this.within[0]) : this.def;
	}

	/** Whether a component is a Posts list drawn inside JIG, whose items open their posts. */
	listsPosts(c: LayoutComponent): boolean {
		return !this.scope.startsWith('publish') && POST_LISTS.has(c.type) && this.bound(describe(c.type).props, c.props, 'source') === 'posts';
	}

	/** Why a Posts list drawn inside JIG shows nothing (it has no site), or ''; never on the
	    Layout Editor's canvas, which shows samples. */
	postsNote(c: LayoutComponent): string {
		if (!this.listsPosts(c) || this.scope.startsWith('layout:')) return '';
		return listNote(this.outer(), postQuery((id) => this.prop(c, id)));
	}

	/** A Posts list's item opened in the Sites editor: the post, to be written. */
	openPost(c: LayoutComponent, item: unknown): void {
		const s = listSite(this.outer(), postQuery((id) => this.prop(c, id)));
		if (s) void openListed(s, item);
	}

	/** One of the widget's own Layout properties (its Background and Padding), as a component's. */
	surface(id: string): unknown {
		return this.bound(surfaceOf(this.def?.type === 'widget'), this.def?.surface ?? {}, id);
	}

	private bound(descs: PropDesc[], bindings: Record<string, Binding>, id: string): unknown {
		const d = descs.find((p) => p.id === id);
		const b = bindings[id];
		const v = this.value(b);
		const type = d?.type ?? 'any';
		if (this.samples && b?.kind === 'param' && this.def?.type === 'web_template' && isBlank(v)) {
			const name = this.def.parameters.find((x) => x.id === b.param)?.name;
			const s = name ? sampleFor(name, d) : undefined;
			if (s !== undefined) return convert(s, type);
		}
		if (v !== undefined) return convert(v, type);
		return b && b.kind !== 'static' ? empty(type) : convert(d?.default, type);
	}

	/** A control's value: what it was set to here, else where it starts (its `value`). */
	control(id: string): unknown {
		const set = controls[this.scope]?.[id];
		if (set !== undefined) return set;
		const c = this.components.find((x) => x.id === id);
		if (!c) return undefined;
		const start = describe(c.type).start;
		return start ? start(this.prop(c, 'value')) : this.prop(c, 'value');
	}

	setControl(id: string, v: unknown): void {
		// Into the state's own object: `??=` gives back the plain one it was made from.
		controls[this.scope] ??= {};
		controls[this.scope][id] = v;
	}

	/** What's wrong with a control's value here (./checks.ts), or nothing. */
	problem(id: string): Problem | undefined {
		const c = this.components.find((x) => x.id === id);
		if (!c || !describe(c.type).value) return undefined;
		return problem(c.type, (p) => this.prop(c, p), this.control(id));
	}

	/** What's wrong with a control, once it shows: after it's been touched. */
	shown(id: string): Problem | undefined {
		return touched[this.scope]?.[id] ? this.problem(id) : undefined;
	}

	touch(id: string): void {
		touched[this.scope] ??= {};
		if (!touched[this.scope][id]) touched[this.scope][id] = true;
	}

	/** The controls an event reads (docs/editors/layout-editor/components/controls.md#checking-whats-typed):
	    its own, those the data sources it runs are given, and those the widget's outputs give, which
	    its answer and its wires carry. */
	private reads(c: LayoutComponent, event: string): string[] {
		const ids = new Set([c.id]);
		const run = new Set(c.on[event]?.run ?? []);
		const bindings = [
			...(this.def?.sources ?? []).filter((s) => run.has(s.id)).flatMap((s) => Object.values(s.inputs)),
			...(this.def?.outputs ?? []).map((o) => o.value)
		];
		for (const b of bindings) if (b?.kind === 'control' && b.component) ids.add(b.component);
		return [...ids];
	}

	/** A control's event: run the data sources its action names, and tell `fired` (a placement's
	    wires, ../dashboard/carrying.svelte.ts); nothing while a control it reads is wrong, whose
	    problem then shows. */
	fire(c: LayoutComponent, event: string): void {
		const wrong = untrack(() => {
			this.touch(c.id);
			return this.reads(c, event).filter((id) => this.problem(id));
		});
		if (wrong.length) {
			wrong.forEach((id) => this.touch(id));
			return;
		}
		for (const s of c.on[event]?.run ?? []) void this.run(s, true);
		fired.forEach((f) => f(this.wireScope, c.id, event));
	}

	/** Run a data source with what its bindings give now. By hand it's an interactive run; by
	    its update mode a background one, which `fresh` (a wire's) never skips. `asked`: the
	    user's Run of what a chat's widget waited for, named
	    (docs/editors/chat/widgets.md#what-a-widget-runs). */
	run(source: string, manual = true, fresh = false, asked = false): Promise<void> {
		const s = untrack(() => this.def?.sources.find((x) => x.id === source));
		if (!s || this.still) return Promise.resolve();
		if (!sourceKey(s)) {
			if (manual) report('warning', rpt('“{name}” has nothing to run: choose a workflow or a node in the Data tab.', { name: s.name }));
			return Promise.resolve();
		}
		const inputs = untrack(() => Object.fromEntries(Object.entries(s.inputs).map(([k, b]) => [k, $state.snapshot(this.value(b))])));
		const { path, body, place } = this.starter()(source, inputs, manual);
		const secret = untrack(() => this.secretInputs(s.inputs));
		const sent = { ...body, ...(secret.length ? { secret } : {}), ...(asked ? { asked } : {}) };
		return runInto(resultKeyOf(this.scope, source), path, sent, manual, s.every, place, fresh);
	}

	/** The inputs given a password's value, which the run keeps out of its record and the log. */
	private secretInputs(inputs: Record<string, Binding>): string[] {
		const comps = this.components;
		const secret = (id: string | undefined) => describe(comps.find((x) => x.id === id)?.type ?? '').secret;
		return Object.entries(inputs).flatMap(([k, b]) => (b.kind === 'control' && secret(b.component) ? [k] : []));
	}

	/** Run its own data sources: by hand, or (a wire's Refresh after a run by itself) in the
	    background, never skipped. */
	refreshOwn(manual = true): void {
		for (const s of this.def?.sources ?? []) void this.run(s.id, manual, true);
	}

	/** Refresh: run every data source, by hand, the widgets' it shows too. */
	refresh(): void {
		refreshScope(this.scope);
	}
}

/** Told when a control's event happens: the scope, the component and the event. */
export const fired = new Set<(scope: string, component: string, event: string) => void>();

/** Refresh functions of the widgets shown, by scope, each running its own data sources, for a
    dashboard's Refresh All. */
export const shownScopes = new Map<string, Set<(manual: boolean) => void>>();

/** Run the data sources of what a scope shows, and of the widgets shown inside it. */
export function refreshScope(scope: string, manual = true): void {
	for (const [at, fs] of shownScopes) {
		if (at !== scope && !at.startsWith(`${scope}/`)) continue;
		for (const f of fs) {
			f(manual);
			break;
		}
	}
}
