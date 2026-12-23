/* What the Sites editor's lists do to their rows in place, for one SitesView: renaming one where
   it's listed (F2, or Rename in its right-click: a Page's layout, a post's record, a tag in every
   post), dragging Pages among their siblings to set their Order
   (docs/editors/sites/list-and-sidebar.md#order), and the lists' columns' widths, kept per area and
   view as the File Browser's are. */

import type { ListColumn } from '#lib/components/ListView.svelte';
import { keepWidths, sizedColumns } from '#lib/app/list-view.ts';
import { setView } from '#lib/app/interface.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { findLayout, updateLayout } from '../layout/layouts.svelte.ts';
import { reordered } from './page-tree.ts';
import { renamePost, renameTag } from './site-posts.svelte.ts';
import { orderOf, sortRows, type SiteRow } from './site-rows.ts';
import { setPageOrder } from './sites.svelte.ts';
import type { SitesView } from './sites-view.svelte.ts';

/** What a drag of a Page carries: its row's key. */
export const PAGE_DRAG_TYPE = 'application/x-jig-site-page';

/** Whether a row can be renamed where it's listed: a Page (not one another site has as its
    own), a post, a tag. */
export const renamable = (r: SiteRow | undefined): boolean => !!r && ((r.kind === 'page' && !r.page?.elsewhere) || r.kind === 'post');

/** The row shown (or the one given) made ready to rename: its name in a field in its place. */
export function startRename(sv: SitesView, key: string | null = sv.space.selected): void {
	if (!key || sv.space.writing) return;
	const tag = sv.view === 'tags' ? sv.tags.find((r) => r.key === key) : undefined;
	const row = sv.view === 'pages' || sv.view === 'posts' ? sv.all.find((r) => r.key === key) : undefined;
	if (!tag && !renamable(row)) return;
	sv.new_name = tag?.tag ?? (row ? sv.title(row) : '');
	sv.renaming = key;
}

/** What's typed sent: a Page's layout renamed, a post's title, or a tag in every post. */
export async function finishRename(sv: SitesView): Promise<void> {
	const key = sv.renaming;
	sv.renaming = null;
	const name = sv.new_name.trim();
	const s = sv.site;
	if (!key || !name || !s) return;
	const tag = sv.allTags.find((r) => r.key === key);
	if (tag) {
		if (name !== tag.tag && (await renameTag(s, tag.tag, name))) sv.space.selected = sv.allTags.find((r) => r.tag === name)?.key ?? sv.space.selected;
		return;
	}
	const row = sv.all.find((r) => r.key === key);
	if (!row || name === sv.title(row)) return;
	if (row.kind === 'post') await renamePost(s, row.key, name);
	else {
		const w = findLayout(row.layout);
		if (w) await updateLayout(w, { name }, t('Rename Page'));
	}
}

/** The rename field focused with its name selected as it's drawn, an attachment. */
export function typing(node: HTMLElement): void {
	const input = node.querySelector('input');
	input?.focus();
	input?.select();
}

/** Enter sends what's typed, Esc leaves it as it was; neither reaches the editor's keys. */
export function renameKey(sv: SitesView, e: KeyboardEvent): void {
	e.stopPropagation();
	if (e.key === 'Enter') {
		e.preventDefault();
		void finishRename(sv);
	} else if (e.key === 'Escape') {
		e.preventDefault();
		sv.renaming = null;
	}
}

/** A Page's siblings in the Pages list, in the order Order lists them: the Pages under the same
    parent, or at the top. */
function siblings(sv: SitesView, r: SiteRow): SiteRow[] {
	const tree = sv.tree;
	if (!tree || r.kind !== 'page') return [];
	const up = tree.parent.get(r.key) ?? '';
	const same = sv.all.filter((x) => x.kind === 'page' && tree.parent.has(x.key) && (tree.parent.get(x.key) ?? '') === up);
	return sortRows(same, 'order', false, sv.site?.order, sv.title);
}

/** Whether a Page dragged (by key) can go before or after `target`: both Pages of one parent. */
export function canDrop(sv: SitesView, dragged: string | null, target: SiteRow): boolean {
	const moving = dragged ? sv.all.find((r) => r.key === dragged) : undefined;
	return !!moving && moving !== target && target.kind === 'page' && siblings(sv, target).includes(moving);
}

/** A Page dropped before or `after` a sibling: every sibling given its place as its Order, one
    undo step, and the list sorted by Order so it shows where it went. */
export async function dropPage(sv: SitesView, dragged: string, target: SiteRow, after: boolean): Promise<void> {
	const s = sv.site;
	const moving = sv.all.find((r) => r.key === dragged);
	if (!s || !moving) return;
	const changes = reordered(siblings(sv, target), moving, target, after, s.order ?? {});
	if (!Object.keys(changes).length) return;
	setView(sv.area, 'sort', 'order');
	setView(sv.area, 'reverse', false);
	await setPageOrder(s, changes);
}

/** A Page's Order as the list shows it: nothing for none. */
export const orderText = (sv: SitesView, r: SiteRow): string => (r.kind === 'page' && orderOf(r, sv.site?.order) ? String(orderOf(r, sv.site?.order)) : '');

/** A view's columns at the widths kept for them, the rest at their own. */
export const sized = <C extends ListColumn>(sv: SitesView, view: string, columns: C[]): C[] => sizedColumns(columns, sv.space.column_widths?.[view]);

/** A view's columns' widths on screen kept (ListView's `onresize`), at Resolution Scale 1. */
export function resize(sv: SitesView, view: string, set: Record<string, number>): void {
	const all = sv.space.column_widths ?? {};
	sv.space.column_widths = { ...all, [view]: keepWidths(all[view], set) };
}
