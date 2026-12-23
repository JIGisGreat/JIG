/* A Layout's pages changed (docs/editors/layout-editor/pages.md#the-page-strip), each an undo step
   through `updateLayout`: a page added, duplicated, deleted or moved, and its Document Template and
   notes. Each that makes a page gives its id, for the editor to show it. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { updateLayout, type LayoutInfo, type LayoutPage } from './layouts.svelte.ts';
import { blankPage, copiedPage, movedPage, withPage } from './page-list.ts';

const copyPages = (w: LayoutInfo): LayoutPage[] => JSON.parse(JSON.stringify(w.pages));

/** A new, empty page after the page `after`, on that page's Document Template, as a new slide takes
    its layout from the one before. */
export function addPage(w: LayoutInfo, after: string | null): string {
	const pages = copyPages(w);
	const page = blankPage(pages.find((p) => p.id === after)?.template ?? null);
	void updateLayout(w, { pages: withPage(pages, page, after) }, t('Add Page'));
	return page.id;
}

/** A copy of the page `id` after it, its components given new ids. */
export function duplicatePage(w: LayoutInfo, id: string): string | null {
	const pages = copyPages(w);
	const from = pages.find((p) => p.id === id);
	if (!from) return null;
	const page = copiedPage(from);
	void updateLayout(w, { pages: withPage(pages, page, id) }, t('Duplicate Page'));
	return page.id;
}

/** Take the page `id` out, with everything on it; a Layout keeps one page at least. */
export function deletePage(w: LayoutInfo, id: string): boolean {
	if (w.pages.length < 2 || !w.pages.some((p) => p.id === id)) return false;
	void updateLayout(w, { pages: copyPages(w).filter((p) => p.id !== id) }, t('Delete Page'), false, true);
	return true;
}

/** Move the page `id` before the page `before` (to the end, for null). */
export function movePage(w: LayoutInfo, id: string, before: string | null): boolean {
	const pages = copyPages(w);
	const next = movedPage(pages, id, before);
	if (next === pages) return false;
	void updateLayout(w, { pages: next }, t('Move Page'));
	return true;
}

/** Change a page's Document Template (a key; null for none) or notes. Notes typed settle first, as
    one step. */
export function setPage(w: LayoutInfo, id: string, change: Partial<Pick<LayoutPage, 'template' | 'notes'>>, typed = false): void {
	const pages = copyPages(w);
	const page = pages.find((p) => p.id === id);
	if (!page || Object.entries(change).every(([k, v]) => page[k as keyof LayoutPage] === v)) return;
	Object.assign(page, change);
	void updateLayout(w, { pages }, 'notes' in change ? t('Change Notes') : t('Change Document Template'), typed);
}
