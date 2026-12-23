/* What a dashboard's Add offers (docs/editors/dashboard/dashboards.md#layout), one list for
   Shift+A's and the header's mega menu (`DashboardAddMenu.svelte`) and the toolbar's sections
   (`DashboardTools.svelte`): Widgets (New Widget, then assets, then the user's others), Workflows
   (assets, then the others) and Editors, in the window's groups (`editorMenu`, as the Editor Type
   menu lists them). Each is placed where there's room when picked, or where it's dropped when dragged from the
   toolbar. Logic is the wiring's logic nodes, added in the Wiring view and never dragged onto the
   grid. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { PopupMenuItem } from '#lib/components/popup-menu.ts';
import type { AddSection } from '#lib/app/AddList.svelte';
import { editorMenu } from '#lib/app/editor-groups.ts';
import { ASSET_DRAG_TYPE } from '#lib/editors/assets/library.svelte.ts';
import type { Resource } from '#lib/editors/assets/resources.svelte.ts';
import type { LayoutInfo } from '#lib/editors/layout/layouts.svelte.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { EDITOR_DRAG_TYPE } from './area-widgets.svelte.ts';
import type { DashboardView } from './dashboard-view.svelte.ts';
import { nodeDef } from '#lib/graph/registry.svelte.ts';
import { LOGIC_TYPES } from './wiring-logic.ts';

const NEW_WIDGET = 'new-widget';
const EDITORS = 'editors';
const LOGIC = 'logic';

export function addItems(dv: DashboardView): MenuButtonItem[] {
	const workflow = (r: Resource): MenuButtonItem => ({
		id: r.key,
		label: r.name,
		icon: r.icon,
		description: r.description || undefined,
		onclick: () => void dv.place(r.key)
	});
	const workflows = [
		{ id: 'assets', label: t('Assets'), children: dv.placeable.filter((r) => r.asset).map(workflow) },
		{ id: 'others', label: t('Others'), children: dv.placeable.filter((r) => !r.asset).map(workflow) }
	].filter((m) => m.children.length);
	const widget = (w: LayoutInfo): MenuButtonItem => ({
		id: w.key,
		label: w.name,
		icon: w.icon || 'lucide:app-window',
		description: w.description || undefined,
		onclick: () => void dv.placeWidget(w)
	});
	const widgets = [
		{ id: 'assets', label: t('Assets'), children: dv.widgets.filter((w) => w.asset).map(widget) },
		{ id: 'others', label: t('Others'), children: dv.widgets.filter((w) => !w.asset).map(widget) }
	].filter((m) => m.children.length);
	return [
		{
			id: 'widgets',
			label: t('Widgets'),
			icon: 'lucide:app-window-mac',
			children: [
				{
					id: NEW_WIDGET,
					label: t('New Widget'),
					icon: 'lucide:plus',
					description: tip('Make a widget, place it here and open it in the Layout Editor'),
					onclick: () => void dv.newWidget()
				},
				...widgets
			]
		},
		{ id: 'workflows', label: t('Workflows'), icon: 'lucide:workflow', children: workflows },
		{ id: EDITORS, label: t('Editors'), icon: 'lucide:app-window', children: editorMenu((e) => void dv.placeEditor(e.type)) },
		{
			id: LOGIC,
			label: t('Logic'),
			icon: 'lucide:split',
			children: LOGIC_TYPES.flatMap((type): MenuButtonItem[] => {
				const def = nodeDef(type);
				return def ? [{ id: type, label: t.node(def.label, undefined, def.label_context), icon: 'lucide:split', description: tip.node(def.description), onclick: () => void dv.addLogic(type) }] : [];
			})
		}
	];
}

/** The toolbar's sections: a tab's own items as one, titled by it, and each of its submenus as
    another ("Editors › Build"), each folded by its ids. */
export function addSections(items: MenuButtonItem[]): AddSection[] {
	const out: AddSection[] = [];
	for (const tab of items) {
		const own = (tab.children ?? []).filter((c) => !c.children);
		if (own.length) out.push({ key: tab.id, title: tab.label, entries: own });
		for (const sub of (tab.children ?? []).filter((c) => c.children?.length)) {
			out.push({ key: `${tab.id}/${sub.id}`, title: `${tab.label} › ${sub.label}`, entries: sub.children! });
		}
	}
	return out;
}

/** What dragging an entry of a section carries, as the grid takes it (`grid-placing.ts`): an editor
    type, or a widget's or workflow's key; New Widget isn't dragged. */
export function dragType(section: string, entry: PopupMenuItem): string {
	if (section.startsWith(`${EDITORS}/`)) return EDITOR_DRAG_TYPE;
	if (section === LOGIC) return '';
	return entry.id === NEW_WIDGET ? '' : ASSET_DRAG_TYPE;
}
