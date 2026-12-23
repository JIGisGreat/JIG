/* The Dashboard editor's menus and keys: the dashboards' browser, Dashboard, View, Edit mode's Add,
   a placement's right-click, and the area's shortcuts, for one DashboardView. A view-only one's
   (a wall display's) offer nothing that changes the dashboard. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { BrowserEntry, BrowserMenu } from '#lib/components/data-block-browser.ts';
import { byName, latest, savedAt } from '#lib/app/browser-entries.ts';
import { cataloguePath } from '#lib/editors/assets/library.svelte.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { areaMenu } from '#lib/app/area-menu.ts';
import { layout } from '#lib/app/layout.svelte.ts';
import { typing } from '#lib/app/undo.svelte.ts';
import { dashboardResource } from '#lib/editors/assets/resources.svelte.ts';
import { assetItems, resourceTarget } from '#lib/editors/assets/asset-target.ts';
import { findLayout, refreshScope, showLayout, LAYOUT_PREFIX } from '#lib/editors/layout/layouts.svelte.ts';
import { showWorkflow } from '#lib/graph/show-workflow.ts';
import { AREA_SOURCE } from './area-widgets.svelte.ts';
import { addItems } from './dashboard-add.ts';
import { removeLogic } from './logic-edits.ts';
import type { DashboardView } from './dashboard-view.svelte.ts';
import { dashboards, fitHeight, homeDashboard, removePlacement, runForm, setHome, type DashboardInfo, type Placement } from './dashboards.svelte.ts';
import { hasSources } from '#lib/editors/layout/nesting.ts';
import { overlayOpen } from '#lib/utils/overlay_open.ts';

/** Blender's ID browser, as a mega menu (docs/editors/dashboard/dashboards.md): New Dashboard;
    Recent, the last saved; All by catalogue; and Assets. */
export function browseMenu(dv: DashboardView): BrowserMenu {
	const homeKey = homeDashboard();
	const entry = (d: DashboardInfo): BrowserEntry => ({
		id: d.id,
		label: d.name,
		icon: d.key === homeKey ? 'lucide:house' : d.icon || 'lucide:layout-dashboard',
		description: d.description || undefined,
		checked: d.key === dv.space.dashboard,
		catalogue: cataloguePath(d.catalogue),
		saved: savedAt(d.updated),
		onclick: () => dv.show(d.key),
		context: () => row_items(dv, d)
	});
	const all = byName(dashboards.list.map(entry));
	const byId = new Map(all.map((e) => [e.id, e]));
	return {
		create: [{ id: 'new', label: t('New Dashboard'), icon: 'lucide:plus', description: tip('An empty dashboard'), onclick: () => void dv.add() }],
		recent: latest(dashboards.list, (d) => d.updated).map((d) => byId.get(d.id)!),
		all,
		assets: dashboards.list.filter((d) => d.asset).map((d) => byId.get(d.id)!)
	};
}

/** What acts on one dashboard: the Dashboard menu's for the one shown, and the browser's
    right-click for any. */
function row_items(dv: DashboardView, d: DashboardInfo | undefined): MenuButtonItem[] {
	const isHome = !!d && homeDashboard() === d.key;
	return [
		{ id: 'duplicate', label: t('Duplicate'), icon: 'lucide:copy', disabled: !d, onclick: () => d && void dv.duplicate(d) },
		{
			id: 'home',
			label: t('Set as Home'),
			icon: 'lucide:house',
			checked: isHome,
			disabled: !d || isHome,
			description: tip('Show it on the Home tab'),
			onclick: () => d && setHome(d.key)
		},
		{
			id: 'wall',
			label: t('Open as Wall Display'),
			icon: 'lucide:monitor',
			disabled: !d,
			description: tip('In a new tab, alone and full screen, the screen kept awake: anyone at it uses it as you, but can’t change it'),
			onclick: () => d && openWall(d)
		},
		...assetItems(d && resourceTarget(dashboardResource(d)), { separator: true }),
		{ id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', separator: true, disabled: !d, description: tip('Undo brings it back'), onclick: () => d && void dv.remove(d) }
	];
}

/** A wall display of the dashboard, `/full/<id>`, in a tab of its own
 * (docs/editors/dashboard/wall-display.md). */
function openWall(d: DashboardInfo): void {
	window.open(`/full/${encodeURIComponent(d.id)}`, '_blank', 'noopener');
}

function view_items(dv: DashboardView): MenuButtonItem[] {
	const { space, shown } = dv;
	const refresh: MenuButtonItem = { id: 'refresh', label: t('Refresh All'), icon: 'lucide:refresh-cw', keys: t('Ctrl+R', null, 'key'), disabled: !shown?.placements.length, onclick: () => shown && dv.refreshAll(shown) };
	const sidebar: MenuButtonItem = { id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) };
	if (dv.view_only) return [refresh, { ...sidebar, separator: true }];
	return [
		{ id: 'edit', label: t('Edit Mode'), keys: t('E', null, 'key'), checked: space.edit, disabled: !shown, onclick: () => dv.setEdit(!space.edit) },
		{ id: 'wiring', label: t('Wiring'), icon: 'lucide:cable', checked: space.edit && space.view === 'wiring', disabled: !space.edit || !shown, description: tip('The widgets as nodes and their wires as links, in Edit mode'), onclick: () => (space.view = space.view === 'wiring' ? 'grid' : 'wiring') },
		{ id: 'arrange', label: t('Arrange'), icon: 'lucide:network', disabled: !space.edit || space.view !== 'wiring' || !shown, description: tip('Lay the nodes out again from what feeds what, as the view opens'), onclick: () => dv.arrangeWiring?.() },
		refresh,
		// The toolbar is Edit mode's: outside it, it's off and can't be turned on (144a).
		{ id: 'toolbar', label: t('Toolbar'), keys: t('T', null, 'key'), separator: true, checked: space.edit && space.toolbar, disabled: !space.edit, onclick: () => (space.toolbar = !space.toolbar) },
		sidebar,
		{ id: 'area', label: t('Area'), separator: true, children: areaMenu(dv.area.id) }
	];
}

// Home's header has only what applies there: what Home shows is chosen in its sidebar, in
// Preferences › Interface, or with Set as Home elsewhere (docs/editors/dashboard/home.md).
export const headerMenus = (dv: DashboardView) => [
	...(dv.home || dv.view_only ? [] : [{ id: 'dashboard', label: t('Dashboard'), items: (): MenuButtonItem[] => [{ id: 'new', label: t('New Dashboard'), icon: 'lucide:plus', onclick: () => void dv.add() }, ...row_items(dv, dv.shown)] }]),
	{ id: 'view', label: t('View'), items: () => view_items(dv) },
	...(dv.space.edit ? [{ id: 'add', label: t('Add'), items: () => addItems(dv), disabled: !dv.shown, open: (button: HTMLElement) => dv.openAdd(button) }] : [])
];

/** A placement's settings are Edit mode's Widget tab, with it selected (c718). */
function widget_settings(dv: DashboardView, p: Placement) {
	const { space } = dv;
	dv.setEdit(true);
	space.sidebar = true;
	space.tab = 'widget';
	space.selected = p.id;
}

/** A placement's right-click; a view-only dashboard's has only Run or Refresh, since it has no
    window to open an editor in either. */
export function placementItems(dv: DashboardView, p: Placement): MenuButtonItem[] {
	const { shown, space } = dv;
	if (dv.view_only) return placementUse(dv, p);
	const settings = { id: 'settings', label: t('Widget Settings'), icon: 'lucide:sliders-horizontal', onclick: () => widget_settings(dv, p) };
	const remove = { id: 'remove', label: t('Remove'), icon: 'lucide:trash-2', keys: space.edit ? t('X', null, 'key') : undefined, separator: true, onclick: () => shown && void removePlacement(shown, p.id) };
	if (p.source.startsWith(LAYOUT_PREFIX)) {
		return [
			...placementUse(dv, p),
			{ id: 'open', label: t('Open in Layout Editor'), icon: 'lucide:external-link', disabled: !findLayout(p.source), onclick: () => void showLayout(p.source) },
			{
				id: 'fit',
				label: t('Fit Height'),
				icon: 'lucide:fold-vertical',
				description: tip('The rows it needs to show all of it at its width'),
				disabled: !findLayout(p.source),
				onclick: () => shown && fitHeight(shown, p.id)
			},
			settings,
			remove
		];
	}
	if (p.source === AREA_SOURCE) return [settings, remove];
	return [
		...placementUse(dv, p),
		{ id: 'open', label: t('Open in Node Editor'), icon: 'lucide:external-link', disabled: !p.target?.workflow, onclick: () => p.target?.workflow && void showWorkflow(p.target.workflow.id) },
		settings,
		remove
	];
}

/** What uses a placement: a widget's Refresh, a form's Run; nothing for an area widget. */
function placementUse(dv: DashboardView, p: Placement): MenuButtonItem[] {
	const { shown } = dv;
	if (p.source.startsWith(LAYOUT_PREFIX)) {
		return [{ id: 'refresh', label: t('Refresh'), icon: 'lucide:refresh-cw', disabled: !hasSources(findLayout(p.source)), onclick: () => shown && refreshScope(`${shown.id}/${p.id}`) }];
	}
	if (p.source === AREA_SOURCE) return [];
	return [{ id: 'run', label: t('Run'), icon: 'lucide:play', disabled: !!p.target?.missing, onclick: () => shown && void runForm(shown, p) }];
}

// ── Keys ─────────────────────────────────────────────────────────────────

export function keydown(dv: DashboardView, e: KeyboardEvent): void {
	if (layout.hovered !== dv.area.id || typing(e) || e.altKey) return;
	const { space, shown, selected } = dv;
	const key = e.key.toLowerCase();
	if ((e.ctrlKey || e.metaKey) && key === 'r' && !e.shiftKey) {
		if (shown) dv.refreshAll(shown);
	} else if (e.ctrlKey || e.metaKey) return;
	else if (key === 'e' && shown && !dv.view_only) dv.setEdit(!space.edit);
	else if (key === 'n') space.sidebar = !space.sidebar;
	else if (key === 't' && space.edit) space.toolbar = !space.toolbar;
	else if (key === 'a' && e.shiftKey && space.edit && shown && !overlayOpen()) dv.openAdd();
	else if ((key === 'x' || key === 'delete') && space.edit && shown && selected) void removePlacement(shown, selected.id);
	else if ((key === 'x' || key === 'delete') && space.edit && shown && shown.logic?.some((n) => n.id === space.selected)) void removeLogic(shown, space.selected!);
	else if (key === 'escape' && space.edit && !overlayOpen()) space.edit = false;
	else return;
	e.preventDefault();
}
