/* A site's posts (docs/library/sites/posts.md), as List Posts gives them, every post type's, kept
   for each site a Sites editor shows and followed through `changed`: a record of one of its post
   types' tables changed, or its pages.
   A post's fields are its record's, written with the Database editor's record steps; publishing,
   scheduling, unpublishing and moving, and renaming and deleting a tag, are steps of their own here
   (docs/editors/sites/writing-and-undo.md#undo). */

import { onDataChange } from '#lib/app/engine.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { newName, t } from '#lib/i18n/i18n.svelte.ts';
import { createRecord, deleteRecords, getRecord, updateRecord, type DbRecord } from '../database/database.svelte.ts';
import { POSTS, siteTypes } from './site-rows.ts';
import { findSite, movedBack, refresh, savedFirst, siteAct, siteCall, sites, type PostInfo, type SiteInfo } from './sites.svelte.ts';

/** Each site's posts, every post type's, by the site's id, while a Sites editor shows it; how many
    each post type has, by its id. */
export const posts = $state<Record<string, { list: PostInfo[]; total: number; totals: Record<string, number>; loaded: boolean }>>({});

const at = (s: SiteInfo, more: string) => `/api/sites/${encodeURIComponent(s.id)}${more}`;

/** The tables a site's posts are records of, one for each post type. */
const tablesOf = (s: SiteInfo) => siteTypes(s, '').map((k) => k.table).filter(Boolean);

export async function loadPosts(s: SiteInfo): Promise<void> {
	const kinds = siteTypes(s, '');
	const got = await Promise.all(kinds.map((k) =>
		siteCall<{ posts: PostInfo[]; total: number }>('GET', at(s, `/posts?body=false${k.id === POSTS ? '' : `&type=${encodeURIComponent(k.id)}`}`), undefined, true).catch(() => null)
	));
	const totals = Object.fromEntries(kinds.map((k, i) => [k.id, got[i]?.total ?? 0]));
	const list = got.flatMap((g, i) => (g?.posts ?? []).map((p) => ({ ...p, type: p.type ?? kinds[i].id })));
	posts[s.id] = { list, total: totals[POSTS] ?? 0, totals, loaded: true };
}

/** What Rename Tag did, for undoing it: the posts published again, and the tags of those whose
    spelling of it wasn't the one renamed (`cats` for `Cats`). */
interface TagRenamed {
	tag: string;
	published: string[];
	spelled: { id: string; tags: unknown }[];
}

/** A tag renamed in every post of the site that has it, its own templates and the Menu
    (docs/library/sites/posts.md#tags); undoing renames it back, gives each post its own spelling
    of it again, and publishes those published again. */
export async function renameTag(s: SiteInfo, tag: string, to: string): Promise<boolean> {
	const name = to.trim();
	if (!name || name === tag) return false;
	const go = (from: string, into: string, quiet: boolean) =>
		done(s, siteAct<TagRenamed>('POST', at(s, '/tags/rename'), { tag: from, to: into }, quiet));
	const got = await go(tag, name, false);
	if (!got) return false;
	const undo = async () => {
		await go(got.tag, tag, true);
		for (const p of got.spelled) await siteCall('PATCH', `/api/database/record?id=${encodeURIComponent(p.id)}`, { tags: p.tags }, true);
		for (const p of got.spelled) if (got.published.includes(p.id)) await siteAct('POST', at(s, '/posts/publish'), { post: p.id }, true);
		await Promise.all([refresh(s.id), loadPosts(s)]);
	};
	history.push({ name: t('Rename Tag'), undo, redo: async () => void (await go(tag, got.tag, true)) });
	return true;
}

/** What Delete Tag did, for undoing it: each post it was taken off with its tags as they were,
    those published again, and the tags' templates and Menu as they were if they changed. */
interface TagDeleted {
	tag: string;
	posts: { id: string; tags: unknown }[];
	published: string[];
	tag_templates?: unknown[];
	menu?: string[];
}

/** A tag taken off every post of the site that has it, its own templates and the Menu
    (docs/library/sites/posts.md#tags), its tag page going when no published post has it; a post
    changed since it was published keeps its page as it is. Undoing puts each post's tags back as
    they were, and the templates and Menu, and publishes again the posts it published. */
export async function deleteTag(s: SiteInfo, tag: string): Promise<boolean> {
	const go = (quiet: boolean) => done(s, siteAct<TagDeleted>('POST', at(s, '/tags/delete'), { tag }, quiet));
	const got = await go(false);
	if (!got) return false;
	const undo = async () => {
		for (const p of got.posts) await siteCall('PATCH', `/api/database/record?id=${encodeURIComponent(p.id)}`, { tags: p.tags }, true);
		const site = { ...(got.tag_templates ? { tag_templates: got.tag_templates } : {}), ...(got.menu ? { menu: got.menu } : {}) };
		if (Object.keys(site).length) await siteCall('PATCH', at(s, ''), site, true);
		for (const id of got.published) await siteAct('POST', at(s, '/posts/publish'), { post: id }, true);
		await Promise.all([refresh(s.id), loadPosts(s)]);
	};
	history.push({ name: t('Delete Tag'), deletes: true, undo, redo: async () => void (await go(true)) });
	return true;
}

/** A post's title changed, as its record's; undoing puts it back. */
export async function renamePost(s: SiteInfo, id: string, title: string): Promise<boolean> {
	const r = await getRecord(id).catch(() => null);
	if (!r || !title.trim() || r.title === title.trim()) return false;
	const changed = await updateRecord(r, { title: title.trim() }, t('Rename Post'));
	await loadPosts(s);
	return !!changed;
}

/** What's done to a post, the site and its posts read again after. */
async function done<T>(s: SiteInfo, go: Promise<T | null>): Promise<T | null> {
	const got = await go;
	await Promise.all([refresh(s.id), loadPosts(s)]);
	return got;
}

const send = (s: SiteInfo, what: string, body: Record<string, unknown>, quiet = false) =>
	done(s, siteAct<PostInfo>('POST', at(s, `/posts/${what}`), body, quiet));

/** A new draft of a post type (Posts, given none), its title and an empty body, in its table;
    undoing deletes its record. */
export async function newPost(s: SiteInfo, type: string = POSTS): Promise<DbRecord | null> {
	const table = siteTypes(s, '').find((k) => k.id === type)?.table ?? s.posts;
	const made = await createRecord(table, { title: newName('Untitled Post'), body: '', status: 'draft' }, t('New Post'));
	if (made) await loadPosts(s);
	return made;
}

/** A draft or scheduled post deleted (a published one is unpublished first); undoing puts its
    record back. */
export async function deletePost(s: SiteInfo, id: string): Promise<void> {
	const r = await getRecord(id).catch(() => null);
	if (r) await deleteRecords([r]);
	await loadPosts(s);
}

/** A post published, its template saved first; undoing a draft's makes it a draft again. One
    published already is drawn anew, which isn't undone. */
export async function publishPost(s: SiteInfo, post: PostInfo): Promise<PostInfo | null> {
	if (!(await savedFirst([post.template || s.template]))) return null;
	const got = await send(s, 'publish', { post: post.id });
	if (got && post.status !== 'published') {
		history.push({
			name: t('Publish Post'),
			undo: async () => void (await send(s, 'unpublish', { post: post.id }, true)),
			redo: async () => void (await send(s, 'publish', { post: post.id }, true))
		});
	}
	return got;
}

/** A draft published at `when` (an ISO date and time); undoing makes it a draft again with its
    date as it was. */
export async function schedulePost(s: SiteInfo, post: PostInfo, when: string): Promise<PostInfo | null> {
	const got = await send(s, 'schedule', { post: post.id, at: when });
	if (!got) return null;
	const date = post.date ? { $datetime: post.date } : null;
	history.push({
		name: t('Schedule Post'),
		undo: async () => {
			await send(s, 'unpublish', { post: post.id }, true);
			await done(s, siteCall('PATCH', `/api/database/record?id=${encodeURIComponent(post.id)}`, { date }, true));
		},
		redo: async () => void (await send(s, 'schedule', { post: post.id, at: when }, true))
	});
	return got;
}

/** A post a draft again, its page taken down; undoing publishes it again from its record. */
export async function unpublishPost(s: SiteInfo, post: PostInfo): Promise<PostInfo | null> {
	const got = await send(s, 'unpublish', { post: post.id });
	if (!got) return null;
	const was = post.status;
	history.push({
		name: t('Unpublish Post'),
		undo: async () => {
			if (was === 'published') await send(s, 'publish', { post: post.id }, true);
			else if (was === 'scheduled' && post.date) await send(s, 'schedule', { post: post.id, at: post.date }, true);
		},
		redo: async () => void (await send(s, 'unpublish', { post: post.id }, true))
	});
	return got;
}

/** A post given another address, its page moved if it's published; undoing gives it its old one. */
export async function movePost(s: SiteInfo, post: PostInfo, to: string): Promise<PostInfo | null> {
	const into = history.into;
	const was = post.address;
	const got = await send(s, 'move', { post: post.id, to });
	if (!got) return null;
	history.push({
		name: t('Move Post'),
		// Moved back, the redirects it leaves where it had moved to go too, and no others.
		undo: async () => void (was ? await movedBack(s.id, (await send(s, 'move', { post: post.id, to: was }, true))?.redirects_left ?? []) : null),
		redo: async () => void (await send(s, 'move', { post: post.id, to }, true))
	}, into);
	return got;
}

let pending: ReturnType<typeof setTimeout> | undefined;
onDataChange((c) => {
	const all = c.what === '*';
	const shown = Object.keys(posts).map(findSite).filter((s): s is SiteInfo => !!s);
	const touched = shown.filter((s) => all || (c.what === 'sites' && c.key === s.key) || (c.what === 'database' && (!c.table || tablesOf(s).includes(c.table))));
	if (!touched.length || !sites.loaded) return;
	clearTimeout(pending);
	pending = setTimeout(() => void Promise.all(touched.map(loadPosts)), 150);
});
