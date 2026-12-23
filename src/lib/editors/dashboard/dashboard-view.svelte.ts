/* One Dashboard editor's state (docs/editors/dashboard/README.md): the dashboard shown and what
   acts on it, placing workflows, widgets and editors on it, and its background as it's drawn while
   dragged numbers settle. DashboardEditor.svelte makes one per area; its menus and keys are in
   `dashboard-menus.ts`. */

import { addLogic } from './logic-edits.ts';
import { newName, t } from '#lib/i18n/i18n.svelte.ts';
import { asLayers, backgroundFor, layeredStack, oldEffects, oldLayers, type Backdrop, type EffectLayer } from '#lib/app/appearance.svelte.ts';
import { backgroundUrl } from '#lib/app/picture-urls.ts';
import { isApart, isHomeArea, layout, shownAreas, type AreaLeaf, type EditorType } from '#lib/app/layout.svelte.ts';
import { onPhone } from '#lib/app/phone/phone.svelte.ts';
import { allResources } from '#lib/editors/assets/resources.svelte.ts';
import { refreshLibrary } from '#lib/editors/assets/library.svelte.ts';
import { refreshSaved } from '#lib/graph/workflow.svelte.ts';
import { createLayout, isWidget, loadLayouts, refreshScope, showLayout, layouts, LAYOUT_PREFIX, type LayoutInfo } from '#lib/editors/layout/layouts.svelte.ts';
import {
	createDashboard, dashboards, dashboardSpace, deleteDashboard, duplicateDashboard, findDashboard, homeDashboard, loadDashboards,
	pictureUrl, placeArea, placeWidget, placeWorkflow, runForm, together, updateDashboard, type DashboardInfo, type DashboardSpace
} from './dashboards.svelte.ts';
import { insideViewOnly } from './area-widgets.svelte.ts';

/** What the background's fields and the grid's numbers hold while they settle. */
type Draft = { dim?: number; blur?: number; layers?: EffectLayer[] | null; columns?: number; row_height?: number; gap?: number };

/** A view-only dashboard's state: never in Edit mode, read as off without writing it, since it
    can be an area widget's, saved with its dashboard (docs/editors/window/phone.md). */
function neverEditing(space: DashboardSpace): DashboardSpace {
	return new Proxy(space, {
		get: (to, key) => (key === 'edit' ? false : Reflect.get(to, key)),
		set: (to, key, value) => {
			if (key !== 'edit') Reflect.set(to, key, value);
			return true;
		}
	});
}

export class DashboardView {
	readonly #area: AreaLeaf;
	readonly #space: DashboardSpace;

	get area(): AreaLeaf {
		return this.#area;
	}

	/** The area's state for the Dashboard editor, kept with the layout. */
	get space(): DashboardSpace {
		return this.#space;
	}

	/** Looked at and used, never changed: no Edit mode, and nothing that changes the dashboard
	    (a wall display's, docs/editors/dashboard/wall-display.md, and any nested in it), and every
	    dashboard on a phone, whose grid is edited on a desktop (docs/editors/window/phone.md). */
	readonly view_only: boolean;

	constructor(area: AreaLeaf) {
		this.#area = area;
		const space = dashboardSpace(area);
		this.view_only = !!space.view_only || insideViewOnly() || isApart(area.id);
		this.#space = this.view_only ? neverEditing(space) : space;
		void loadDashboards();
		void loadLayouts();
		void refreshLibrary();
		void refreshSaved();
	}

	home = $derived(isHomeArea(this.area.id));
	shown = $derived(this.space.dashboard ? dashboards.full[this.space.dashboard.replace('dashboard:', '')] : undefined);
	listed = $derived(findDashboard(this.space.dashboard));
	selected = $derived(this.shown?.placements.find((p) => p.id === this.space.selected));
	// Placements are selected in Edit mode, so the Widget tab is its (c718).
	tab = $derived(this.space.edit && this.shown ? this.space.tab : 'dashboard');

	// ── Actions ──────────────────────────────────────────────────────────────

	/** Edit mode on or off; never on in a view-only dashboard. */
	setEdit(on: boolean): void {
		this.space.edit = on && !this.view_only;
	}

	show(key: string): void {
		this.space.dashboard = key;
		this.space.selected = null;
	}

	async add(): Promise<void> {
		// Home's first (or one made for Home after its own was deleted) is called Home.
		const made = await createDashboard({ name: this.home && !findDashboard(homeDashboard()) ? newName('Home') : newName('Dashboard') });
		if (!made) return;
		this.show(made.key);
		this.setEdit(true);
	}

	async duplicate(d: DashboardInfo): Promise<void> {
		const made = await duplicateDashboard(d);
		if (made) this.show(made.key);
	}

	async remove(d: DashboardInfo): Promise<void> {
		if (!(await deleteDashboard(d))) return;
		if (this.space.dashboard === d.key) this.space.dashboard = null;
	}

	/** Run every form and widget again; their runs end in one toast. */
	refreshAll(d: DashboardInfo): void {
		together(() => {
			for (const p of d.placements) {
				if (p.source.startsWith(LAYOUT_PREFIX)) refreshScope(`${d.id}/${p.id}`);
				else if (p.target && !p.target.missing) void runForm(d, p);
			}
		});
	}

	commitText(d: DashboardInfo, k: 'name' | 'description', value: string, name: string): void {
		if (value.trim() !== (d[k] ?? '').trim()) void updateDashboard(d, { [k]: value }, name);
	}

	// ── Placing ──────────────────────────────────────────────────────────────

	/** Workflows that can be placed: saved ones, asset or not, assets first. */
	placeable = $derived(
		allResources()
			.filter((r) => r.kind === 'workflow' && r.workflow?.saved && !r.unsaved)
			.sort((a, b) => Number(b.asset) - Number(a.asset) || a.name.localeCompare(b.name))
	);

	/** Widgets offered for placing: every widget, asset or not, as workflows are; Add lists the
	    assets first, then the user's others, by name. */
	widgets = $derived(layouts.list.filter((w) => isWidget(w)).sort((a, b) => a.name.localeCompare(b.name)));

	async place(key: string): Promise<void> {
		if (!this.shown) return;
		const id = await placeWorkflow(this.shown, key);
		if (id) this.placed(id);
	}

	async placeWidget(w: LayoutInfo): Promise<void> {
		if (!this.shown) return;
		const id = await placeWidget(this.shown, w.key, w);
		if (id) this.placed(id);
	}

	/** New Widget: made, placed where there's room and opened in a Layout Editor (Back, or Done
	    in the pop-up, returns here, where it already is). From Home, whose area can't be swapped,
	    in a workspace with a Layout Editor (Layouts), not a cramped pop-up, when there's one. */
	async newWidget(): Promise<void> {
		const d = this.shown;
		if (!d) return;
		const made = await createLayout();
		if (!made) return;
		const id = await placeWidget(d, made.key, made);
		if (id) this.placed(id);
		const editing = this.home && !onPhone() ? layout.workspaces.find((w) => !w.home && shownAreas(w).some((a) => a.type === 'layout')) : undefined;
		if (editing) layout.active = editing.id;
		void showLayout(made.key, true);
	}

	async placeEditor(type: EditorType): Promise<void> {
		if (!this.shown) return;
		const id = await placeArea(this.shown, type);
		if (id) this.placed(id);
	}

	/** The Add menu while it's open: centred on a point (Shift+A, at the pointer), or under the
	    header's Add. */
	add_menu = $state<{ x: number; y: number; owner?: HTMLElement } | null>(null);
	/** Where the pointer last was over the editor, for Shift+A. */
	pointer = { x: 0, y: 0 };

	openAdd(owner?: HTMLElement): void {
		if (!this.shown || !this.space.edit) return;
		const b = owner?.getBoundingClientRect();
		this.add_menu = b ? { x: b.left, y: b.bottom + 2, owner } : { ...this.pointer };
	}

	/** The placement just placed, which the grid scrolls to and outlines, wherever it landed. */
	revealed = $state<string | null>(null);

	placed(id: string): void {
		this.setEdit(true);
		this.space.selected = id;
		this.revealed = id;
	}

	/** Where the Wiring view's middle is, while it's shown, for a logic node added. */
	wiringCentre: (() => { x: number; y: number }) | null = null;

	/** View › Arrange while the Wiring view is shown: its nodes laid out from the wires again. */
	arrangeWiring: (() => void) | null = null;

	/** Add a logic node (docs/editors/dashboard/wiring.md#logic-in-the-wiring), shown in the Wiring
	    view, in its middle, clear of the nodes there. */
	async addLogic(type: string): Promise<void> {
		const d = this.shown;
		if (!d) return;
		const at = this.wiringCentre?.();
		const id = await addLogic(d, type);
		if (!id) return;
		this.space.view = 'wiring';
		if (at) this.space.wiring = { ...this.space.wiring, [d.id]: { ...this.space.wiring[d.id], [id]: { x: Math.round(at.x), y: Math.round(at.y) } } };
		this.placed(id);
	}

	// ── Background ───────────────────────────────────────────────────────────

	bg = $derived(this.shown?.background);
	// The background is the dashboard's, so it looks the same in every area; what it doesn't set
	// is Preferences' for dashboards. Areas have no Background of their own here (e295).
	prefs = $derived(backgroundFor('dashboard'));
	picture = $derived(pictureUrl(this.shown));

	// Dragged numbers (and colours) change on every move: show them at once, save once they settle.
	draft = $state<Draft>({});
	#timer: ReturnType<typeof setTimeout> | undefined;

	settleNumber(k: 'columns' | 'row_height' | 'gap', v: number, name: string): void {
		this.settle({ [k]: Math.round(v) }, name);
	}

	settle(changes: Draft, name: string): void {
		this.draft = { ...this.draft, ...changes };
		clearTimeout(this.#timer);
		const d = this.shown;
		this.#timer = setTimeout(() => {
			const now = this.draft;
			this.draft = {};
			if (!d) return;
			const { dim, blur, layers, ...grid } = now;
			const background = {
				...(dim !== undefined ? { dim } : {}),
				...(blur !== undefined ? { blur } : {}),
				...(layers !== undefined ? { layers } : {})
			};
			void updateDashboard(d, { ...grid, ...(Object.keys(background).length ? { background } : {}) }, name);
		}, 500);
	}

	dim = $derived(this.draft.dim ?? this.bg?.dim ?? 50);
	blur = $derived(this.draft.blur ?? this.bg?.blur ?? 0);
	// The dashboard's own effects, its layers following Preferences'; none set follows them, with
	// the settings one saved before stacks gave them.
	own_layers = $derived.by(() => {
		if (this.draft.layers !== undefined) return this.draft.layers ? asLayers(this.draft.layers) : undefined;
		const l = this.bg?.layers;
		return l ? asLayers(l) : oldLayers(this.prefs.layers, oldEffects(this.bg?.effects));
	});
	#layers = $derived(layeredStack(this.prefs.layers, this.own_layers));
	backdrop = $derived<Backdrop>(
		this.picture ? { picture: this.picture, dim: this.dim, blur: this.blur, layers: this.#layers }
		: { ...this.prefs, picture: backgroundUrl(this.prefs.picture), layers: this.#layers }
	);

	setLayers(layers: EffectLayer[] | undefined): void {
		this.settle({ layers: layers ?? null }, t('Change Background'));
	}
}
