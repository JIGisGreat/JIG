/* What a Sites editor asks first, then does to the rows selected (docs/editors/sites/README.md):
   unpublishing, and deleting drafts and Pages, over the view that asks (`SitesView`,
   `sites-view.svelte.ts`, whose methods of the same names call these). */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { deleteLayout, findLayout } from '../layout/layouts.svelte.ts';
import { deletePost, unpublishPost } from './site-posts.svelte.ts';
import type { SiteRow } from './site-rows.ts';
import type { SitesView } from './sites-view.svelte.ts';
import { unpublishPage } from './sites.svelte.ts';

/** Every row selected that can be unpublished: a post a draft again, a page or a redirect
    removed; asked first, as a page's readers lose it. Not a tag page: its tag's posts keep it. */
export function askUnpublish(v: SitesView, rows: SiteRow[]): void {
	const s = v.site;
	const going = rows.filter((r) => r.kind !== 'tag' && r.kind !== 'index' && r.status !== 'draft');
	if (!s || !going.length) return;
	const go = async () => {
		for (const r of going) {
			if (r.post) await unpublishPost(s, r.post);
			else await unpublishPage(s, r.page ?? null, r.address);
		}
	};
	if (going.every((r) => r.kind === 'post' && r.status === 'scheduled')) return void go();
	v.asking = {
		title: going.length > 1 ? t(['Unpublish {n} page?', 'Unpublish {n} pages?'], { n: going.length }) : t('Unpublish {address}?', { address: going[0].address }),
		description: t('Readers who follow a link to it find nothing there. Undo publishes it again.'),
		label: t('Unpublish'),
		go
	};
}

/** Drafts selected deleted, their records gone; asked first. A published post is
    unpublished before it can be. */
export function askDeletePosts(v: SitesView, rows: SiteRow[]): void {
	const s = v.site;
	const going = rows.filter((r) => r.kind === 'post' && r.status !== 'published' && r.status !== 'unlisted');
	if (!s || !going.length) return;
	v.asking = {
		title: t(['Delete {n} post?', 'Delete {n} posts?'], { n: going.length }),
		description: t('Its record is deleted from the posts table. Undo puts it back.'),
		label: t('Delete'),
		go: async () => {
			for (const r of going) await deletePost(s, r.key);
			if (going.some((r) => r.key === v.space.writing)) v.space.writing = null;
		}
	};
}

/** Draft Pages selected deleted, their layouts gone, one step; asked first. A published Page
    is unpublished before it can be (docs/editors/sites/list-and-sidebar.md#the-list). Undo
    makes each layout again, and the site, which keeps its draft and its parent, lists it where
    it was. */
export function askDeletePages(v: SitesView, rows: SiteRow[]): void {
	const going = rows.flatMap((r) => (r.kind === 'page' && r.draft ? [findLayout(r.draft.layout)] : [])).filter((w) => !!w);
	if (!going.length) return;
	const one = going.length === 1 ? going[0] : undefined;
	v.asking = {
		title: one ? t('Delete “{name}”?', { name: one.name }) : t(['Delete {n} page?', 'Delete {n} pages?'], { n: going.length }),
		description: t('Its layout is deleted, with what it’s made of. Undo puts it back.'),
		label: t('Delete'),
		go: async () => {
			const name = going.length > 1 ? t('Delete Pages') : t('Delete Page');
			await history.together(name, () => Promise.all(going.map((w) => deleteLayout(w, name))));
			if (going.some((w) => w.key === v.space.selected)) Object.assign(v.space, { selected: null, picked: [] });
		}
	};
}

/** X or Delete over the rows selected: drafts deleted, Pages' or posts', asked first; what's
    published unpublished first. */
export function askRemove(v: SitesView, rows: SiteRow[]): void {
	if (rows.length && rows.every((r) => r.kind === 'page' && r.draft)) askDeletePages(v, rows);
	else if (rows.length && rows.every((r) => r.kind === 'post' && (r.status === 'draft' || r.status === 'scheduled'))) askDeletePosts(v, rows);
	else askUnpublish(v, rows);
}
