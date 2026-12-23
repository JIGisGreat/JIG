/* A list's sorting and columns, as Blender's File Browser has them: Sort By and Reverse are the
   editor's view options (docs/editors/window/toolbar-and-sidebar.md#view-options), a heading sorts
   by its column and again the other way, and View › Columns or a heading's right-click chooses
   which columns show, the name always, and Fit Column Widths. A column's edge sets its width, kept
   in the area at Resolution Scale 1 (`sizedColumns`, `keepWidths`). The File Browser's and the
   Resource Manager's lists; the Database editor's columns too. Their thumbnails' size is a view
   option too (`thumbnailSize`, the header's `ThumbnailSize.svelte`). */

import type { ListColumn } from '#lib/components/ListView.svelte';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { openContextMenu } from './context-menu.svelte.ts';
import { EDITORS, THUMBNAIL_SIZES } from './editors.ts';
import { keptPx, scaledPx, setView, viewFor } from './interface.svelte.ts';
import type { AreaLeaf } from './layout.svelte.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';

/** A heading's click: sort by its column, or the other way if the list already is. */
export function sortBy(area: AreaLeaf, sort: string, by: string): void {
	const reverse = !!viewFor(area).reverse;
	if (sort === by) setView(area, 'reverse', !reverse);
	else {
		setView(area, 'sort', by);
		if (reverse) setView(area, 'reverse', false);
	}
}

/** Which way a heading's column sorts the list, if it does. */
export const sortedBy = (area: AreaLeaf, sort: string, by: string): 'asc' | 'desc' | null =>
	sort === by ? (viewFor(area).reverse ? 'desc' : 'asc') : null;

/** The area's thumbnail size in pixels at Resolution Scale 1 (its `thumbnails` view option). */
export const thumbnailSize = (area: AreaLeaf): number => {
	const size = Number(viewFor(area).thumbnails);
	return (THUMBNAIL_SIZES as readonly number[]).includes(size) ? size : 64;
};

/** View › Sort By: the editor's Sort By choices, then Reverse. */
export function sortItems(area: AreaLeaf, sort: string): MenuButtonItem[] {
	const choices = EDITORS[area.type]?.view?.find((o) => o.key === 'sort')?.choices ?? [];
	const reverse = !!viewFor(area).reverse;
	return [
		...choices.map((c) => ({ id: `sort:${c.value}`, label: c.label, checked: sort === c.value, onclick: () => setView(area, 'sort', c.value) })),
		{ id: 'reverse', label: t('Reverse'), separator: true, checked: reverse, onclick: () => setView(area, 'reverse', !reverse) }
	];
}

/** View › Columns, and a heading's right-click: the columns after the one that always shows
    (`always`, the name unless given; null if none does), each on or off. `extra` goes after
    Show All Columns (the Database editor's Fit Column Widths). */
export function columnItems<K extends string>(
	columns: readonly { key: K; label: string }[],
	hidden: K[],
	onchange: (hidden: K[]) => void,
	{ always = { key: 'name', label: t('Name') }, extra = [] }: { always?: { key: string; label: string } | null; extra?: MenuButtonItem[] } = {}
): MenuButtonItem[] {
	const toggles = columns.map((c) => {
		const shown = !hidden.includes(c.key);
		return { id: `column:${c.key}`, label: c.label, checked: shown, onclick: () => onchange(shown ? [...hidden, c.key] : hidden.filter((k) => k !== c.key)) };
	});
	const first = always ? [{ id: `column:${always.key}`, label: always.label, checked: true, disabled: true, description: tip('{column} always shows', { column: always.label }) }, ...toggles] : toggles;
	return [
		{ id: 'show-all', label: t('Show All Columns'), disabled: !hidden.length, onclick: () => onchange([]) },
		...extra,
		...first.map((item, i) => (i === 0 ? { ...item, separator: true } : item))
	];
}

/** A heading's right-click: the columns menu. */
export function columnsMenu(e: MouseEvent, items: MenuButtonItem[]): void {
	e.preventDefault();
	e.stopPropagation();
	openContextMenu(e.clientX, e.clientY, items, t('Columns'));

}

/** A list's columns at the widths kept for them, the rest at their own. */
export const sizedColumns = <C extends ListColumn>(columns: C[], widths: Record<string, number> = {}): C[] =>
	columns.map((c) => (widths[c.key] ? { ...c, width: `${scaledPx(widths[c.key])}px` } : c));

/** Kept widths with these columns' widths on screen (ListView's `onresize`, `fitWidths`) set. */
export function keepWidths(widths: Record<string, number> = {}, set: Record<string, number>): Record<string, number> {
	const kept = { ...widths };
	for (const [key, px] of Object.entries(set)) kept[key] = keptPx(px);
	return kept;
}

/** Columns › Fit Column Widths, for a ListView: each column as wide as what it holds. */
export const fitItem = (onclick: () => void): MenuButtonItem => ({
	id: 'fit',
	label: t('Fit Column Widths'),
	description: tip('Each column as wide as what it holds'),
	onclick
});
