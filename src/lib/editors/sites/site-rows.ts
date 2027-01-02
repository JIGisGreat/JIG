/* The Sites editor's lists (docs/editors/sites/list-and-sidebar.md#the-list): a site's pages,
   posts, tag pages, redirects and draft Pages as rows, searched, split between its Pages and Posts
   views (tag pages are the Tags view's, `site-tags.ts`) and sorted. Without the page, so
   `npm run test:editor` runs it (./site-rows.test.ts). */

import { matches } from '#lib/utils/search.ts';

/** A page as the engine keeps it in its site (`sites/store.py`'s `Published`, with `url` and
    `behind` from Get Site). Its `values` only from Get Site: List Sites leaves them out. */
export interface PublishedPage {
	address: string;
	/** The language it's in, by its tag: the site's Language for the main one. */
	language?: string;
	layout: string;
	title: string;
	values?: Record<string, unknown>;
	published: string;
	still: string[];
	post: string;
	description: string;
	date: string;
	tags: string[];
	tag: string;
	unlisted: boolean;
	url: string;
	behind: boolean;
	/** A Page's: the Web Template it was drawn in, by key; '' for none
	 * (docs/library/sites/building-a-site.md#slots). */
	template?: string;
	/** A Page another site has as its own, that site's key: published here before a Page
	    belonged to one site, and kept, but published only there
	    (docs/library/sites/a-site.md#a-sites-pages). */
	elsewhere?: string;
	/** A post's post type, '' for Posts; an index page's, the post type it lists
	    (docs/library/sites/posts.md#post-types). */
	post_type?: string;
	index?: string;
}

/** Posts, the post type every site has, made of the site's own fields. */
export const POSTS = 'posts';

/** A stream of posts beside Posts (`sites/post_types.py`'s `PostType`). */
export interface PostType {
	id: string;
	name: string;
	table: string;
	template: string | null;
	address: string;
	index_template: string | null;
	index_address: string;
}

/** One tag's own templates: its tag page's, and its posts', each over the site's. */
export interface TagTemplate {
	tag: string;
	template: string | null;
	post_template: string | null;
}

/** A Page of the site's not yet published, and the address it's to have. */
export interface DraftPage {
	layout: string;
	address: string;
	/** As a published page's. */
	language?: string;
	title: string;
}

/** A site as Get Site gives it. */
export interface SiteInfo {
	key: string;
	id: string;
	name: string;
	address: string;
	theme: string | null;
	side: 'light' | 'dark' | 'both';
	posts: string;
	template: string | null;
	tag_template: string | null;
	/** The Web Template its Pages are drawn in, unless one names its own. */
	page_template: string | null;
	submissions: string;
	/** The pages its Pages list holds, by target, in order; none, every Page by address. */
	menu: string[];
	/** Where a post with no address of its own is published: `{year}`, `{month}`, `{day}` and `{slug}` filled in. */
	post_address: string;
	/** What a page with no description of its own says, and a link to it shows where it's shared. */
	description: string;
	/** Its icon and share picture: an image resource (`image:<id>`) or a file, kept by reference. */
	icon: string;
	image: string;
	/** Whether its pages end with a link to JIG's source
	 * (docs/library/sites/publishing-basics.md#source-code-link). */
	source_link: boolean;
	/** The language its pages are written in, a BCP 47 tag; '' for JIG's
	 * (docs/library/sites/publishing-basics.md#language). */
	language?: string;
	/** Its other languages, each under a prefix of its tag (`/fr/`), and each Page's and post's
	 * language and original, by target, those in the main language with none
	 * (docs/library/sites/languages.md). */
	languages?: string[];
	translations?: Record<string, { language: string; of: string }>;
	/** Posts' index page, its other post types and its tags' own templates (E133). */
	index_template: string | null;
	index_address: string;
	post_types: PostType[];
	tag_templates: TagTemplate[];
	/** Post types' names in each language, by type id and language tag. */
	type_names?: Record<string, Record<string, string>>;
	pages: PublishedPage[];
	/** Its Pages not yet published. */
	drafts: DraftPage[];
	/** Each Page's parent Page, both by layout key; a Page at the top has none
	    (docs/library/sites/a-site.md#subpages). */
	parents?: Record<string, string>;
	/** Each Page's Order, by layout key; a Page with none is 0 (docs/library/sites/a-site.md#order). */
	order?: Record<string, number>;
	redirects: Record<string, string>;
	/** The language each redirect's address is in, as a page's. */
	redirect_languages?: Record<string, string>;
	url: string;
	folder: string;
	/** The other sites with the same address, which only one of is read at
	 * (docs/library/sites/public-server.md#which-site); two are refused now, but
	 * two from before are kept. */
	same_address?: { key: string; name: string }[];
	/** The sites on its host whose address is inside its own, or its inside theirs (`within`):
	 * the inner one is read under its path, so the outer one's pages there aren't
	 * (docs/library/sites/public-server.md#which-site). */
	nested?: { key: string; name: string; address: string; within: boolean }[];
	/** Made with it by a starter (docs/library/sites/a-site.md#starters): its sample Pages, by layout
	 * key, and posts, by record id. */
	samples?: { pages: string[]; posts: string[] };
}

/** A post as List Posts gives it. */
export interface PostInfo {
	id: string;
	title: string;
	status: 'draft' | 'scheduled' | 'published';
	date: string;
	address: string;
	url: string;
	published: string;
	changed: boolean;
	unlisted: boolean;
	template: string;
	behind: boolean;
	/** Its post type's id. */
	type?: string;
	/** Its tags, as its record names them. */
	tags?: string[];
	/** Move Post: the redirects the move left, for undoing it. */
	redirects_left?: string[];
}

/** A site's post types, Posts first, made of its own fields, `posts` its name. */
export function siteTypes(site: SiteInfo, posts: string): PostType[] {
	const first: PostType = {
		id: POSTS, name: posts, table: site.posts, template: site.template, address: site.post_address,
		index_template: site.index_template ?? null, index_address: site.index_address ?? '/posts/'
	};
	return [first, ...(site.post_types ?? [])];
}

export type RowKind = 'page' | 'post' | 'tag' | 'index' | 'redirect';
export type RowStatus = 'published' | 'unlisted' | 'draft' | 'scheduled' | 'redirect';
/** The editor's views (docs/editors/sites/the-editor.md#views): two lists, the tags, the
    templates, the settings. */
export type SiteView = 'pages' | 'posts' | 'tags' | 'templates' | 'settings';

/** One row of the list: a page (published, or a draft), a post (published or not), a tag page
    or a redirect. */
export interface SiteRow {
	/** A post's record id; a draft Page's layout key; the address of anything else. */
	key: string;
	kind: RowKind;
	title: string;
	address: string;
	status: RowStatus;
	/** The layout it's drawn from: a page's, a post's or a tag page's Web Template. */
	layout: string;
	/** A Page's Web Template it's drawn in; '' for none. */
	template: string;
	/** A post's date; when anything else was published. */
	date: string;
	/** A post changed since it was published. */
	changed: boolean;
	/** Drawn from a layout, theme or template that's changed since. */
	behind: boolean;
	/** A redirect's address it sends on to. */
	to: string;
	/** A redirect to an address where nothing's published now: its page was unpublished
	    (docs/library/sites/publishing.md#unpublishing-and-moving). */
	nowhere?: boolean;
	/** The post type a post or an index page is of; Posts for a tag page; '' for the rest. */
	type: string;
	page?: PublishedPage;
	post?: PostInfo;
	/** A draft Page's. */
	draft?: DraftPage;
	/** The language it's in, by its tag: the site's Language for the main one, '' for a site
	    without one (docs/library/sites/languages.md). */
	language: string;
}

/** What a row is a translation of or in, as the site keeps it: `page:<key>` or `post:<id>`; ''
    for a tag page, an index page or a redirect, which have no translations. */
export const targetOf = (r: SiteRow): string => (r.kind === 'post' ? `post:${r.key}` : r.kind === 'page' ? `page:${r.layout}` : '');

/** The language a post or a Page's draft says it's in before it's published: the one the site
    keeps for it, else its main one. */
const kept = (site: SiteInfo, target: string): string => site.translations?.[target]?.language || site.language || '';

/** A row's group (docs/library/sites/languages.md#translations): the original it's a translation
    of, as the site keeps it ('' for none), and the group's other members there are rows of, the
    original first. */
export function translationsOf(site: SiteInfo, rows: SiteRow[], row: SiteRow): { of: string; others: SiteRow[] } {
	const target = targetOf(row);
	const of = site.translations?.[target]?.of ?? '';
	const first = of || target;
	const group = [first, ...Object.entries(site.translations ?? {}).filter(([, v]) => v.of === first).map(([t]) => t)];
	const others = group.filter((t) => t !== target).map((t) => rows.find((r) => targetOf(r) === t)).filter((r): r is SiteRow => !!r);
	return { of, others };
}

/** Where the engine puts a page in `language` given the address `typed`
    (docs/library/sites/languages.md#addresses): under its language's prefix, when it's typed
    without one; '' when that's what was typed, or it's under another language's, which is
    refused. */
export function placedAt(site: SiteInfo, language: string, typed: string): string {
	const others = site.languages ?? [];
	const said = typed.trim();
	if (!said || !others.includes(language)) return '';
	const at = said.startsWith('/') ? said : `/${said}`;
	const closed = at.endsWith('/') ? at : `${at}/`;
	const low = closed.toLowerCase();
	return others.some((tag) => low.startsWith(`/${tag.toLowerCase()}/`)) ? '' : `/${language.toLowerCase()}${closed}`;
}

/** A row's language as its list's mark says it: the tag's language alone (`FR`), or all of it
    where two of the site's share one (`pt-BR` and `pt-PT`). */
export function shortTag(tag: string, languages: string[]): string {
	const [first] = tag.split('-');
	return (languages.filter((x) => x.split('-')[0] === first).length > 1 ? tag : first).toUpperCase();
}

/** A row's date as the list shows it: the day in the viewer's time zone (`zone` for a test), in
    the app's locale and its medium date format, as the sidebar's; a post's date is a moment kept in
    UTC, so slicing its text gives another day late in the evening. Empty for none. */
export function rowDate(iso: string, locale?: string, zone?: string): string {
	const at = new Date(iso);
	if (!iso || Number.isNaN(at.getTime())) return '';
	return at.toLocaleDateString(locale, { dateStyle: 'medium', timeZone: zone });
}

const moment = (iso: string) => (Number.isNaN(Date.parse(iso)) ? 0 : Date.parse(iso));

/** Every row of a site: its posts (each with its page, if it's published), its other pages and
    tag pages, its draft Pages, then its redirects. */
export function siteRows(site: SiteInfo, posts: PostInfo[]): SiteRow[] {
	const out: SiteRow[] = [];
	const by_post = new Map(site.pages.filter((p) => p.post).map((p) => [p.post, p]));
	for (const post of posts) {
		const page = by_post.get(post.id);
		const shown = post.status === 'published' && post.unlisted ? 'unlisted' : post.status;
		out.push({
			key: post.id, kind: 'post', title: post.title, address: page?.address ?? post.address, status: shown,
			layout: page?.layout ?? post.template, template: '', date: post.date, changed: post.changed, behind: post.behind, to: '',
			type: post.type ?? POSTS, page, post, language: page?.language ?? kept(site, `post:${post.id}`)
		});
	}
	for (const page of site.pages) {
		if (page.post) continue;
		out.push({
			key: page.address, kind: page.tag ? 'tag' : page.index ? 'index' : 'page', title: page.title, address: page.address,
			status: page.unlisted ? 'unlisted' : 'published', layout: page.layout, template: page.template ?? '', date: page.published,
			changed: false, behind: page.behind, to: '', type: page.index || (page.tag ? POSTS : ''), page, language: page.language ?? site.language ?? ''
		});
	}
	for (const d of site.drafts ?? []) {
		out.push({
			key: d.layout, kind: 'page', title: d.title, address: d.address, status: 'draft', layout: d.layout, template: '',
			date: '', changed: false, behind: false, to: '', type: '', draft: d, language: d.language ?? kept(site, `page:${d.layout}`)
		});
	}
	for (const [at, to] of Object.entries(site.redirects)) {
		const nowhere = !site.pages.some((p) => p.address === to);
		out.push({ key: at, kind: 'redirect', title: '', address: at, status: 'redirect', layout: '', template: '', date: '', changed: false, behind: false, to, type: '', nowhere, language: site.redirect_languages?.[at] ?? site.language ?? '' });
	}
	return out;
}

const posts_list = (r: SiteRow) => r.kind === 'post' || r.kind === 'tag' || r.kind === 'index';

/** The list a row is in: a post and its post type's index page in their post type's (`posts`
    for Posts), and a redirect to any of them (`posted`, their addresses and post types) with it;
    a tag page (made from the posts' tags) in Tags (`tags`), which lists it as its tag's; a Page, a
    draft Page and any other redirect in Pages (`pages`). */
export function listOf(r: SiteRow, posted: Map<string, string>): string {
	if (r.kind === 'tag') return 'tags';
	if (posts_list(r)) return r.type || POSTS;
	return (r.kind === 'redirect' && posted.get(r.to)) || 'pages';
}

/** The view a row is listed in, Pages, Posts or Tags, whatever its post type. */
export function viewOf(r: SiteRow, posted: Map<string, string>): 'pages' | 'posts' | 'tags' {
	const list = listOf(r, posted);
	return list === 'pages' || list === 'tags' ? list : 'posts';
}

/** Every language, as the editor's language filter has it. */
export const EVERY_LANGUAGE = 'all';

/** The rows a view, a post type (in Posts), a language (by its tag, or `EVERY_LANGUAGE`) and a
    search leave: a row's title, address and tags (a post's own, or its page's) are searched. */
export function narrowed(rows: SiteRow[], query: string, view: SiteView, type: string = POSTS, language: string = EVERY_LANGUAGE): SiteRow[] {
	const posted = new Map(rows.filter(posts_list).map((r) => [r.address, r.type || POSTS]));
	const want = view === 'posts' ? type : view;
	return rows.filter((r) => listOf(r, posted) === want && (language === EVERY_LANGUAGE || r.language === language) && matches(query, r.title, r.address, r.to, ...(r.post?.tags ?? r.page?.tags ?? [])));
}

/** How many rows each list has: `pages`, and each post type's by its id. */
export function counted(rows: SiteRow[]): Record<string, number> {
	const posted = new Map(rows.filter(posts_list).map((r) => [r.address, r.type || POSTS]));
	const out: Record<string, number> = {};
	for (const r of rows) {
		const list = listOf(r, posted);
		out[list] = (out[list] ?? 0) + 1;
	}
	return out;
}

const ORDER: Record<RowKind, number> = { page: 0, post: 1, index: 2, tag: 3, redirect: 4 };

/** A Page's Order (`order`, by layout key), 0 for none or for a row that isn't a Page's. */
export const orderOf = (r: SiteRow, order: Record<string, number> = {}): number => (r.kind === 'page' ? (order[r.layout] ?? 0) : 0);

/** The rows sorted by a column: `order` (Pages by their Order then title, the engine's
    `links.ordered`; posts the latest first), `name` (the title, a redirect by its address),
    `address`, `status`, `layout`, `date` (the latest first, as a blog lists them) or `kind`;
    `reverse` the other way. A Page's title is `title(r)`, its layout's name as the editor has it. */
export function sortRows(rows: SiteRow[], by: string, reverse: boolean, order: Record<string, number> = {}, title = (r: SiteRow) => r.title): SiteRow[] {
	// Each row's once, not once a comparison: a Page's title is looked up.
	const kept = new Map<SiteRow, string>();
	const text = (r: SiteRow) => {
		let got = kept.get(r);
		if (got === undefined) kept.set(r, (got = (by === 'address' ? r.address : by === 'status' ? r.status : by === 'layout' ? r.layout : title(r) || r.address).toLowerCase()));
		return got;
	};
	const cmp = (a: SiteRow, b: SiteRow): number => {
		if (by === 'date') return moment(b.date) - moment(a.date);
		if (by === 'kind') return ORDER[a.kind] - ORDER[b.kind] || text(a).localeCompare(text(b));
		if (by === 'order') {
			if (a.kind !== b.kind) return ORDER[a.kind] - ORDER[b.kind];
			if (a.kind === 'post') return moment(b.date) - moment(a.date);
			return orderOf(a, order) - orderOf(b, order) || text(a).localeCompare(text(b)) || a.address.localeCompare(b.address);
		}
		return text(a).localeCompare(text(b)) || a.address.localeCompare(b.address);
	};
	const sorted = [...rows].sort(cmp);
	return reverse ? sorted.reverse() : sorted;
}

/** An address typed as the engine keeps it (`sites/store.py`'s `address_of`): a `/` at each end,
    no empty parts. */
export function siteAddress(text: string): string {
	const parts = text.trim().split('/').filter(Boolean);
	return `/${parts.map((p) => `${p}/`).join('')}`;
}

/** Whether two addresses are one to the engine, which tells them apart ignoring case. */
export const sameAddress = (a: string, b: string): boolean => siteAddress(a).toLowerCase() === siteAddress(b).toLowerCase();
