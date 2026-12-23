/* Which overviews a Docs page comes under (docs/editors/docs.md#the-docs-editor), for the contents'
   nesting and the browser's names. Apart from `docs.svelte.ts` so a test can run it. */

import type { DocPage } from './docs.svelte.ts';

/** The overviews a page comes under, the nearest last: a loop up them, stopped at one seen. */
export function overviewsOf(page: DocPage, pages: ReadonlyMap<string, DocPage>): DocPage[] {
	const out: DocPage[] = [];
	const seen = new Set([page.path]);
	for (let at = pages.get(page.overview); at && !seen.has(at.path); at = pages.get(at.overview)) {
		seen.add(at.path);
		out.unshift(at);
	}
	return out;
}
