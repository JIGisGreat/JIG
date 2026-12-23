/* What a Posts list shows outside a published page
   (docs/library/sites/building-a-site.md#posts-lists): the site's published posts it would list,
   asked of the engine (Published Posts) once for each site and settings, and asked again when the
   site changes; on the Layout Editor's canvas the samples (./given-samples.ts) while the site has
   none, or the layout belongs to no site. */

import { engineCall, onDataChange } from '#lib/app/engine.svelte.ts';
import type { LayoutInfo } from '../layout/layout-types.ts';
import type { PostQuery } from '../layout/post-list.ts';
import { samplePosts } from './given-samples.ts';
import { siteOfPage, siteOfTemplate } from './page-template.ts';
import { findSite, type SiteInfo } from './sites.svelte.ts';

/** What the engine gave, by the site's key and the settings. */
const got = $state<Record<string, unknown[]>>({});
/** Those asked for, so each is asked once until the site changes. */
const asked = new Set<string>();

/** The site a layout is drawn for: a Page's, or a Web Template's. */
export function siteOf(w: Pick<LayoutInfo, 'key' | 'type'> | undefined): SiteInfo | undefined {
	return w?.type === 'page' ? siteOfPage(w.key) : w?.type === 'web_template' ? siteOfTemplate(w.key) : undefined;
}

function ask(s: SiteInfo, q: PostQuery, key: string): void {
	asked.add(key);
	const query = new URLSearchParams({ type: q.type, tag: q.tag, count: String(q.count), order: q.order });
	void engineCall<{ posts: unknown[] }>('GET', `/api/sites/${encodeURIComponent(s.id)}/posts/listed?${query}`, undefined, { quiet: true }).then((r) => {
		if (asked.has(key)) got[key] = r?.posts ?? [];
	});
}

/** The posts a Posts list with these settings shows for the layout `w` (the outermost the list
    is drawn in); on the canvas, the samples while there are none. */
export function listedPosts(w: Pick<LayoutInfo, 'key' | 'type'> | undefined, q: PostQuery, canvas: boolean): unknown[] {
	const s = siteOf(w);
	const key = s ? `${s.key}|${JSON.stringify(q)}` : '';
	if (s && !asked.has(key)) ask(s, q, key);
	const posts = key ? got[key] : undefined;
	return posts?.length || !canvas ? (posts ?? []) : samplePosts().slice(0, q.count);
}

// A site's posts published, moved or unpublished, or its settings changed: its lists asked again.
onDataChange((c) => {
	const all = c.what === '*';
	if (!all && c.what !== 'sites') return;
	for (const key of [...asked]) {
		const site = key.slice(0, key.indexOf('|'));
		if (all || c.key === site || !findSite(site)) {
			asked.delete(key);
			delete got[key];
		}
	}
});
