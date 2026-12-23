/* Area widgets (docs/editors/dashboard/placements.md#area-widgets): a placement that holds an area
   with an editor in it. Its editor (type, state per editor type, Editor Settings) is the
   placement's, so it's part of the dashboard: kept here for the session, shared by every area
   showing that dashboard, and saved with the dashboard as it changes, as the layout saves areas.
   It's view state, so it's never an undo step.

   Each area showing the dashboard gets its own leaf (its own id, so shortcuts and hovering go to
   one of them), reading and writing the one shared editor. Dashboards inside widgets nest, so a
   dashboard can show itself: grids deeper than `NESTED_DASHBOARDS` draw scaffolding instead.

   On a phone a widget's editor is the phone's own, a copy made from what's saved and never
   saved, so a phone never changes a dashboard (docs/editors/window/phone.md). */

import { getContext, setContext, untrack } from 'svelte';
import type { AreaLeaf, BackEntry, EditorSettings, EditorType, Space } from '#lib/app/layout.svelte.ts';
import type { Placement } from './dashboards.svelte.ts';

export interface PlacementArea {
	type: EditorType;
	spaces: Partial<Record<EditorType, Space>>;
	settings: Partial<Record<EditorType, EditorSettings>>;
}

/** What a new area widget shows. */
export const AREA_SOURCE = 'area';

/** How many dashboards deep widgets are drawn in full; deeper grids are scaffolding. */
export const NESTED_DASHBOARDS = 3;

/** Each area widget's editor, by `<dashboard id>/<placement id>`. */
const kept = $state<Record<string, PlacementArea>>({});

/** The phone's, by the same key: never written back to the dashboard. */
const on_phone = $state<Record<string, PlacementArea>>({});

const keyOf = (dashboard: string, placement: string) => `${dashboard}/${placement}`;

/** The placement's editor for the session, made from what's saved the first time: the phone's
    own when `phone`. Call from a component's setup, not while rendering. */
export function widgetEditor(dashboard: string, p: Placement, phone = false): PlacementArea {
	const key = keyOf(dashboard, p.id);
	const into = phone ? on_phone : kept;
	return untrack(() => {
		into[key] ??= { type: 'info', spaces: {}, settings: {}, ...structuredClone($state.snapshot(p.area) ?? {}) } as PlacementArea;
		return into[key];
	});
}

/** The editor as it is now, if it's been shown, for writing the placement back. */
export function keptEditor(dashboard: string, placement: string): PlacementArea | undefined {
	const k = kept[keyOf(dashboard, placement)];
	return k ? ($state.snapshot(k) as PlacementArea) : undefined;
}

/** The placement's editor as it is now: kept this session, else as saved. Safe while rendering:
    it makes nothing. */
export function shownEditor(dashboard: string, p: Placement): PlacementArea | null | undefined {
	return kept[keyOf(dashboard, p.id)] ?? p.area;
}

/** Every area widget's editor kept this session, shown now or not, the phone's too. */
export function keptEditors(): PlacementArea[] {
	return [...Object.values(kept), ...Object.values(on_phone)];
}

/** One area showing an area widget. Its type, state and settings are the shared editor's; Back
    is its own and lasts the session. */
export class WidgetArea implements AreaLeaf {
	readonly kind = 'area' as const;
	back = $state<BackEntry[] | undefined>();

	constructor(
		readonly id: string,
		private readonly editor: PlacementArea
	) {}

	get type(): EditorType {
		return this.editor.type;
	}
	set type(type: EditorType) {
		this.editor.type = type;
	}
	get spaces() {
		return this.editor.spaces;
	}
	set spaces(v) {
		this.editor.spaces = v;
	}
	get settings() {
		return this.editor.settings;
	}
	set settings(v) {
		this.editor.settings = v ?? {};
	}
}

/** JSON with keys in order, to tell whether two editors are the same. */
export function stable(v: unknown): string {
	return JSON.stringify(v, (_k, x) =>
		x && typeof x === 'object' && !Array.isArray(x) ? Object.fromEntries(Object.entries(x).sort(([a], [b]) => a.localeCompare(b))) : x
	);
}

// ── Nesting ──────────────────────────────────────────────────────────────────

const DEPTH = Symbol('dashboard depth');

/** How many dashboards the component is inside of (0 in a workspace's area). */
export function dashboardDepth(): number {
	return getContext<number | undefined>(DEPTH) ?? 0;
}

/** Inside a widget: what it shows is one dashboard deeper. */
export function nestDashboard(depth: number): void {
	setContext(DEPTH, depth);
}

const PHONE = Symbol('dashboard on a phone');

/** Whether the widget is on a phone: in a dashboard a phone's tab shows (`host`), or nested in a
    widget that is. Call from its setup; what's inside it is too. */
export function widgetOnPhone(host_apart: boolean): boolean {
	const on = (getContext<boolean | undefined>(PHONE) ?? false) || host_apart;
	if (on) setContext(PHONE, true);
	return on;
}

const VIEW_ONLY = Symbol('dashboard view only');

/** Whether the component is inside a view-only dashboard, whose nested ones are view-only too. */
export function insideViewOnly(): boolean {
	return getContext<boolean | undefined>(VIEW_ONLY) ?? false;
}

/** What a view-only dashboard's widgets show is view-only too. */
export function nestViewOnly(on: boolean): void {
	if (on) setContext(VIEW_ONLY, true);
}

/** Dragging an editor type from the dashboard's toolbar onto its grid. */
export const EDITOR_DRAG_TYPE = 'application/x-jig-editor';
