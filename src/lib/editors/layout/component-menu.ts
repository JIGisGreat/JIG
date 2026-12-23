/* What acts on a widget's selected components (docs/editors/layout-editor/the-editor.md):
   Add, Duplicate, Move Up and Down, Move In and Out, Hide and Show Hidden, Align, Flow and Place
   on a fixed-size page, and Delete, every selected at once. The same items are the toolbar's buttons and the
   right-click on a component, in its list or on the canvas. */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { componentItems } from './add-menu.ts';
import { showsWidget } from './components.ts';
import { openLayoutItem } from './layout-menu.ts';
import { nestable } from './nesting.ts';
import { onPage } from './page-marks.ts';
import { alignMenu } from '#lib/app/canvas/align.svelte.ts';
import { alignComponents, flowComponents, flowingCount, placeComponents, placedRoots } from './place-edits.ts';
import { canMove, indentComponents, moveComponents, outdentComponents, removeComponents, setVisible, subtree, type LayoutInfo } from './layouts.svelte.ts';

export interface ComponentActions {
	/** Add one of that type: inside the selected container, or after the selected component; a
	    Widget component showing `widget`. */
	add: (type: string, widget?: string) => void;
	/** Once the selected are deleted: `gone`, them and what was inside them. */
	removed: (gone: string[]) => void;
	/** Duplicate the selected, selecting the copies. */
	duplicate: () => void;
}

/** The items for `chosen` (the selected, in the tree's order), Add first. */
export function componentMenu(w: LayoutInfo, chosen: string[], on: ComponentActions): MenuButtonItem[] {
	const can = canMove(w.components, chosen);
	const any = chosen.length > 0;
	return [
		{ id: 'add', label: t('Add'), icon: 'lucide:plus', keys: t('Shift+A', null, 'key'), children: componentItems(on.add, nestable(w), onPage(w), w.type === 'web_template') },
		{ id: 'duplicate', label: t('Duplicate'), icon: 'lucide:copy', keys: t('Shift+D', null, 'key'), description: tip('With what’s inside it, right after it'), disabled: !any, onclick: on.duplicate },
		{ id: 'up', label: t('Move Up'), icon: 'lucide:arrow-up', separator: true, disabled: !can.up, onclick: () => void moveComponents(w, chosen, -1) },
		{ id: 'down', label: t('Move Down'), icon: 'lucide:arrow-down', disabled: !can.down, onclick: () => void moveComponents(w, chosen, 1) },
		{ id: 'in', label: t('Move In'), icon: 'lucide:indent-increase', description: tip('Into the container above'), disabled: !can.in, onclick: () => void indentComponents(w, chosen) },
		{ id: 'out', label: t('Move Out'), icon: 'lucide:indent-decrease', description: tip('Out of its container'), disabled: !can.out, onclick: () => void outdentComponents(w, chosen) },
		{ id: 'hide', label: t('Hide'), icon: 'lucide:eye-closed', keys: t('H', null, 'key'), separator: true, description: tip('Visible off: taking no room until shown'), disabled: !any, onclick: () => void setVisible(w, chosen) },
		{ id: 'reveal', label: t('Show Hidden'), icon: 'lucide:eye', keys: t('Alt+H', null, 'key'), description: tip('Every component hidden here shown again'), onclick: () => void setVisible(w, null) },
		...aligning(w, chosen),
		...opening(w, chosen),
		{
			id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', keys: t('X', null, 'key'), separator: true, description: tip('With what’s inside it'), disabled: !any,
			onclick: () => deleteComponents(w, chosen, on.removed)
		}
	];
}

/** Delete them, with what's inside them, as one step (X too). */
export function deleteComponents(w: LayoutInfo, ids: string[], removed: (gone: string[]) => void): void {
	const gone = new Set(ids.flatMap((id) => [...subtree(w.components, id)]));
	void removeComponents(w, [...ids]);
	removed([...gone]);
}

/** On a fixed-size page: Align, what's placed on it lined up, one with the page, or spaced; and
    Flow and Place, every selected at once (docs/editors/layout-editor/pages.md#placing-on-a-page).
    */
function aligning(w: LayoutInfo, chosen: string[]): MenuButtonItem[] {
	if (!w.page) return [];
	const n = placedRoots(w, chosen).length;
	const flowing = flowingCount(w, chosen);
	return [
		...(n ? [{ ...alignMenu(n, 1, (how) => alignComponents(w, chosen, how)), separator: true }] : []),
		{ id: 'flow', label: t('Flow in the Column'), icon: 'lucide:arrow-down-to-line', separator: !n, description: tip('Take their places away, so they flow in the page’s column under what has one'), disabled: !n, onclick: () => void flowComponents(w, chosen) },
		{ id: 'place', label: t('Place on the Page'), icon: 'lucide:move', description: tip('Give those that flow a place on the page'), disabled: !flowing, onclick: () => void placeComponents(w, chosen) }
	];
}

/** Open in Layout Editor, for one Widget or Repeat component showing a widget that's there. */
function opening(w: LayoutInfo, chosen: string[]): MenuButtonItem[] {
	const c = chosen.length === 1 ? w.components.find((x) => x.id === chosen[0]) : undefined;
	const key = c && showsWidget(c.type) ? c.widget : null;
	if (!key) return [];
	return [openLayoutItem(key)];
}
