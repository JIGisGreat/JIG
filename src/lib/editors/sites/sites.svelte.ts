/* Sites (docs/library/sites/README.md), as the engine has them: shared by every Sites editor and
   followed through `changed`, and each change made here an undo step
   (docs/editors/sites/writing-and-undo.md#undo). Drawing anew isn't undone, as a run isn't:
   publishing over a page that's there, and Publish Again. A site's posts are
   `site-posts.svelte.ts`'. */

import { askName } from '#lib/app/asking.svelte.ts';
import { engineCall, onDataChange } from '#lib/app/engine.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { newName, t } from '#lib/i18n/i18n.svelte.ts';
import { recordUrl, tagged, type DbRecord } from '../database/database.svelte.ts';
import type { LayoutInfo } from '../layout/layout-types.ts';
import { findLayout, layoutDocument, savedLayout } from '../layout/layouts.svelte.ts';
import { sameAddress, type PublishedPage, type SiteInfo } from './site-rows.ts';

export type { PostInfo, PublishedPage, SiteInfo } from './site-rows.ts';

/** A site's own fields, that Update Site changes. */
export type SiteFields = Partial<Pick<SiteInfo, 'name' | 'address' | 'theme' | 'side' | 'posts' | 'template' | 'tag_template' | 'page_template' | 'submissions' | 'menu' | 'post_address' | 'description' | 'icon' | 'image' | 'source_link' | 'language' | 'languages' | 'index_template' | 'index_address' | 'post_types' | 'tag_templates' | 'type_names'>>;

/** The public server, as the engine says: running, or why it isn't though it's on (H91). */
export interface PublicServer { running: boolean; url: string; error: string }

export const sites = $state<{ list: SiteInfo[]; loaded: boolean; public: PublicServer }>({ list: [], loaded: false, public: { running: false, url: '', error: '' } });

/** The sites' requests, followed in the header as records' writes are; a refusal is a warning.
    A quiet one is an undo's or a redo's, whose failure the history reports: it leaves nothing
    unsaved, as a refused act doesn't. */
export const siteCall = <T>(method: string, path: string, body?: unknown, quiet = false) =>
	engineCall<T>(method, path, body, { record: 'sites', quiet, rethrow: quiet, acts: quiet, refusals: 'warning' });

/** A request that publishes, unpublishes or moves: shown in the header while it's under way, but
    a refusal leaves nothing unsaved (a post with no template is saved all the same). */
export const siteAct = <T>(method: string, path: string, body?: unknown, quiet = false) =>
	engineCall<T>(method, path, body, { record: 'sites', quiet, rethrow: quiet, acts: true, refusals: 'warning' });

const at = (id: string, more = '') => `/api/sites/${encodeURIComponent(id)}${more}`;

export async function loadSites(): Promise<void> {
	const got = await engineCall<{ sites: SiteInfo[]; public?: PublicServer }>('GET', '/api/sites');
	if (got) {
		sites.list = got.sites;
		if (got.public) sites.public = got.public;
		sites.loaded = true;
	}
}

export const findSite = (ref: string | null | undefined): SiteInfo | undefined =>
	ref ? sites.list.find((s) => s.key === ref || s.id === ref) : undefined;

/** A site the engine gave back, put in the list in its place: by its name, if it's new or
    renamed. */
function took(s: SiteInfo | null): SiteInfo | null {
	if (!s) return null;
	const i = sites.list.findIndex((x) => x.key === s.key);
	if (i >= 0 && sites.list[i].name === s.name) sites.list[i] = s;
	else sites.list = [...sites.list.filter((x) => x.key !== s.key), s].sort((a, b) => a.name.localeCompare(b.name));
	return s;
}

const fields = (s: SiteInfo): SiteFields => ({
	name: s.name, address: s.address, theme: s.theme, side: s.side, posts: s.posts, template: s.template, tag_template: s.tag_template, page_template: s.page_template, submissions: s.submissions, menu: s.menu, post_address: s.post_address, description: s.description, icon: s.icon, image: s.image, source_link: s.source_link,
	language: s.language ?? '', index_template: s.index_template, index_address: s.index_address, post_types: s.post_types, tag_templates: s.tag_templates, type_names: s.type_names ?? {}
});

/** A new site, publishing nothing yet; undoing deletes it. Started from a starter (`simple`),
    its templates are appended from Essentials and made its own
    (docs/library/sites/a-site.md#starters), and stay in the library when it's undone, as appended
    things do; its sample Pages and post go with it, kept to be made again by redo. */
export async function createSite(starter = ''): Promise<SiteInfo | null> {
	// A starter's name is asked first: its templates, header, footer and welcome are named for it.
	const name = starter
		? await askName({ title: t('New Simple Site'), description: t('The site’s name, which its header, footer, templates and welcome post are given. Settings can change it later.'), label: t('Create'), field: { label: t('Name'), value: newName('Site') } })
		: newName('Site');
	if (name === null) return null;
	const made = took(await siteCall<SiteInfo>('POST', '/api/sites', { name: name || newName('Site'), ...(starter ? { starter } : {}) }));
	if (!made) return null;
	const again = { id: made.id, ...fields(made) };
	const samples = made.samples ?? { pages: [], posts: [] };
	const drafts = made.drafts ?? [];
	let kept: { layouts: Record<string, unknown>[]; records: DbRecord[] } = { layouts: [], records: [] };
	history.push({
		name: starter ? t('New Simple Site') : t('New Site'),
		undo: async () => {
			await siteCall('DELETE', at(made.id), undefined, true);
			const layouts: Record<string, unknown>[] = [];
			for (const key of samples.pages) {
				const id = encodeURIComponent(key.replace(/^layout:/, ''));
				const w = await siteCall<LayoutInfo>('GET', `/api/layouts/${id}`, undefined, true).catch(() => null);
				if (w && (await siteCall('DELETE', `/api/layouts/${id}`, undefined, true).catch(() => null))) layouts.push(layoutDocument(w));
			}
			const records: DbRecord[] = [];
			for (const id of samples.posts) {
				const gone = await siteCall<DbRecord>('DELETE', recordUrl(id), undefined, true).catch(() => null);
				if (gone) records.push(gone);
			}
			kept = { layouts, records };
		},
		redo: async () => {
			took(await siteCall<SiteInfo>('POST', '/api/sites', again, true));
			for (const doc of kept.layouts) {
				await siteCall('POST', '/api/layouts', doc, true);
				const key = `layout:${String(doc.id)}`;
				const draft = drafts.find((d) => d.layout === key);
				if (draft) await pageSite(key, made.key, draft.address, true);
			}
			for (const r of kept.records) await siteCall('POST', '/api/database/records', { id: r.id, data: tagged(r) }, true);
			if (kept.layouts.length) await refresh(made.id);
		}
	});
	return made;
}

/** Change a site's own fields; undoing sets them back. A refusal (a post address without
    {slug}) changed nothing, so it leaves the header saved, as a refused publish does: `siteAct`. */
export async function updateSite(s: SiteInfo, changes: SiteFields, name = t('Change Site')): Promise<SiteInfo | null> {
	const into = history.into;
	const was = fields(s);
	// A language or a post type taken away takes its type names with it, so undo gives them back.
	const names = ['language', 'languages', 'post_types'].some((k) => k in changes) ? ['type_names'] : [];
	const before = Object.fromEntries([...Object.keys(changes), ...names].map((k) => [k, was[k as keyof SiteFields]]));
	const changed = took(await siteAct<SiteInfo>('PATCH', at(s.id), changes));
	if (!changed) return null;
	const apply = async (c: SiteFields) => void took(await siteCall<SiteInfo>('PATCH', at(s.id), c, true));
	history.push({ name, undo: () => apply(before), redo: () => apply(changes) }, into);
	return changed;
}

/** Delete a site and everything it published, which isn't undone: its pages are files drawn
    when they were published (the editor asks first). Its tables and posts stay. */
export async function deleteSite(s: SiteInfo): Promise<boolean> {
	const gone = await siteCall<{ key: string }>('DELETE', at(s.id));
	if (gone) sites.list = sites.list.filter((x) => x.key !== s.key);
	return !!gone;
}

/** The layouts given saved first, those with unsaved changes, so what's published is what the
    Layout Editor shows: the engine publishes what's saved. False when one couldn't be. */
export async function savedFirst(keys: Iterable<string | null | undefined>): Promise<boolean> {
	for (const key of new Set(keys)) if (!(await savedLayout(key))) return false;
	return true;
}

/** What Publish Page gives back: where it went, what a reader can't use, and the Page it
    replaced there, kept as a draft of the site. */
export type Published = { address: string; still: string[]; replaced?: { layout: string; title: string; draft: string } };

/** A Page published at an address, saved first; undoing unpublishes it when the address was
    free. Over a page that's there, it's drawn anew, which isn't undone; another Page there is
    replaced and kept as a draft (docs/library/sites/publishing.md#addresses). */
export async function publishPage(s: SiteInfo, layout: string, address: string, values: Record<string, unknown> = {}): Promise<Published | null> {
	// The Page, and the Web Template it's drawn in (docs/library/sites/building-a-site.md#slots).
	if (!(await savedFirst([layout, findLayout(layout)?.template, s.page_template]))) return null;
	const free = !s.pages.some((p) => sameAddress(p.address, address)) && !Object.keys(s.redirects).some((a) => sameAddress(a, address));
	const done = await siteAct<Published>('POST', at(s.id, '/pages'), { layout, address, values });
	if (!done) return null;
	await refresh(s.id);
	if (free) {
		const there = done.address;
		history.push({
			name: t('Publish Page'),
			undo: async () => void (await siteCall('POST', at(s.id, '/pages/unpublish'), { address: there }, true), await refresh(s.id)),
			redo: async () => void (await siteCall('POST', at(s.id, '/pages'), { layout, address: there, values }, true), await refresh(s.id))
		});
	}
	return done;
}

/** Where a Page is: the site it belongs to, by key ('' for none), and its draft address there. */
/** `renamed_from`: a translation moved to another site, its name before the move took its language's ending off. */
type PageSite = { layout: string; site: string; address: string; renamed_from?: string };

export const pageSite = (layout: string, site: string, address: string, quiet = false) =>
	siteCall<PageSite>('POST', '/api/sites/page-site', { layout, site, address }, quiet);

/** A new Page in a site, a draft there at its name's address until it's published; undoing
    takes it out of the site and deletes it. */
export async function newPage(s: SiteInfo, name = newName('Page'), parent = ''): Promise<PageSite | null> {
	const made = await siteCall<PageSite>('POST', at(s.id, '/pages/new'), { name, parent });
	if (!made) return null;
	await refresh(s.id);
	const id = made.layout.replace(/^layout:/, '');
	history.push({
		name: t('New Page'),
		undo: async () => {
			await pageSite(made.layout, '', '', true);
			await siteCall('DELETE', `/api/layouts/${encodeURIComponent(id)}`, undefined, true);
			await refresh(s.id);
		},
		redo: async () => {
			await siteCall('POST', '/api/layouts', { id, type: 'page', name }, true);
			await pageSite(made.layout, s.key, made.address, true);
			if (parent) await siteCall('POST', at(s.id, '/pages/parent'), { layout: made.layout, parent, address: made.address }, true);
			await refresh(s.id);
		}
	});
	return made;
}

/** The site a Page belongs to (none for ''), a draft there at `address`, or its draft address
    changed; undoing puts it back where it was. */
export async function setPageSite(layout: string, site: string, address: string, was: { site: string; address: string }, name = t('Change Page’s Site')): Promise<boolean> {
	// Its entry in the site it leaves, which goes with the move; undoing puts it back
	// (docs/library/sites/languages.md#when-an-original-goes).
	const target = `page:${layout}`;
	const entry = was.site === site ? undefined : findSite(was.site)?.translations?.[target];
	const done = await pageSite(layout, site, address);
	if (!done) return false;
	const both = async () => void (await Promise.all([site, was.site].filter(Boolean).map((k) => refresh(k.replace(/^site:/, '')))));
	await both();
	history.push({
		name,
		undo: async () => {
			await pageSite(layout, was.site, was.address, true);
			if (entry) await siteCall('POST', at(was.site.replace(/^site:/, ''), '/translations/set'), { target, language: entry.language, of: entry.of ?? '' }, true);
			if (done.renamed_from) await siteCall('PATCH', `/api/layouts/${encodeURIComponent(layout.replace(/^layout:/, ''))}`, { name: done.renamed_from }, true);
			await both();
		},
		redo: async () => void (await pageSite(layout, site, done.address, true), await both())
	});
	return true;
}

/** A Page put under another Page of its site (`parent`; '' for the top), moving it, and those
    under it, to its own last part under the parent's address
    (docs/library/sites/a-site.md#subpages); undoing puts it back under its old parent at the
    address it had. */
export async function setPageParent(s: SiteInfo, layout: string, parent: string): Promise<boolean> {
	const was = { parent: s.parents?.[layout] ?? '', address: s.drafts.find((d) => d.layout === layout)?.address ?? s.pages.find((p) => p.layout === layout && !p.post && !p.tag && !p.index)?.address ?? '' };
	const put = async (to: string, address: string, quiet: boolean) => {
		const done = await siteAct<{ address: string }>('POST', at(s.id, '/pages/parent'), { layout, parent: to, address }, quiet);
		await refresh(s.id);
		return done;
	};
	const done = await put(parent, '', false);
	if (!done) return false;
	history.push({
		name: parent ? t('Move Under') : t('Move to the Top'),
		undo: async () => void (await put(was.parent, was.address, true)),
		redo: async () => void (await put(parent, done.address, true))
	});
	return true;
}

/** Pages of the site given their Order (by layout key; 0 for none), one step: dragging one
    among its siblings numbers them all (docs/library/sites/a-site.md#order). Undoing gives each
    the Order it had. */
export async function setPageOrder(s: SiteInfo, order: Record<string, number>, name = t('Reorder Pages')): Promise<boolean> {
	const keys = Object.keys(order);
	if (!keys.length) return false;
	const was = Object.fromEntries(keys.map((k) => [k, s.order?.[k] ?? 0]));
	const put = async (to: Record<string, number>, quiet: boolean) => {
		const done = await siteCall<{ order: Record<string, number> }>('POST', at(s.id, '/pages/order'), { order: to }, quiet);
		await refresh(s.id);
		return done;
	};
	if (!(await put(order, false))) return false;
	history.push({ name, undo: async () => void (await put(was, true)), redo: async () => void (await put(order, true)) });
	return true;
}

/** A page's or redirect's removal; undoing draws a page again with what it was published with
    (a post's from its record, as Publish Post does). Not a tag page's: its tag's posts keep it. */
export async function unpublishPage(s: SiteInfo, page: PublishedPage | null, address: string): Promise<boolean> {
	const into = history.into;
	const to = s.redirects[address];
	// What it was published with, which the list leaves out: Get Site has it.
	if (page && !page.post && !page.values) {
		const full = await engineCall<SiteInfo>('GET', at(s.id), undefined, { quiet: true });
		page = full?.pages.find((p) => p.address === address) ?? page;
	}
	const done = took(await siteAct<SiteInfo>('POST', at(s.id, '/pages/unpublish'), { address }));
	if (!done) return false;
	const back = async () => {
		if (page?.post) await siteCall('POST', at(s.id, '/posts/publish'), { post: page.post }, true);
		else if (page) await siteCall('POST', at(s.id, '/pages'), { layout: page.layout, address, values: page.values }, true);
		else if (to) await siteCall('POST', at(s.id, '/pages/move'), { address: to, to: address }, true).then(() => siteCall('POST', at(s.id, '/pages/move'), { address, to }, true));
		await refresh(s.id);
	};
	history.push({
		name: page ? t('Unpublish Page') : t('Remove Redirect'),
		undo: back,
		redo: async () => void took(await siteCall<SiteInfo>('POST', at(s.id, '/pages/unpublish'), { address }, true))
	}, into);
	return true;
}

/** A page moved, leaving a redirect; undoing moves it back, which takes the redirect away, and
    takes away the redirects moving back leaves (`movedBack`). Gives the address the engine placed
    it at (a translation's is under its language's prefix), null when it was refused. */
export async function movePage(s: SiteInfo, address: string, to: string): Promise<string | null> {
	const into = history.into;
	const done = took(await siteAct<SiteInfo>('POST', at(s.id, '/pages/move'), { address, to }));
	if (!done) return null;
	// Undo and redo name where it is, not what was typed: the redirect it left says so.
	const placed = done.redirects[address];
	if (!placed) return address;
	const move = async (a: string, b: string) => {
		const got = await siteCall<SiteInfo & MoveLeft>('POST', at(s.id, '/pages/move'), { address: a, to: b }, true);
		took(got);
		return got;
	};
	history.push({ name: t('Move Page'), undo: async () => void (await movedBack(s.id, (await move(placed, address))?.redirects_left ?? [])), redo: async () => void (await move(address, placed)) }, into);
	return placed;
}

/** What a move gives besides the site: the redirects it left (Move Page, Move Post). */
interface MoveLeft {
	redirects_left?: string[];
}

/** Undoing a move: the redirects moving back left where it had moved to (its subpages' too) are
    removed, so nothing leads from where it never was, and none that something else made. */
export async function movedBack(id: string, left: string[]): Promise<void> {
	for (const address of left) took(await siteCall<SiteInfo>('POST', at(id, '/pages/unpublish'), { address }, true));
	await refresh(id);
}

/** Pages made public or unlisted, one step; undoing sets each back. */
export async function setVisibility(s: SiteInfo, pages: PublishedPage[], unlisted: boolean): Promise<void> {
	const changing = pages.filter((p) => p.unlisted !== unlisted);
	const apply = async (ps: PublishedPage[], to: boolean, quiet: boolean) => {
		for (const p of ps) took(await siteAct<SiteInfo>('POST', at(s.id, '/pages/visibility'), { address: p.address, visibility: to ? 'unlisted' : 'public' }, quiet));
	};
	if (!changing.length) return;
	await apply(changing, unlisted, false);
	history.push({
		name: unlisted ? t('Make Unlisted') : t('Make Public'),
		undo: () => apply(changing, !unlisted, true),
		redo: () => apply(changing, unlisted, true)
	});
}

/** Pages drawn again with what they were published with, in the background (every page, given
    none); not undone, as drawing anew isn't. */
export async function publishAgain(s: SiteInfo, addresses?: string[]): Promise<{ addresses: string[] } | null> {
	const pages = addresses ? s.pages.filter((p) => addresses.includes(p.address)) : s.pages;
	const kinds = (s.post_types ?? []).flatMap((k) => [k.template, k.index_template]);
	const tags = (s.tag_templates ?? []).flatMap((k) => [k.template, k.post_template]);
	const own = [s.template, s.tag_template, s.page_template, s.index_template, ...kinds, ...tags];
	if (!(await savedFirst([...pages.flatMap((p) => [p.layout, findLayout(p.layout)?.template]), ...own]))) return null;
	return siteAct<{ addresses: string[] }>('POST', at(s.id, '/pages/again'), { addresses: addresses ?? null });
}

/** A site read again after a change another request made (a post's publishing). */
export async function refresh(id: string): Promise<void> {
	took(await engineCall<SiteInfo>('GET', at(id), undefined, { quiet: true }));
}

let pending: ReturnType<typeof setTimeout> | undefined;
const named = new Set<string>();
let every = false;
onDataChange((c) => {
	if (!sites.loaded || (c.what !== 'sites' && c.what !== '*' && c.what !== 'layouts' && c.what !== 'themes')) return;
	// A site's change reads that site again; a layout or a theme changed can put any site's page
	// behind, so they're all listed again, without their pages' values (H87).
	if (c.what === 'sites' && c.key && c.action === 'deleted') sites.list = sites.list.filter((s) => s.key !== c.key);
	else if (c.what === 'sites' && c.key) named.add(c.key);
	else every = true;
	clearTimeout(pending);
	pending = setTimeout(() => void reread(), 150);
});

async function reread(): Promise<void> {
	const keys = [...named];
	const all = every;
	named.clear();
	every = false;
	if (all) return loadSites();
	for (const key of keys) await refresh(key.replace(/^site:/, ''));
}
