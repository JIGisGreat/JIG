/* The Automations editor's Automation and View menus and a row's right-click: Run Now, Open Workflow,
   Duplicate, Enable or Disable, Share…, Add to and Remove from, and Delete; with several selected, what
   takes every one. What changes the editor's view is its own (`AutomationActions`). */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { areaMenu } from '#lib/app/area-menu.ts';
import { collectionItems } from '#lib/app/collections.svelte.ts';
import { askShare } from '#lib/app/exports.svelte.ts';
import { filtersItem } from '#lib/app/interface.svelte.ts';
import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { findAutomation, loadAutomations, runAutomation, type Automation } from './automations.svelte.ts';

export interface AutomationActions {
	/** The ids selected, and whether there are several. */
	chosen: () => string[];
	many: () => boolean;
	add: () => void;
	open: (a: Automation) => void;
	duplicate: (a: Automation) => void;
	toggle: (a: Automation) => void;
	remove: (a: Automation | undefined) => void;
	enableAll: (enabled: boolean) => void;
	removeAll: () => void;
}

export function rowItems(on: AutomationActions, a: Automation | undefined): MenuButtonItem[] {
	return [
		{ id: 'run', label: t('Run Now'), icon: 'lucide:play', disabled: !a, description: tip('Run it at once, enabled or not'), onclick: () => a && void runAutomation(a.id) },
		{ id: 'open', label: t('Open Workflow'), icon: 'lucide:external-link', disabled: !a?.target?.workflow, onclick: () => a && on.open(a) },
		{ id: 'duplicate', label: t('Duplicate'), icon: 'lucide:copy', separator: true, disabled: !a, onclick: () => a && on.duplicate(a) },
		{ id: 'enable', label: a?.enabled === false ? t('Enable') : t('Disable'), icon: a?.enabled === false ? 'lucide:toggle-right' : 'lucide:toggle-left', disabled: !a, onclick: () => a && on.toggle(a) },
		{ id: 'share', label: t('Share…'), icon: 'lucide:package', separator: true, disabled: !a, description: tip('Export it as a shared package, with the workflow or agent it runs'), onclick: () => a && askShare([`automation:${a.id}`]) },
		...(a ? collectionItems([`automation:${a.id}`], []) : []),
		{ id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', keys: t('X', null, 'key'), separator: true, disabled: !a, onclick: () => on.remove(a) }
	];
}

export function severalItems(on: AutomationActions): MenuButtonItem[] {
	const ids = on.chosen();
	const all = ids.map(findAutomation);
	return [
		{ id: 'enable', label: t('Enable'), icon: 'lucide:toggle-right', disabled: all.every((a) => a?.enabled), onclick: () => on.enableAll(true) },
		{ id: 'disable', label: t('Disable'), icon: 'lucide:toggle-left', disabled: all.every((a) => !a?.enabled), onclick: () => on.enableAll(false) },
		{ id: 'share', label: t('Share…'), icon: 'lucide:package', separator: true, description: tip('Export them as a shared package, with what they run'), onclick: () => askShare(ids.map((id) => `automation:${id}`)) },
		...collectionItems(ids.map((id) => `automation:${id}`), []),
		{ id: 'delete', label: t(['Delete {n} Automation', 'Delete {n} Automations'], { n: all.length }), icon: 'lucide:trash-2', keys: t('X', null, 'key'), separator: true, onclick: on.removeAll }
	];
}

/** The header's Automation menu: New, then the selection's items. */
export const automationItems = (on: AutomationActions, selected: Automation | undefined): MenuButtonItem[] => [
	{ id: 'new', label: t('New Automation'), icon: 'lucide:plus', onclick: on.add },
	...(on.many() ? severalItems(on) : rowItems(on, selected)).map((i, n) => (n === 0 ? { ...i, separator: true } : i))
];

/** The View menu: the sidebar, where the filters go, Refresh and the area's. */
export function viewItems(area: AreaLeaf, space: { sidebar: boolean }): MenuButtonItem[] {
	return [
		{ id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
		filtersItem(area),
		{ id: 'refresh', label: t('Refresh'), icon: 'lucide:refresh-cw', onclick: () => void loadAutomations() },
		{ id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
	];
}
