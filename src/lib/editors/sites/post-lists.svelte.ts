/* What a Posts list shows outside a published page
   (docs/library/sites/building-a-site.md#posts-lists): the posts it would list, asked of the
   engine (Published Posts) once for each site and settings, and asked again when the site
   changes; on the Layout Editor's canvas the samples (./given-samples.ts) while the site has none,
   or the list has no site. A layout that's a site's lists its site's posts; any other (a widget on
   a dashboard) the site its Site names, or a note asking for one. Drawn inside JIG, each item
   opens its post in the Sites editor, a draft's too. */

import { engineCall, onDataChange } from '#lib/app/engine.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';
import type { LayoutInfo } from '../layout/layout-types.ts';
import { siteChoices, type PostQuery } from '../layout/post-list.ts';
import { samplePosts } from './given-samples.ts';
import { siteOfPage, siteOfTemplate } from './page-template.ts';
import { findSite, loadSites, sites, type SiteInfo } from './sites.svelte.ts';

/** What the engine gave, by the site's key and the settings. */
const got = $state<Record<string, unknown[]>>({});
/** Those asked for, so each is asked once until the site changes. */
const asked = new Set<string>();

siteChoices.list = () => {
	if (!sites.loaded) void loadSites();
	return sites.list.map((s) => ({ value: s.key, label: s.name }));
};

/** The site a layout is drawn for: a Page's, or a Web Template's. */
export function siteOf(w: Pick<LayoutInfo, 'key' | 'type'> | undefined): SiteInfo | undefined {
	return w?.type === 'page' ? siteOfPage(w.key) : w?.type === 'web_template' ? siteOfTemplate(w.key) : undefined;
}

/** Whether a layout is a site's own, whose lists take its site rather than their Site. */
const sited = (w: Pick<LayoutInfo, 'type'> | undefined) => w?.type === 'page' || w?.type === 'web_template';

/** A site named by its key, its id or its name, as a parameter may give it. */
function named(ref: string): SiteInfo | undefined {
	if (!ref) return undefined;
	if (!sites.loaded) void loadSites();
	const plain = ref.toLowerCase();
	return findSite(ref) ?? sites.list.find((s) => s.name.toLowerCase() === plain);
}

/** The site a Posts list in the layout `w` (the outermost it's drawn in) lists. */
export function listSite(w: Pick<LayoutInfo, 'key' | 'type'> | undefined, q: PostQuery): SiteInfo | undefined {
	return sited(w) ? siteOf(w) : named(q.site);
}

/** The language a Page of a site is in, by its tag, '' for the main one's
    (docs/library/sites/languages.md#translations). */
export function pageLanguage(s: SiteInfo | undefined, w: Pick<LayoutInfo, 'key' | 'type'> | undefined): string {
	return s && w?.type === 'page' ? (s.translations?.[`page:${w.key}`]?.language ?? '') : '';
}

function ask(s: SiteInfo, q: PostQuery, key: string, language: string): void {
	asked.add(key);
	const query = new URLSearchParams({ type: q.type, tag: q.tag, count: String(q.count), order: q.order, status: q.status, language });
	void engineCall<{ posts: unknown[] }>('GET', `/api/sites/${encodeURIComponent(s.id)}/posts/listed?${query}`, undefined, { quiet: true }).then((r) => {
		if (asked.has(key)) got[key] = r?.posts ?? [];
	});
}

/** The posts a Posts list with these settings shows for the layout `w` (the outermost the list
    is drawn in); on the canvas, the samples while there are none. */
export function listedPosts(w: Pick<LayoutInfo, 'key' | 'type'> | undefined, q: PostQuery, canvas: boolean): unknown[] {
	const s = listSite(w, q);
	// A translated Page's lists are of its language's posts.
	const language = sited(w) ? pageLanguage(s, w) : '';
	const key = s ? `${s.key}|${q.type}|${q.tag}|${q.count}|${q.order}|${q.status}|${language}` : '';
	if (s && !asked.has(key)) ask(s, q, key, language);
	const posts = key ? got[key] : undefined;
	return posts?.length || !canvas ? (posts ?? []) : samplePosts().slice(0, q.count);
}

/** Why a Posts list off the canvas shows nothing: it has no site to list, or the one it names
    isn't there; '' when it has one. */
export function listNote(w: Pick<LayoutInfo, 'key' | 'type'> | undefined, q: PostQuery): string {
	if (sited(w)) return '';
	if (!q.site) return t('Choose a site to list its posts');
	return sites.loaded && !named(q.site) ? t('No site “{site}”', { site: q.site }) : '';
}

/** A listed post opened in the Sites editor, written there: a draft's too, to be finished. */
export async function openListed(s: SiteInfo, item: unknown): Promise<void> {
	const id = item && typeof item === 'object' ? (item as { id?: unknown }).id : undefined;
	if (typeof id !== 'string' || !id) return;
	(await import('./sites-view.svelte.ts')).showSite(s.key, id, true);
}

// A site's posts published, moved or unpublished, or its settings changed: its lists asked again.
// A draft's record changed: every list asked again, as Drafts, Scheduled and All read records.
onDataChange((c) => {
	const all = c.what === '*';
	const records = c.what === 'database';
	if (!all && !records && c.what !== 'sites') return;
	for (const key of [...asked]) {
		const site = key.slice(0, key.indexOf('|'));
		const unpublished = !key.endsWith('|published');
		if (all || (records && unpublished) || c.key === site || !findSite(site)) {
			asked.delete(key);
			delete got[key];
		}
	}
});
