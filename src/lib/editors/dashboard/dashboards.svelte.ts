/* Dashboards (docs/editors/dashboard/README.md) as the Dashboard editor sees them: the list, each
   one shown in full (with what its workflow forms run), changes as undo steps and the background
   picture. Which dashboard Home shows is the Home area's state, saved with the layout. Reading them
   (./dashboard-loading.svelte.ts), placing (./placing.svelte.ts) and the forms' runs
   (./runs.svelte.ts) are re-exported from here. */

import { newName, t } from '#lib/i18n/i18n.svelte.ts';
import { engineCall } from '#lib/app/engine.svelte.ts';
import type { EffectLayer } from '#lib/app/appearance.svelte.ts';
import { space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { askFirst } from '#lib/app/asking.svelte.ts';
import type { InterfaceSocket, WidgetHints } from '#lib/graph/types.ts';
import type { PlacementArea } from './area-widgets.svelte.ts';
import type { Binding } from '#lib/graph/bindings.ts';
import type { WireAction } from './wires.ts';
import type { LogicNode } from './wiring-logic.ts';
import type { Missing } from '#lib/app/errors.ts';
import { change, inTurn, stepWrite } from './dashboard-revisions.ts';
import { forget, loadDashboard, own, put } from './dashboard-loading.svelte.ts';
import type { LayoutParameter } from '#lib/editors/layout/layouts.svelte.ts';

import { homeAsked, homeDashboard } from './dashboard-home.svelte.ts';

export { homeDashboard, setHome, showDashboard } from './dashboard-home.svelte.ts';
export { fitHeight, fitting, freeSpot, placeArea, placeWorkflow, placeWidget, removePlacement, saveWidgetArea, settle } from './placing.svelte.ts';
export {
	cancelForm, cancelResult, isGoing, outcomes, queuedBehind, results, resultOf, runEnded, runForm, runInto, tagged, together, type FormResult, type Place
} from './runs.svelte.ts';

export { loadDashboard, loadDashboards, own, reshaped, wrote } from './dashboard-loading.svelte.ts';

export const DASHBOARD_PREFIX = 'dashboard:';

export interface DashboardBackground {
	picture: string | null;
	/** 0–100 %. */
	dim: number;
	/** Pixels. */
	blur: number;
	/** Its effects, bottom to top, each layer's unset settings Preferences' (docs/editors/
	    window.md#effect-settings); null follows Preferences' for dashboards. */
	layers?: EffectLayer[] | null;
	/** What a dashboard saved before stacks set of each effect's settings, choosing no effect of
	    its own: given to Preferences' layers until it sets `layers`. */
	effects?: Record<string, unknown> | null;
}

/** What a workflow form runs: its workflow's interface, or why it's missing. */
export interface FormTarget extends Missing {
	key: string;
	name?: string;
	workflow?: { id: string; name: string };
	/** A data source's node, when it runs one
	 * (docs/editors/layout-editor/layout-document.md#a-node-as-a-data-source). */
	node?: string;
	inputs?: InterfaceSocket[];
	outputs?: InterfaceSocket[];
	/** How each input's widget looks, from the node it reaches (a menu's options, suggestions). */
	hints?: Record<string, WidgetHints>;
}

export type UpdateMode = 'manual' | 'load' | 'timer';

export interface Placement {
	id: string;
	/** A workflow's key (`lib:…`), `area` for an area widget, or a widget's key (`widget:…`). */
	source: string;
	x: number;
	y: number;
	w: number;
	h: number;
	title: string;
	/** A workflow form's input values, or a widget's parameter values, by id. */
	values: Record<string, unknown>;
	/** It shows its inputs as fields. */
	inputs: boolean;
	/** Its header shows outside Edit mode (not an area widget's, whose title decides). */
	header?: boolean;
	update: UpdateMode;
	/** Seconds, for `timer`. */
	every: number;
	/** Keep Results: a workflow form's last results kept past the session
	    (docs/editors/dashboard/placements.md#results). */
	keep_results?: boolean;
	/** Only from Get Dashboard, with `keep_results`: the results its last run kept. */
	kept?: KeptResults;
	/** An area widget's editor, as last saved (docs/editors/dashboard/placements.md#area-widgets). */
	area?: PlacementArea | null;
	/** Its inputs wired to other placements' outputs, by input id (./wires.ts). */
	bindings?: Record<string, Binding>;
	/** What its events do to placements. */
	actions?: WireAction[];
	/** Only from Get Dashboard, and not for area widgets: for a widget, its name or why it's
	    missing. */
	target?: FormTarget;
}

/** A form's last results, kept by the engine past the session: its outputs, and when (s). */
export interface KeptResults {
	outputs: Record<string, unknown>;
	at: number;
}

export interface DashboardInfo {
	key: string;
	id: string;
	type: 'dashboard';
	name: string;
	description: string;
	catalogue: string | null;
	icon: string | null;
	columns: number;
	row_height: number;
	/** Pixels between placements. */
	gap: number;
	placements: Placement[];
	background: DashboardBackground;
	/** Keep Author's State: a viewer's changes last their session (./author-state.svelte.ts). */
	keep_author: boolean;
	/** Its parameters, its placements' inputs bound to them (./params.svelte.ts). */
	parameters: LayoutParameter[];
	/** Its wiring's logic nodes (./wiring-logic.ts). */
	logic?: LogicNode[];
	asset: boolean;
	tags: string[];
	author: string;
	licence: string;
	copyright: string;
	/** Its preview picture, while it's an asset (docs/library/assets.md#previews). */
	preview?: string;
	folder: string;
	updated: string;
	/** What a change expects it still to be (./dashboard-revisions.ts). */
	revision?: string;
}

/** A Dashboard area's state. */
export interface DashboardSpace extends Record<string, unknown> {
	dashboard: string | null;
	edit: boolean;
	/** The selected placement (Edit mode). */
	selected: string | null;
	toolbar: boolean;
	sidebar: boolean;
	tab: 'widget' | 'dashboard';
	/** Edit mode's view: the grid, or its wires as nodes
	 * (docs/editors/dashboard/wiring.md#the-wiring-view). */
	view: 'grid' | 'wiring';
	/** Where the Wiring view's nodes were moved to, by dashboard id and placement id. */
	wiring: Record<string, Record<string, { x: number; y: number }>>;
	/** The toolbar's folded sections, by key (./dashboard-add.ts). */
	closed?: Record<string, boolean>;
	/** The shown dashboard's parameter values here, by parameter id (./params.svelte.ts). */
	params?: Record<string, unknown>;
	/** Shown to look at and use, never to change: a wall display's, which has no undo
	    (docs/editors/dashboard/wall-display.md). Set by the area's maker, never saved. */
	view_only?: boolean;
}

export const dashboardSpace = (area: AreaLeaf) =>
	space<DashboardSpace>(area, 'dashboard', () => ({ dashboard: null, edit: false, selected: null, toolbar: true, sidebar: false, tab: 'widget', view: 'grid', wiring: {} }));

export const MIN_EVERY = 10;

export const dashboards = $state<{ list: DashboardInfo[]; loaded: boolean; full: Record<string, DashboardInfo> }>({
	list: [],
	loaded: false,
	full: {}
});

export const dashboardId = (key: string | null | undefined) => (key ?? '').replace(DASHBOARD_PREFIX, '');

export const findDashboard = (key: string | null | undefined): DashboardInfo | undefined => {
	const id = dashboardId(key);
	return id ? (dashboards.full[id] ?? dashboards.list.find((d) => d.id === id)) : undefined;
};

async function call<T>(method: string, path: string, body?: unknown): Promise<T | null> {
	return engineCall<T>(method, path, body, { record: 'dashboards' });
}

// ── Changing them (each an undo step) ────────────────────────────────────────

export const strip = (p: Placement): Placement => {
	const { target: _t, kept: _k, ...rest } = $state.snapshot(p) as Placement;
	return rest;
};

/** A dashboard's document fields, as they're written back to undo a change. */
function fields(d: DashboardInfo): Record<string, unknown> {
	return {
		name: d.name,
		description: d.description ?? '',
		catalogue: d.catalogue ?? null,
		icon: d.icon ?? null,
		columns: d.columns,
		row_height: d.row_height,
		gap: d.gap,
		placements: d.placements.map(strip),
		keep_author: d.keep_author ?? false,
		parameters: JSON.parse(JSON.stringify(d.parameters ?? [])),
		logic: JSON.parse(JSON.stringify(d.logic ?? [])),
		background: $state.snapshot(d.background),
		asset: d.asset ? { author: d.author ?? '', licence: d.licence ?? '', copyright: d.copyright ?? '', tags: d.tags ?? [], preview: d.preview ?? '' } : null
	};
}

/** A dashboard as it was is put back with `restore`: its wires were saved before, so the engine
    checks them only for loops (docs/editors/dashboard/wiring.md#wires). */
const restore = { restore: true };

/** A new dashboard; undoing deletes it. */
export async function createDashboard(data: Record<string, unknown> = {}, name = t('New Dashboard')): Promise<DashboardInfo | null> {
	const made = await call<DashboardInfo>('POST', '/api/dashboards', { name: newName('Dashboard'), ...data });
	if (!made) return null;
	own(made);
	const doc = { id: made.id, ...fields(made) };
	history.push({
		name,
		undo: async () => void (await call('DELETE', `/api/dashboards/${made.id}`)),
		redo: async () => {
			const again = await call<DashboardInfo>('POST', '/api/dashboards', { ...doc, ...restore });
			if (again) own(again);
		}
	});
	return made;
}

/** Change a dashboard: its name and grid, its placements (the whole list), its background
    (merged). Shown at once; undoing puts back what it was. */
export async function updateDashboard(d: DashboardInfo, changes: Record<string, unknown>, name = t('Change Dashboard'), deletes = false): Promise<DashboardInfo | null> {
	const into = history.into;
	const before = fields(d);
	const undo: Record<string, unknown> = {};
	for (const k of Object.keys(changes)) {
		if (k in before) undo[k] = before[k];
		else undo[k] = (before.asset as Record<string, unknown> | null)?.[k];
	}
	// Shown before the engine answers, so a dragged widget stays where it was dropped.
	const shown = dashboards.full[d.id];
	if (shown && Array.isArray(changes.placements)) {
		const targets = new Map(shown.placements.map((p) => [p.source, p.target]));
		shown.placements = (changes.placements as Placement[]).map((p) => ({ ...p, target: targets.get(p.source) }));
	}
	const done = await inTurn(d.id, () => change(d.id, changes, dashboards.full[d.id]?.revision ?? d.revision));
	if (!done) {
		void loadDashboard(d.id);
		return null;
	}
	own(done);
	history.push({
		name,
		deletes,
		undo: () => stepWrite(d.id, { ...undo, ...restore }),
		redo: () => stepWrite(d.id, { ...changes, ...restore })
	}, into);
	return done;
}

/** Change a dashboard without a step of its own, finishing one already pushed: a widget's height
    fitted once it's placed (./placing.svelte.ts). */
export async function amendDashboard(d: DashboardInfo, changes: Record<string, unknown>): Promise<void> {
	const done = await inTurn(d.id, () => change(d.id, changes, dashboards.full[d.id]?.revision ?? d.revision));
	if (done) own(done);
	else void loadDashboard(d.id);
}

/** Change one placement, as a step named `name`. */
export function updatePlacement(d: DashboardInfo, id: string, change: Partial<Placement>, name = t('Change Widget')): Promise<DashboardInfo | null> {
	const placements = d.placements.map((p) => (p.id === id ? { ...strip(p), ...change } : strip(p)));
	return updateDashboard(d, { placements }, name);
}

/** Show a picture file behind the dashboard (null removes it). The engine copies it into the
    dashboard's folder; undoing shows the one before, which is kept there. */
export async function setDashboardPicture(d: DashboardInfo, path: string | null): Promise<DashboardInfo | null> {
	const was = d.background.picture ?? null;
	const done = await call<DashboardInfo>('PUT', `/api/dashboards/${d.id}/picture`, { path });
	if (!done) return null;
	own(done);
	const now = done.background.picture ?? null;
	history.push({
		name: path ? t('Set Background Picture') : t('Remove Background Picture'),
		undo: () => stepWrite(d.id, { background: { picture: was } }),
		redo: () => stepWrite(d.id, { background: { picture: now } })
	});
	return done;
}

export function pictureUrl(d: DashboardInfo | undefined): string | null {
	const name = d?.background.picture;
	return d && name ? `/api/dashboards/${encodeURIComponent(d.id)}/pictures/${encodeURIComponent(name)}` : null;
}

/** A copy, named “… Copy”, as an asset only if it is. Its picture is copied too. */
export async function duplicateDashboard(d: DashboardInfo): Promise<DashboardInfo | null> {
	const doc = fields(d);
	const made = await createDashboard(
		{ ...doc, ...restore, name: newName('{name} Copy', { name: d.name }), background: { ...(doc.background as DashboardBackground), picture: null } },
		t('Duplicate Dashboard')
	);
	if (!made || !d.background.picture) return made;
	const done = await call<DashboardInfo>('PUT', `/api/dashboards/${made.id}/picture`, { path: `${d.folder}/${d.background.picture}` });
	if (done) put(done);
	return done ?? made;
}

/** Delete a dashboard; undoing makes it again with the same id. `asked`: the caller has asked
    already (the Resource Manager), so Home's question isn't asked again. */
export async function deleteDashboard(d: DashboardInfo, asked = false): Promise<boolean> {
	// Taken before anything waits, so a delete among several is one step with them.
	const into = history.into;
	// Home's is asked about first: Home would have nothing to show (Undo covers the rest). Inside
	// `together`, as `mayDelete` is, the caller has asked.
	if (!asked && !into && d.key === homeDashboard() && !(await askFirst(homeAsked(d.name)))) return false;
	const doc = { id: d.id, ...fields(d) };
	const done = await call('DELETE', `/api/dashboards/${d.id}`);
	if (!done) return false;
	forget(d.id);
	history.push({
		name: t('Delete Dashboard'),
		deletes: true,
		undo: async () => {
			const made = await call<DashboardInfo>('POST', '/api/dashboards', { ...doc, ...restore });
			if (made) own(made);
		},
		redo: async () => void (await call('DELETE', `/api/dashboards/${d.id}`))
	}, into);
	return true;
}
