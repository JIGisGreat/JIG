/* A Layout's pages as a list (docs/editors/layout-editor/pages.md#the-page-strip): a page made,
   copied, taken out and moved, each giving the new list, without the page or the engine, tested
   beside it. The steps that use them are ./page-edits.ts. */

import type { LayoutPage } from './layout-types.ts';
import { newId } from './tree.ts';
import { copiedComponents } from './copies.ts';

/** A new, empty page, based on `template`. */
export const blankPage = (template: string | null): LayoutPage => ({ id: newId(), components: [], notes: '', template });

/** A copy of a page: its components given new ids, as ids are unique across a Layout's pages,
    what's inside one kept inside its copy, and a binding to a control on it bound to the
    control's copy. */
export function copiedPage(page: LayoutPage, id: () => string = newId): LayoutPage {
	const ids = new Map(page.components.map((c) => [c.id, id()]));
	return { ...structuredClone(page), id: id(), components: copiedComponents(page.components, ids) };
}

/** The list with `page` put after the page `after` (at the end, when it isn't there). */
export function withPage(pages: LayoutPage[], page: LayoutPage, after: string | null): LayoutPage[] {
	const at = pages.findIndex((p) => p.id === after);
	return at < 0 ? [...pages, page] : [...pages.slice(0, at + 1), page, ...pages.slice(at + 1)];
}

/** The list with the page `id` moved before the page `before` (to the end, for null); the same
    list when it doesn't move. */
export function movedPage(pages: LayoutPage[], id: string, before: string | null): LayoutPage[] {
	const page = pages.find((p) => p.id === id);
	if (!page || id === before) return pages;
	const rest = pages.filter((p) => p.id !== id);
	const at = before === null ? rest.length : rest.findIndex((p) => p.id === before);
	const next = [...rest.slice(0, at < 0 ? rest.length : at), page, ...rest.slice(at < 0 ? rest.length : at)];
	return next.every((p, i) => p.id === pages[i].id) ? pages : next;
}

/** The page shown once `id` is taken out: the one after it, or before it when it was last. */
export function pageAfterRemoving(pages: LayoutPage[], id: string): string | null {
	const at = pages.findIndex((p) => p.id === id);
	if (at < 0) return null;
	return (pages[at + 1] ?? pages[at - 1])?.id ?? null;
}
