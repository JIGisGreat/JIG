/* Layouts (docs/editors/layout-editor/README.md) as the editor sees them: the list, each one in
   full (with what its data sources run), changes as undo steps, and showing one in a Layout Editor,
   which edits a draft saved by hand (docs/editors/window/saving-and-undo.md#saving). Its parts are
   beside it: the draft, the component tree, editing it, and a widget's runtime (`WidgetInstance`),
   kept per scope. */

import { newName, rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { dropDraft, findDraft, flushEdits } from '#lib/app/drafts.svelte.ts';
import { engineCall, onDataChange, report } from '#lib/app/engine.svelte.ts';
import { space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { areasOf, pushBack, takeArea } from '#lib/app/open-editor.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import type { Binding, BindingKind } from '#lib/graph/bindings.ts';
import type { LayoutDoc } from './draft.svelte.ts';
import type { DataSource, LayoutInfo, LayoutPage, LayoutType } from './layout-types.ts';

export { editedLayout, editedName, previewStarter, layoutDoc, layoutDraft, savedLayout, unsavedLayout, type LayoutDoc } from './draft.svelte.ts';
export { ancestors, childrenOf, everyComponent, newId, shownRows, subtree, walk } from './tree.ts';
export { convert, listOf } from './values.ts';
export { controls, dropScopes, fired, touched, refreshScope, resultKeyOf, shownScopes, WidgetInstance, type Starter } from './instance.svelte.ts';
export {
	addBound, addComponent, addParameter, addSource, canMove, COMPONENT_DRAG_TYPE, duplicateComponents, indentComponents, moveComponents, outdentComponents, dropComponents,
	removeComponents, removeParameter, removeSource, setAction, setNested, setParam, setProp, setSlot, setVisible, updateParameter, updateSource,
	addEvent, addOutput, removeEvent, removeOutput, updateEvent, updateOutput
} from './edits.svelte.ts';

export type { Binding, BindingKind };
export type * from './layout-types.ts';

export const LAYOUT_PREFIX = 'layout:';


/** A type's name, in the language shown. */
export const typeName = (type: LayoutType): string =>
	({ widget: t('Widget'), layout: t('Layout'), page: t('Page'), web_template: t('Web Template'), page_template: t('Document Template') })[type] ?? type;

/** A type's icon, for one without its own. */
export const typeIcon = (type: LayoutType): string =>
	({ widget: 'lucide:app-window', layout: 'lucide:presentation', page: 'lucide:file', web_template: 'lucide:layout-template', page_template: 'lucide:panels-top-left' })[type] ?? 'lucide:app-window';

/** The icon a layout is shown with: its own, or its type's. */
export const layoutIcon = (w: { icon?: string | null; type: LayoutType }): string => w.icon || typeIcon(w.type);

/** Whether it's a widget: what dashboards, Widget areas and canvases place, and what the Layout Editor draws. */
export const isWidget = (w: { type: LayoutType }): boolean => w.type === 'widget';

export const MIN_EVERY = 10;

export const layouts = $state<{ list: LayoutInfo[]; loaded: boolean; full: Record<string, LayoutInfo> }>({
	list: [],
	loaded: false,
	full: {}
});

export const layoutId = (key: string | null | undefined) => (key ?? '').replace(LAYOUT_PREFIX, '');

/** The list by id: a list of titles asks for hundreds of them at once. */
const by_id = $derived(new Map(layouts.list.map((w) => [w.id, w])));

/** A layout as far as it's known: in full (with its data sources' targets), or as listed. */
export const findLayout = (key: string | null | undefined): LayoutInfo | undefined => {
	const id = layoutId(key);
	return id ? (layouts.full[id] ?? by_id.get(id)) : undefined;
};

/** Whether a layout dropped somewhere may be placed there: only a widget is
    (docs/editors/layout-editor/pages.md#fixed-size-pages). One of another type says so; one not
    listed yet is let through, for where it's placed to find. */
export function placeableLayout(key: string): boolean {
	const found = findLayout(key);
	if (!found || isWidget(found)) return true;
	report('warning', rpt('“{name}” is a {type}: only widgets are placed.', { name: found.name, type: typeName(found.type) }));
	return false;
}

const call = <T>(method: string, path: string, body?: unknown) => engineCall<T>(method, path, body);

// ── Loading ──────────────────────────────────────────────────────────────────

let listing: Promise<void> | null = null;

export function loadLayouts(): Promise<void> {
	listing ??= (async () => {
		try {
			const res = await fetch('/api/layouts');
			if (!res.ok) throw new Error(`engine responded ${res.status}`);
			layouts.list = ((await res.json()) as { layouts: LayoutInfo[] }).layouts;
			layouts.loaded = true;
		} catch {
			/* the engine is away: keep what we have */
		} finally {
			listing = null;
		}
	})();
	return listing;
}

const fetching = new Map<string, Promise<void>>();

/** Fetch a layout in full, with its data sources' targets. */
export function loadLayoutDoc(key: string): Promise<void> {
	const id = layoutId(key);
	let got = fetching.get(id);
	if (!got) {
		got = (async () => {
			try {
				const res = await fetch(`/api/layouts/${encodeURIComponent(id)}`);
				if (res.status === 404) delete layouts.full[id];
				else if (res.ok) put((await res.json()) as LayoutInfo);
			} catch {
				/* the engine is away */
			} finally {
				fetching.delete(id);
			}
		})();
		fetching.set(id, got);
	}
	return got;
}

export function put(w: LayoutInfo): void {
	layouts.full[w.id] = w;
	const listed = { ...w, sources: w.sources.map(({ target: _t, ...s }) => s) } as LayoutInfo;
	layouts.list = [...layouts.list.filter((x) => x.id !== w.id), listed].sort((a, b) => a.name.localeCompare(b.name));
}

function forget(id: string): void {
	delete layouts.full[id];
	layouts.list = layouts.list.filter((x) => x.id !== id);
}

// Changed anywhere (another area, a node, an undo): the list and what's shown follow.
onDataChange((c) => {
	if (c.what !== 'layouts' && c.what !== '*') return;
	void loadLayouts();
	const id = layoutId(c.key as string | undefined);
	if (c.what === '*' || !id) for (const w of Object.keys(layouts.full)) void loadLayoutDoc(w);
	else if (c.action === 'deleted') delete layouts.full[id];
	else if (layouts.full[id] || c.action === 'created') void loadLayoutDoc(id);
});

// ── Changing them (each an undo step) ────────────────────────────────────────

const plain = <T>(v: T): T => $state.snapshot(v) as T;

/** A layout's document fields, as they're written back to undo a change. */
function fields(w: LayoutInfo): Record<string, unknown> {
	return {
		type: w.type,
		name: w.name,
		description: w.description ?? '',
		catalogue: w.catalogue ?? null,
		icon: w.icon ?? null,
		w: w.w,
		h: w.h,
		fit: w.fit,
		page: plain(w.page ?? null),
		theme: w.theme ?? null,
		side: w.side ?? 'light',
		parameters: plain(w.parameters),
		sources: w.sources.map(({ target: _t, ...s }) => plain(s)),
		components: plain(w.components),
		pages: plain(w.pages ?? []),
		surface: plain(w.surface ?? {}),
		project: w.project ?? null,
		asset: w.asset ? { author: w.author ?? '', licence: w.licence ?? '', copyright: w.copyright ?? '', tags: w.tags ?? [], preview: w.preview ?? '' } : null
	};
}

/** A layout's whole document as Create Layout takes it, to make it again as it was: its id and
    the Web Template it's drawn in too (a Page deleted with its site,
    docs/library/sites/a-site.md#starters). */
export const layoutDocument = (w: LayoutInfo): Record<string, unknown> => ({ id: w.id, ...fields(w), template: w.template ?? null });

/** A new widget; undoing deletes it. */
export async function createLayout(data: Record<string, unknown> = {}, name = t('New Widget')): Promise<LayoutInfo | null> {
	const made = await call<LayoutInfo>('POST', '/api/layouts', { name: newName('Widget'), ...data });
	if (made) madeLayout(made, name);
	return made;
}

/** The size a new Layout or Document Template starts with: Slides 16:9, as PowerPoint's. */
export const NEW_PAGE = { w: 1280, h: 720 };

/** A new layout of a type the Layout Editor makes
    (docs/editors/layout-editor/the-editor.md#making-a-layout): a Widget; a Page or a Web Template,
    a site's, flowing at the reader's width; or a Layout, with its first page, or a Document
    Template, at `NEW_PAGE`'s size. */
export function createOfType(type: LayoutType, data: Record<string, unknown> = {}): Promise<LayoutInfo | null> {
	if (type === 'widget') return createLayout(data);
	if (type === 'page') return createLayout({ type, name: newName('Page'), ...data }, t('New Page'));
	if (type === 'web_template') return createLayout({ type, name: newName('Web Template'), ...data }, t('New Web Template'));
	const page = { ...NEW_PAGE };
	return type === 'layout'
		? createLayout({ type, name: newName('Layout'), page, ...data }, t('New Layout'))
		: createLayout({ type, name: newName('Document Template'), page, ...data }, t('New Document Template'));
}

/** A layout just made (here, or by Keep as Widget) as an undo step, which deletes it. */
export function madeLayout(made: LayoutInfo, name: string): void {
	put(made);
	const doc = { id: made.id, ...fields(made) };
	history.push({
		name,
		undo: async () => void (await call('DELETE', `/api/layouts/${made.id}`)),
		redo: async () => void (await call('POST', '/api/layouts', doc))
	});
}

/** Change a layout: its name, size, parameters, data sources or components (each list whole).
    Shown at once, so the tree and the canvas follow as the user works; undoing puts back what
    it was. A Layout's page shown (`onPage`) takes the components given. `typed`: one step once
    a run of them settles (a number dragged, a component nudged), in the editor's draft. */
export async function updateLayout(w: LayoutInfo, changes: Record<string, unknown>, name = t('Change Layout'), typed = false, deletes = false): Promise<LayoutInfo | null> {
	if (w.onPage && 'components' in changes) {
		const { components, ...rest } = changes;
		const pages = ((rest.pages ?? plain(w.pages)) as LayoutPage[]).map((p) => (p.id === w.onPage ? { ...p, components: components as LayoutPage['components'] } : p));
		changes = { ...rest, pages };
	}
	// The Layout Editor's, or one with unsaved changes there: its draft changes.
	const draft = findDraft<LayoutDoc>(w.key);
	if (draft && (w.editing || draft.dirty)) {
		const { sources, ...rest } = changes;
		const doc: Partial<LayoutDoc> = rest as Partial<LayoutDoc>;
		if (sources) doc.sources = (sources as DataSource[]).map(({ target: _t, ...s }) => s);
		if (typed) draft.type(doc, name);
		else draft.change(doc, name, deletes);
		return w;
	}
	const into = history.into;
	const before = fields(w);
	const undo: Record<string, unknown> = {};
	for (const k of Object.keys(changes)) {
		if (k in before) undo[k] = before[k];
		else undo[k] = (before.asset as Record<string, unknown> | null)?.[k];
	}
	const shown = layouts.full[w.id];
	if (shown) {
		const targets = new Map(shown.sources.map((s) => [s.id, s.target]));
		for (const [k, v] of Object.entries(changes)) {
			if (k === 'sources') shown.sources = (v as DataSource[]).map((s) => ({ ...s, target: targets.get(s.id) }));
			else if (k in before && k !== 'asset') (shown as unknown as Record<string, unknown>)[k] = v;
		}
	}
	const done = await call<LayoutInfo>('PATCH', `/api/layouts/${w.id}`, changes);
	if (!done) {
		void loadLayoutDoc(w.id);
		return null;
	}
	put(done);
	history.push({
		name,
		deletes,
		undo: async () => void (await call('PATCH', `/api/layouts/${w.id}`, undo)),
		redo: async () => void (await call('PATCH', `/api/layouts/${w.id}`, changes))
	}, into);
	return done;
}

/** A copy, named “… Copy”, as an asset only if it is. */
export function duplicateLayout(w: LayoutInfo): Promise<LayoutInfo | null> {
	return createLayout({ ...fields(w), name: newName('{name} Copy', { name: w.name }) }, t('Duplicate Layout'));
}

/** Delete a layout; undoing makes it again with the same id. Dashboards placing it say it's
    missing meanwhile. `name` names the step (a Page's, Delete Page). `first`: what's waited for
    before it's deleted, its uses taken out of what uses it (`sites/site-uses.ts`). */
export async function deleteLayout(w: LayoutInfo, name = t('Delete Layout'), first?: Promise<unknown>): Promise<boolean> {
	const into = history.into;
	const doc = { id: w.id, ...fields(w) };
	await first;
	const done = await call('DELETE', `/api/layouts/${w.id}`);
	if (!done) return false;
	forget(w.id);
	dropDraft(w.key);
	history.push({
		name,
		deletes: true,
		undo: async () => void (await call('POST', '/api/layouts', doc)),
		redo: async () => void (await call('DELETE', `/api/layouts/${w.id}`))
	}, into);
	return true;
}

// ── The Layout Editor ────────────────────────────────────────────────────────

export type LayoutTab = 'component' | 'data' | 'layout';

/** A Layout Editor area's state: the layout it shows, by key. */
export interface LayoutSpace extends Record<string, unknown> {
	layout: string | null;
	/** The selected component, shown in the sidebar. */
	selected: string | null;
	/** The others selected with it (app/picking.svelte.ts). */
	picked?: string[];
	/** The containers whose components the toolbar's list hides. */
	folded?: string[];
	/** A Layout's page shown, by id; its first while none is. */
	page?: string | null;
	/** A Layout's strip of pages shows, unless it's false. */
	strip?: boolean;
	/** A fixed-size page's zoom; null fits it in the view. */
	zoom?: number | null;
	/** A flowing page's width previewed at, by name (./flow-view.ts), null for the area's, and
	    its zoom, null fitting it. */
	width?: string | null;
	flow_zoom?: number | null;
	/** Edit: clicking selects; off, the controls work, as on a dashboard. */
	edit: boolean;
	toolbar: boolean;
	sidebar: boolean;
	tab: LayoutTab;
}

export const layoutSpace = (area: AreaLeaf) =>
	space<LayoutSpace>(area, 'layout', () => ({ layout: null, selected: null, edit: true, toolbar: true, sidebar: true, tab: 'component' }));

/** Show a layout in this workspace's Layout Editor, or one opened as Preferences › Interface
    says (docs/editors/window/editor-types.md#opening-editors). `back` names what the area showed,
    when it's taken over (a dashboard's New Widget). One just made (`made`) opens in Edit mode, as
    the Layout Editor's own New does, to be built. */
export async function showLayout(key: string, made = false): Promise<void> {
	const shown = areasOf('layout')[0];
	const a = shown ?? (await takeArea('layout'));
	if (!a) return;
	const s = layoutSpace(a);
	// An area taken over has Back to what it showed already; the layout its Layout Editor showed
	// before is Back only in an area showing it still.
	if (shown && s.layout && s.layout !== key) pushBack(a, findLayout(s.layout)?.name);
	flushEdits(s.layout);
	s.layout = key;
	s.selected = null;
	if (made) s.edit = true;
}

// ── A Widget area: one widget, shown (docs/editors/layout-editor/the-editor.md#a-widget-area) ──

/** A Widget area's state: the widget it shows and its parameters' values there, view state
    saved with the layout. */
export interface WidgetViewSpace extends Record<string, unknown> {
	widget: string | null;
	values: Record<string, unknown>;
	sidebar: boolean;
}

export const widgetViewSpace = (area: AreaLeaf) =>
	space<WidgetViewSpace>(area, 'widgetview', () => ({ widget: null, values: {}, sidebar: false }));

/** Show a widget in this workspace's Widget area, or one opened as Preferences › Interface
    says. */
export async function showWidgetView(key: string): Promise<void> {
	const a = areasOf('widgetview')[0] ?? (await takeArea('widgetview'));
	if (!a) return;
	const s = widgetViewSpace(a);
	if (s.widget !== key) s.values = {};
	s.widget = key;
}
