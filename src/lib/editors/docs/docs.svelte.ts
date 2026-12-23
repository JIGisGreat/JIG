/* JIG's own docs as the Docs editor shows them (docs/editors/docs.md): the map's groups, read
   once a session (`GET /api/docs/map`), and pages, each read when first shown
   (`GET /api/docs/page`); the editor's area state, its history (Back and Forward), and showing a
   page from elsewhere (Show's `doc:` keys). The docs are the same for every user and never
   change while JIG runs, except in a source tree, which Refresh reads again. */

import { space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';
import { report } from '#lib/app/engine.svelte.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';

/** The map's page, the set's first. */
export const MAP = 'docs/README.md';

export interface DocPage {
	path: string;
	title: string;
	covers: string;
	status: string;
	/** The overview it comes under, a split page's folder's README; empty for none
	    (docs/CLAUDE.md#a-page-or-a-folder). */
	overview: string;
}

export interface DocGroup {
	/** Empty for the first: the map, the setup guides and the pages before its first group. */
	name: string;
	pages: DocPage[];
}

export interface DocHeading {
	depth: number;
	text: string;
	anchor: string;
}

/** A page as the engine reads it: its Markdown, links made paths in the set. */
export interface DocText {
	page: string;
	title: string;
	text: string;
	headings: DocHeading[];
}

/** Where a Docs editor is: a page, and the heading it's at (empty for the top). */
export interface DocPlace {
	page: string;
	at: string;
}

export interface DocsSpace extends DocPlace, Record<string, unknown> {
	back: DocPlace[];
	forward: DocPlace[];
	/** The contents (T) and the page's headings (N). */
	contents: boolean;
	sidebar: boolean;
	/** The contents' groups folded away, by name. */
	folded: string[];
	/** The header's search: while it has words, the body lists the sections found. */
	query: string;
}

const init = (): DocsSpace => ({ page: MAP, at: '', back: [], forward: [], contents: true, sidebar: true, folded: [], query: '' });

export const docsSpace = (area: AreaLeaf) => space<DocsSpace>(area, 'docs', init);

/** How many places Back remembers. */
const HISTORY = 50;

/** The map's groups; `read` counts Refreshes, so pages shown are read again. */
export const docs = $state<{ groups: DocGroup[]; loaded: boolean; failed: string; read: number }>({ groups: [], loaded: false, failed: '', read: 0 });

/** Pages read this session, by path. */
const pages = new Map<string, Promise<DocText | null>>();

let asked: Promise<void> | null = null;

/** The map, read once unless `again`. */
export function loadMap(again = false): Promise<void> {
	if (asked && !again) return asked;
	asked = (async () => {
		try {
			const res = await fetch('/api/docs/map');
			if (!res.ok) throw new Error(res.statusText);
			docs.groups = ((await res.json()) as { groups: DocGroup[] }).groups;
			docs.failed = '';
		} catch (e) {
			docs.failed = e instanceof Error ? e.message : String(e);
		}
		docs.loaded = true;
	})();
	return asked;
}

/** Read the map and every page again: a source tree's docs change as they're written. */
export function refreshDocs(): Promise<void> {
	pages.clear();
	docs.read++;
	return loadMap(true);
}

/** A page, null when there's none at that path. */
export function readDoc(path: string): Promise<DocText | null> {
	let got = pages.get(path);
	if (!got) {
		got = fetch(`/api/docs/page?${new URLSearchParams({ path })}`)
			.then((res) => (res.ok ? (res.json() as Promise<DocText>) : null))
			.catch(() => null);
		pages.set(path, got);
		// Not kept when it failed, so it's asked again.
		void got.then((p) => p || pages.delete(path));
	}
	return got;
}

/** A page of the set, by its path. */
export const pageAt = (path: string): DocPage | undefined => docs.groups.flatMap((g) => g.pages).find((p) => p.path === path);

export { overviewsOf } from './overviews.ts';

/** A link's place: a page of the set with its anchor, or null for one that isn't (the web, the
    code, the plan). The engine gives links as paths in the set. */
export function placeOf(href: string): DocPlace | null {
	const [page, at = ''] = href.split('#');
	return pageAt(page) ? { page, at } : null;
}

/** Go somewhere, remembering where it was for Back. */
export function go(s: DocsSpace, to: DocPlace): void {
	if (to.page === s.page && to.at === s.at) return;
	s.back = [...s.back, { page: s.page, at: s.at }].slice(-HISTORY);
	s.forward = [];
	s.page = to.page;
	s.at = to.at;
}

export function back(s: DocsSpace): void {
	const to = s.back.at(-1);
	if (!to) return;
	s.back = s.back.slice(0, -1);
	s.forward = [{ page: s.page, at: s.at }, ...s.forward].slice(0, HISTORY);
	s.page = to.page;
	s.at = to.at;
}

export function forward(s: DocsSpace): void {
	const [to, ...rest] = s.forward;
	if (!to) return;
	s.forward = rest;
	s.back = [...s.back, { page: s.page, at: s.at }].slice(-HISTORY);
	s.page = to.page;
	s.at = to.at;
}

/** Show a page, at a heading when the reference has an anchor
    (`docs/editors/window/forms.md#tooltips`), in the workspace's Docs editor, else one opened as
    Preferences › Interface says. */
export async function showDoc(ref: string): Promise<void> {
	const [page, at = ''] = ref.split('#');
	const area = await editorArea('docs');
	if (!area) return;
	await loadMap();
	if (!pageAt(page)) return report('warning', rpt('No page {page} in JIG’s docs', { page }));
	go(docsSpace(area), { page, at });
}
