/* One Sites editor's state (docs/editors/sites/README.md): the site shown, the view (Pages, Posts,
   Tags, Templates or Settings), its list searched, the selection and the row in the sidebar, the
   row being renamed, the post being written, what asks first, and what acts on the rows.
   SitesEditor.svelte makes one per area; its menus and keys are in `sites-menus.ts`, renaming and
   reordering in `site-row-edits.ts`. */

import { viewFor } from '#lib/app/interface.svelte.ts';
import { space as area_space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';
import { shows } from '#lib/app/project.svelte.ts';
import { Picking } from '#lib/app/picking.svelte.ts';
import { report } from '#lib/app/engine.svelte.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { createOfType, editedName, layouts, showLayout } from '../layout/layouts.svelte.ts';
import { PostDraft } from './post-draft.svelte.ts';
import { loadPosts, movePost, newPost, posts, publishPost } from './site-posts.svelte.ts';
import { askDeletePages, askDeletePosts, askRemove, askUnpublish } from './sites-asks.ts';
import { branch, pageTree, type PageTree } from './page-tree.ts';
import { counted, EVERY_LANGUAGE, narrowed, POSTS, sameAddress, siteRows, siteTypes, sortRows, type SiteRow, type SiteView } from './site-rows.ts';
import { searchedTags, tagRows, type TagRow } from './site-tags.ts';
import { searchedTemplates, templateRows, type TemplateRow } from './site-templates.ts';
import { createSite, deleteSite, findSite, movePage, newPage, publishAgain, publishPage, setVisibility, sites, type SiteInfo } from './sites.svelte.ts';

export interface SitesSpace extends Record<string, unknown> {
	/** The site shown, by key; the first the browser lists when it's gone, or outside the
	    project. */
	site: string | null;
	/** In a project, every site listed, not only the project's (docs/library/projects.md). */
	all_projects?: boolean;
	/** The row in the sidebar (a post's record id, or an address), and what else is selected. */
	selected: string | null;
	picked?: string[];
	query: string;
	/** What's shown: its Pages, its Posts, its tags, its templates, or its settings. */
	view: SiteView;
	/** The Settings view's tab (docs/editors/sites/settings.md#settings). */
	settings_tab?: string;
	/** Each list's columns' widths at Resolution Scale 1, by view, then column. */
	column_widths?: Record<string, Record<string, number>>;
	/** In Posts, the post type shown, by id: Posts at first
	    (docs/editors/sites/settings.md#post-types). */
	type?: string;
	/** The post being written, by its record's id; the list while none is. */
	writing: string | null;
	/** The views (T) and the sidebar (N) open. */
	toolbar: boolean;
	sidebar: boolean;
	/** The sidebar's tab: the row's. */
	tab: 'row';
	/** In Pages, the Pages whose subpages are folded away, by layout key, for each site by its key
	    (docs/editors/sites/list-and-sidebar.md#the-tree). */
	folded?: Record<string, string[]>;
	/** The language the Pages and Posts lists show, by its tag; every language's at first
	    (`EVERY_LANGUAGE`, docs/editors/sites/list-and-sidebar.md#languages). */
	language?: string;
}

export const sitesSpace = (area: AreaLeaf) =>
	area_space<SitesSpace>(area, 'sites', () => ({ site: null, selected: null, query: '', view: 'pages', writing: null, toolbar: true, sidebar: true, tab: 'row' }));

/** Show a site in a Sites editor, its page or post at `selected` chosen, in the view it's in;
    with `write`, a post opened to be written, as a Posts list inside JIG opens one. */
export async function showSite(key: string, selected: string | null = null, write = false): Promise<void> {
	const area = await editorArea('sites');
	const view = selected && !selected.startsWith('/') && !selected.startsWith('layout:') ? 'posts' : 'pages';
	// A post's post type is the one whose table its record is in.
	const s = findSite(key);
	const table = view === 'posts' ? selected?.split(':')[0] : undefined;
	const type = (s && siteTypes(s, '').find((k) => k.table === table)?.id) || POSTS;
	// A site outside the window's project is shown all the same, the list widened to it.
	const wide = s && !shows(s.key) ? { all_projects: true } : {};
	if (area) Object.assign(sitesSpace(area), { site: key, selected, writing: write && view === 'posts' ? selected : null, query: '', view, type, ...wide });
}

/** Something to ask before it's done: what the confirm dialog says, and what it does. */
export interface Asking {
	title: string;
	description: string;
	label: string;
	go: () => void | Promise<void>;
}

export class SitesView {
	readonly #area: AreaLeaf;
	readonly #space: SitesSpace;
	readonly #pk: Picking;

	get area(): AreaLeaf {
		return this.#area;
	}

	get space(): SitesSpace {
		return this.#space;
	}

	get pk(): Picking {
		return this.#pk;
	}

	constructor(area: AreaLeaf) {
		this.#area = area;
		this.#space = sitesSpace(area);
		this.#pk = new Picking(this.#space, () => this.order);
	}

	/** The sites the browser lists: the window's project's, or every one with All Projects. */
	scoped = $derived(sites.list.filter((s) => shows(s.key, !!this.space.all_projects)));
	/** Sites made here, shown before the project's list has them. */
	#made = $state<string[]>([]);
	/** The site shown: the area's, while it's listed, else the first listed. */
	site = $derived.by(() => {
		const s = findSite(this.space.site);
		return s && (this.#made.includes(s.key) || this.scoped.includes(s)) ? s : this.scoped[0];
	});
	posted = $derived(this.site ? posts[this.site.id] : undefined);
	/** Every row of the site, then those the search and kind leave, sorted by the view options. */
	all = $derived(this.site ? siteRows(this.site, this.posted?.list ?? []) : []);
	/** The view shown; one saved before the views were, its Pages. */
	view = $derived<SiteView>(['pages', 'posts', 'tags', 'templates', 'settings'].includes(this.space.view) ? this.space.view : 'pages');
	/** How the Pages and Posts lists are sorted: Order (Pages by their Order, then title) at first. */
	sort = $derived(String(viewFor(this.area).sort ?? 'order'));
	/** A row's title as the list shows it: a Page's, its layout's name as the Layout Editor has it. */
	title = (r: SiteRow): string => (r.kind === 'page' ? editedName(r.layout) : undefined) || r.title;
	/** The site's languages, main first, when it has more than one; and the one the lists show,
	    every one's while it's none of them. */
	languages = $derived(this.site?.languages?.length && this.site.language ? [this.site.language, ...this.site.languages] : []);
	language = $derived(this.languages.includes(this.space.language ?? '') ? (this.space.language as string) : EVERY_LANGUAGE);
	/** The site's post types, Posts first; and the one Posts shows, Posts if it's gone. */
	types = $derived(this.site ? siteTypes(this.site, t('Posts')) : []);
	kind = $derived(this.types.find((k) => k.id === this.space.type) ?? this.types[0]);
	/** In Pages, the Pages whose subpages are folded away, by layout key. */
	folded = $derived(new Set(this.site ? (this.space.folded?.[this.site.key] ?? []) : []));
	/** The Pages view's rows as a tree, each Page under its parent, flattened into the rows shown:
	    sorted among its siblings, folded ones' hidden, a search's matches with the rows above them. */
	tree = $derived.by((): PageTree | null => {
		if (this.view !== 'pages') return null;
		const v = viewFor(this.area);
		const listed = sortRows(narrowed(this.all, '', 'pages', POSTS, this.language), this.sort, !!v.reverse, this.site?.order, this.title);
		const q = this.space.query;
		const shown = q.trim() ? new Set(narrowed(listed, q, 'pages').map((r) => r.key)) : undefined;
		return pageTree(listed, this.site?.parents ?? {}, this.folded, shown);
	});
	/** The Pages or Posts view's rows, searched and sorted by the view options. */
	rows = $derived.by(() => {
		if (this.tree) return this.tree.rows;
		if (this.view !== 'posts') return [];
		const v = viewFor(this.area);
		return sortRows(narrowed(this.all, this.space.query, this.view, this.kind?.id ?? POSTS, this.language), this.sort, !!v.reverse, this.site?.order, this.title);
	});
	/** How many each list has, for the views' counts: `pages`, and each post type's by its id. */
	counts = $derived(counted(this.all));
	/** The Templates view's rows: every web template, with what the site draws in each. */
	templates = $derived(this.site ? searchedTemplates(templateRows(this.site, layouts.list, this.posted?.list ?? []), this.space.query) : []);
	/** The Tags view's rows: every tag of the site's posts, and those searched. */
	allTags = $derived(this.site ? tagRows(this.site, this.posted?.list ?? []) : []);
	tags = $derived(searchedTags(this.allTags, this.space.query));
	order = $derived(this.view === 'templates' ? this.templates.map((r) => r.key) : this.view === 'tags' ? this.tags.map((r) => r.key) : this.rows.map((r) => r.key));
	/** The row in the sidebar, and every row selected; in Templates, the template; in Tags, the
	    tag. */
	row = $derived(this.view === 'templates' || this.view === 'tags' ? undefined : this.all.find((r) => r.key === this.space.selected));
	template = $derived<TemplateRow | undefined>(this.view === 'templates' ? this.templates.find((r) => r.key === this.space.selected) : undefined);
	tag = $derived<TagRow | undefined>(this.view === 'tags' ? this.tags.find((r) => r.key === this.space.selected) : undefined);
	chosen = $derived(this.pk.chosen.map((k) => this.all.find((r) => r.key === k)).filter((r): r is SiteRow => !!r));

	asking = $state<Asking | null>(null);
	/** New Page… is open. */
	adding = $state(false);
	/** Move…: the row whose address is being typed. */
	moving = $state<SiteRow | null>(null);
	/** Schedule…: the post whose time is being chosen. */
	scheduling = $state<SiteRow | null>(null);
	/** F2, Rename: the row whose name is being typed in place, by key, and what's typed. */
	renaming = $state<string | null>(null);
	new_name = $state('');

	/** A Page's subpages folded away or shown again; with `all`, every Page under it too, as
	    Shift+click does. `open` sets it rather than toggling. */
	fold(r: SiteRow, all = false, open?: boolean): void {
		const s = this.site;
		const tree = this.tree;
		if (!s || !tree?.kids.has(r.key)) return;
		const now = new Set(this.folded);
		const shut = open === undefined ? !now.has(r.layout) : !open;
		const by = new Map(this.all.map((x) => [x.key, x.layout]));
		const layouts = [r.layout, ...(all ? branch(tree, r.key).map((k) => by.get(k) ?? '') : [])];
		for (const l of layouts) if (l) (shut ? now.add(l) : now.delete(l));
		this.space.folded = { ...(this.space.folded ?? {}), [s.key]: [...now] };
	}

	/** The post being written, made when the area's `writing` names one (`follow`). */
	draft = $state.raw<PostDraft | null>(null);

	/** The post being written kept to the area's `writing`, from an effect of the editor's. */
	follow(id: string | null): void {
		if (this.draft?.id === id) return;
		this.draft?.close();
		this.draft = id ? new PostDraft(id) : null;
	}

	/** The site's posts asked for while it's shown. */
	load(): void {
		if (this.site) void loadPosts(this.site);
	}

	show(key: string): void {
		Object.assign(this.space, { site: key, selected: null, picked: [], writing: null });
	}

	/** Another view, its selection and search its own; in Posts, a post type's (Posts, given
	    none). */
	go(view: SiteView, type: string = POSTS): void {
		if (view === this.view && (view !== 'posts' || type === this.kind?.id) && !this.space.writing) return;
		Object.assign(this.space, { view, type, selected: null, picked: [], writing: null, query: '' });
	}

	/** A new site, or one started from a starter (`simple`), shown at once. */
	async newSite(starter = ''): Promise<void> {
		const s = await createSite(starter);
		if (s) this.#made = [...this.#made, s.key];
		if (s) Object.assign(this.space, { site: s.key, selected: null, writing: null, tab: 'site', sidebar: true });
	}

	askDelete(s: SiteInfo): void {
		this.asking = {
			title: t('Delete “{name}”?', { name: s.name }),
			description: t('Everything it published is deleted, and that can’t be undone. Its Pages and templates stay in the library as layouts, Pages of no site, open where they’re open; its posts and submissions stay in their tables.'),
			label: t('Delete Site'),
			go: async () => {
				if (await deleteSite(s)) Object.assign(this.space, { site: null, selected: null, writing: null });
			}
		};
	}

	/** A new post of the post type shown in Posts, or Posts' from any other view. */
	async newPost(): Promise<void> {
		if (!this.site) return;
		const kind = this.view === 'posts' ? this.kind : this.types[0];
		if (!kind?.table) return void report('warning', rpt('“{site}” has no posts table: name one in its Settings', { site: this.site.name }));
		const made = await newPost(this.site, kind.id);
		if (made) Object.assign(this.space, { view: 'posts', type: kind.id, query: '', selected: made.id, picked: [], writing: made.id });
	}

	/** A new Page in the site, a draft until it's published, opened in the Layout Editor to
	    build; the list shows it under Pages, under `parent` (a Page's row) when it's a subpage,
	    that row unfolded. */
	async newPage(parent?: SiteRow): Promise<void> {
		if (!this.site) return;
		const made = await newPage(this.site, undefined, parent?.layout);
		if (made && parent) this.fold(parent, false, true);
		if (!made) return;
		Object.assign(this.space, { view: 'pages', query: '', selected: made.layout, picked: [], writing: null });
		await showLayout(made.layout, true);
	}

	/** A new web template, opened in the Layout Editor, with Back to here when it takes this
	    area. */
	async newTemplate(): Promise<void> {
		const made = await createOfType('web_template');
		if (!made) return;
		Object.assign(this.space, { view: 'templates', query: '', selected: made.key, picked: [] });
		await showLayout(made.key, true);
	}

	/** A draft Page published at its draft address, saved first; over a page that's there it
	    asks first. */
	publishDraft(r: SiteRow): void {
		const s = this.site;
		if (!s || !r.draft) return;
		const go = async () => {
			const done = await publishPage(s, r.draft!.layout, r.address);
			if (done) Object.assign(this.space, { selected: done.address, picked: [] });
		};
		const there = s.pages.find((p) => sameAddress(p.address, r.address));
		if (!there) return void go();
		this.asking = {
			title: t('Replace the page at {address}?', { address: there.address }),
			description: t('“{title}” is published there now; publishing replaces it, and it’s kept as a draft of the site.', { title: there.title }),
			label: t('Publish'),
			go
		};
	}

	/** Double-click, Enter: a post written here, a page's layout in the Layout Editor. */
	open(r: SiteRow): void {
		if (r.kind === 'post') Object.assign(this.space, { selected: r.key, writing: r.key });
		else if (r.layout) void showLayout(r.layout);
	}

	/** A template opened in the Layout Editor. */
	openTemplate(r: TemplateRow): void {
		if (r.type) void showLayout(r.key);
	}

	closeWriting(): void {
		this.space.writing = null;
	}

	/** A tag's posts: Posts searched for it. */
	showTagged(r: TagRow): void {
		Object.assign(this.space, { view: 'posts', type: POSTS, selected: null, picked: [], writing: null, query: r.tag });
	}

	/** Tags' pages drawn again in the background. */
	againTags(rows: TagRow[]): Promise<void> {
		return this.again(rows.flatMap((r) => (r.page ? this.all.filter((x) => x.page === r.page) : [])));
	}

	/** A post type's name, Posts' in words. */
	typeName(id: string): string {
		return this.types.find((k) => k.id === id)?.name ?? id;
	}

	async publish(r: SiteRow): Promise<void> {
		if (r.draft) return this.publishDraft(r);
		if (this.site && r.post) await publishPost(this.site, r.post);
	}

	askUnpublish(rows: SiteRow[]): void {
		askUnpublish(this, rows);
	}

	askDeletePosts(rows: SiteRow[]): void {
		askDeletePosts(this, rows);
	}

	askDeletePages(rows: SiteRow[]): void {
		askDeletePages(this, rows);
	}

	/** X or Delete over the rows selected: drafts deleted, Pages' or posts', asked first; what's
	    published unpublished first. */
	askRemove(rows: SiteRow[]): void {
		askRemove(this, rows);
	}

	async move(r: SiteRow, to: string): Promise<void> {
		const s = this.site;
		if (!s || !to.trim() || to === r.address) return;
		const ok = r.post ? !!(await movePost(s, r.post, to)) : await movePage(s, r.address, to);
		if (ok && !r.post) this.space.selected = to.startsWith('/') ? to : `/${to}`;
	}

	/** The published pages selected made public or unlisted, one step. A draft's is its record's,
	    set in its fields. */
	visibility(rows: SiteRow[], unlisted: boolean): Promise<void> {
		const pages = rows.flatMap((r) => (r.page && r.kind !== 'redirect' ? [r.page] : []));
		return this.site ? setVisibility(this.site, pages, unlisted) : Promise.resolve();
	}

	/** The rows given, or every page of `s` (the site shown, given none), drawn again in the
	    background. */
	async again(rows?: SiteRow[], s: SiteInfo | undefined = this.site): Promise<void> {
		if (!s) return;
		const at = rows?.flatMap((r) => (r.page ? [r.page.address] : []));
		if (at && !at.length) return;
		const got = await publishAgain(s, at);
		if (got) report('info', rpt(['Publishing {n} page again', 'Publishing {n} pages again'], { n: got.addresses.length }));
	}
}
