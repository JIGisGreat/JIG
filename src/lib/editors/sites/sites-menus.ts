/* The Sites editor's menus and keys (docs/editors/sites/the-editor.md#keys): Site, Page (and a
   row's right-click), Tag and Template in their views, View (the views among them), and the keys,
   for one SitesView. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { BrowserEntry, BrowserMenu } from '#lib/components/data-block-browser.ts';
import { byName } from '#lib/app/browser-entries.ts';
import { nativeName, t, tip } from '#lib/i18n/i18n.svelte.ts';
import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
import { layout } from '#lib/app/layout.svelte.ts';
import { sortItems } from '#lib/app/list-view.ts';
import { typing } from '#lib/app/undo.svelte.ts';
import { toast } from '#lib/state/toast.svelte.ts';
import { overlayOpen } from '#lib/utils/overlay_open.ts';
import { showLayout } from '../layout/layouts.svelte.ts';
import { parentChoices } from './page-tree.ts';
import { EVERY_LANGUAGE, POSTS, targetOf, translationsOf, type SiteRow, type SiteView } from './site-rows.ts';
import { renamable, startRename } from './site-row-edits.ts';
import type { TagRow } from './site-tags.ts';
import type { TemplateRow } from './site-templates.ts';
import { deleteTag, loadPosts } from './site-posts.svelte.ts';
import { setPageParent, updateSite, type SiteInfo } from './sites.svelte.ts';
import { newTranslation } from './translations.svelte.ts';
import { simpleSiteAbout } from './site-words.ts';
import type { SitesView } from './sites-view.svelte.ts';

/** The sites to switch to, for the header's browser: New Site, then the sites by name, the
    window's project's unless All Projects is on. */
export function browseMenu(sv: SitesView): BrowserMenu {
	const all = byName(sv.scoped.map((s): BrowserEntry => ({
		id: s.key, label: s.name, icon: 'lucide:globe', description: s.address || undefined,
		checked: s.key === sv.site?.key, context: () => siteItems(sv, s), onclick: () => sv.show(s.key)
	})));
	return {
		create: [
			{ id: 'new', label: t('New Site'), icon: 'lucide:plus', description: tip('A site to publish pages and posts to'), onclick: () => void sv.newSite() },
			{ id: 'simple', label: t('New Simple Site'), icon: 'lucide:layout-template', description: simpleSiteAbout(), onclick: () => void sv.newSite('simple') }
		],
		recent: [],
		all
	};
}

/** What acts on a whole site: open what's published, publish it all again, delete it. */
export function siteItems(sv: SitesView, s: SiteInfo | undefined): MenuButtonItem[] {
	const behind = s?.pages.filter((p) => p.behind).length ?? 0;
	return [
		{ id: 'new', label: t('New Site'), icon: 'lucide:plus', onclick: () => void sv.newSite() },
		{ id: 'simple', label: t('New Simple Site'), icon: 'lucide:layout-template', description: simpleSiteAbout(), onclick: () => void sv.newSite('simple') },
		{ id: 'settings', label: t('Site Settings'), icon: 'lucide:settings', disabled: !s, onclick: () => s && settings(sv, s) },
		{
			id: 'open', label: t('Open in Browser'), icon: 'lucide:external-link', separator: true, disabled: !s?.url,
			description: s?.url ? undefined : tip('Its address is set in its settings, or the public server is on'),
			onclick: () => s?.url && window.open(`${s.url}/`, '_blank', 'noopener')
		},
		{
			id: 'again', label: t('Publish Everything Again'), icon: 'lucide:refresh-cw', disabled: !s?.pages.length,
			description: behind ? tip(['{n} page is drawn from what’s changed since', '{n} pages are drawn from what’s changed since'], { n: behind }) : tip('Every page drawn again in the theme and layouts as they are now'),
			onclick: () => s && void sv.again(undefined, s)
		},
		{ id: 'delete', label: t('Delete Site…'), icon: 'lucide:trash-2', separator: true, disabled: !s, onclick: () => s && sv.askDelete(s) }
	];
}

/** A site's Settings view: the one right-clicked in the header's browser shown first. */
function settings(sv: SitesView, s: SiteInfo): void {
	if (s.key !== sv.site?.key) sv.show(s.key);
	sv.go('settings');
}

/** The editor's views (docs/editors/sites/the-editor.md#views), as the toolbar lists them; `keys`
    are 1 to 5. */
export const VIEWS: { id: SiteView; label: () => string; icon: string }[] = [
	{ id: 'pages', label: () => t('Pages'), icon: 'lucide:file' },
	{ id: 'posts', label: () => t('Posts'), icon: 'lucide:file-text' },
	{ id: 'tags', label: () => t('Tags'), icon: 'lucide:tag' },
	{ id: 'templates', label: () => t('Templates'), icon: 'lucide:layout-template' },
	{ id: 'settings', label: () => t('Settings'), icon: 'lucide:settings' }
];

const published = (r: SiteRow) => !!r.page && r.kind !== 'redirect';

/** New Post, or in another post type's list, a new post of it. */
export const newPostLabel = (sv: SitesView): string =>
	sv.view === 'posts' && sv.kind && sv.kind.id !== POSTS ? t('New in {type}', { type: sv.kind.name }) : t('New Post');
const notYet = (r: SiteRow | undefined) => !!r && (r.status === 'draft' || r.status === 'scheduled');

/** What acts on the rows given (the one right-clicked, or every selected one). */
export function rowItems(sv: SitesView, rows: SiteRow[]): MenuButtonItem[] {
	const one = rows.length === 1 ? rows[0] : undefined;
	const pages = rows.filter(published);
	// Only what's published, or a post scheduled: a draft Page or post has nothing to take down.
	const unpublishable = rows.filter((r) => r.kind !== 'tag' && r.kind !== 'index' && r.status !== 'draft');
	const drafts = rows.filter((r) => r.kind === 'post' && r.status !== 'published' && r.status !== 'unlisted');
	const draftPages = rows.filter((r) => r.kind === 'page' && !!r.draft);
	const a_page = one?.kind === 'page' && !one.page?.elsewhere ? one : undefined;
	return [
		{ id: 'new-page', label: t('New Page'), icon: 'lucide:file-plus', disabled: !sv.site, description: tip('A Page of this site, a draft until it’s published, opened in the Layout Editor'), onclick: () => void sv.newPage() },
		{ id: 'new-subpage', label: t('New Subpage'), icon: 'lucide:file-plus-2', disabled: !a_page, description: tip('A Page under this one, its address under this one’s'), onclick: () => a_page && void sv.newPage(a_page) },
		{ id: 'new-post', label: newPostLabel(sv), icon: 'lucide:file-pen-line', disabled: !sv.site, onclick: () => void sv.newPost() },
		{ id: 'publish-page', label: t('Publish a Page…'), icon: 'lucide:send', disabled: !sv.site, onclick: () => (sv.adding = true) },
		translationItem(sv, one),
		{
			id: 'open', label: one?.kind === 'post' ? t('Write') : t('Open in Layout Editor'), icon: one?.kind === 'post' ? 'lucide:pencil' : 'lucide:layout-template',
			separator: true, disabled: !one || one.kind === 'redirect', onclick: () => one && sv.open(one)
		},
		{ id: 'rename', label: t('Rename'), icon: 'lucide:pencil-line', keys: t('F2', null, 'key'), disabled: !renamable(one), onclick: () => one && startRename(sv, one.key) },
		{
			id: 'view', label: t('View Published'), icon: 'lucide:external-link', disabled: !one?.page?.url,
			onclick: () => one?.page?.url && window.open(one.page.url, '_blank', 'noopener')
		},
		{
			id: 'publish', label: one?.status === 'published' || one?.status === 'unlisted' ? t('Publish Changes') : t('Publish'), icon: 'lucide:send', separator: true,
			disabled: !(one?.post || one?.draft) || (!notYet(one) && !one.changed && !one.behind),
			description: one?.draft ? tip('Published at its address, its unsaved changes saved first') : tip('Drawn in its web template from its record as it is now, the template’s unsaved changes saved first'),
			onclick: () => one && void sv.publish(one)
		},
		{ id: 'schedule', label: t('Schedule…'), icon: 'lucide:calendar-clock', disabled: !one?.post || one.status === 'published' || one.status === 'unlisted', onclick: () => (sv.scheduling = one ?? null) },
		{ id: 'again', label: t('Publish Again'), icon: 'lucide:refresh-cw', disabled: !pages.length, description: tip('Drawn again with what it was published with, in its layout and theme as they are now'), onclick: () => void sv.again(pages) },
		{ id: 'move', label: t('Move…'), icon: 'lucide:move-right', separator: true, disabled: !one || one.kind === 'tag' || one.kind === 'index' || one.kind === 'redirect' || !!one.draft, onclick: () => (sv.moving = one ?? null) },
		{ id: 'under', label: t('Move Under'), icon: 'lucide:corner-down-right', disabled: !a_page || !sv.site, children: a_page && sv.site ? underItems(sv, sv.site, a_page) : [] },
		{ id: 'public', label: t('Make Public'), icon: 'lucide:eye', disabled: !pages.some((r) => r.page?.unlisted), onclick: () => void sv.visibility(pages, false) },
		{ id: 'unlisted', label: t('Make Unlisted'), icon: 'lucide:eye-off', disabled: !pages.some((r) => !r.page?.unlisted), description: tip('Only for whoever has the link: left out of every list, the feed and search'), onclick: () => void sv.visibility(pages, true) },
		{ id: 'unpublish', label: t('Unpublish…'), icon: 'lucide:circle-off', separator: true, disabled: !unpublishable.length, onclick: () => sv.askUnpublish(unpublishable) },
		{ id: 'delete', label: t('Delete Post…'), icon: 'lucide:trash-2', disabled: !drafts.length, description: tip('A draft or scheduled post; a published one is unpublished first'), onclick: () => sv.askDeletePosts(drafts) },
		{ id: 'delete-page', label: t('Delete Page…'), icon: 'lucide:trash-2', disabled: !draftPages.length, description: deletePageAbout(rows, draftPages), onclick: () => sv.askDeletePages(draftPages) }
	];
}

/** Delete Page's tooltip: what it deletes, or why it's greyed. */
function deletePageAbout(rows: SiteRow[], drafts: SiteRow[]): MenuButtonItem['description'] {
	if (drafts.length) return tip('A draft Page and its layout; a published one is unpublished first');
	if (rows.some((r) => r.kind === 'page')) return tip('It’s published: unpublish it first, then delete the draft left behind');
	return tip('Select a draft Page to delete it');
}

/** New Translation: the row's Page or post copied into another of the site's languages, a draft
    to translate (docs/library/sites/languages.md#translations); offered once the site has more
    than one, the languages the row's group has already disabled. */
function translationItem(sv: SitesView, r: SiteRow | undefined): MenuButtonItem {
	const s = sv.site;
	const others = s?.languages ?? [];
	const can = !!s && !!r && (r.kind === 'post' || (r.kind === 'page' && !r.page?.elsewhere)) && others.length > 0;
	const mine = s && r ? (s.translations?.[targetOf(r)]?.language ?? '') : '';
	const taken = new Set(s && r && can ? translationsOf(s, sv.all, r).others.map((x) => x.language) : []);
	const tags = s?.language ? ['', ...others] : others;
	return {
		id: 'translate', label: t('New Translation'), icon: 'lucide:languages', disabled: !can,
		description: others.length ? tip('A copy in another of the site’s languages, a draft to translate') : tip('The site’s other languages are set in its Settings'),
		children: can && s && r ? tags.filter((tag) => tag !== mine).map((tag): MenuButtonItem => {
			const named = tag || s.language || '';
			return { id: `translate-${tag || 'main'}`, label: nativeName(named), description: named, disabled: taken.has(named), onclick: () => void translate(sv, s, targetOf(r), named) };
		}) : []
	};
}

/** New Translation, then its row selected, and a toast saying what's left to do, with the ways
    to do it: its name is what readers see, and its text is still the original's. */
async function translate(sv: SitesView, s: SiteInfo, of: string, language: string): Promise<void> {
	const made = await newTranslation(s, of, language);
	const key = made?.layout ?? made?.post;
	if (!made || !key || sv.site?.key !== s.key) return;
	if (made.post) await loadPosts(s);
	// A filter on another language, or a search, would hide it.
	const hidden = sv.language !== EVERY_LANGUAGE && sv.language !== made.language;
	Object.assign(sv.space, { selected: key, picked: [], query: '', ...(hidden ? { language: EVERY_LANGUAGE } : {}) });
	const here = () => sv.all.find((r) => r.key === key);
	const show = () => Object.assign(sv.space, { view: made.post ? 'posts' : 'pages', selected: key, picked: [], writing: null });
	const rename = { label: t('Rename'), onclick: () => (show(), startRename(sv, key)) };
	const open = { label: made.post ? t('Write') : t('Open in Layout Editor'), onclick: () => { const r = here(); if (r) sv.open(r); } };
	const name = (() => { const r = here(); return (r && sv.title(r)) || t('(No title)'); })();
	toast.info(t('Made “{name}”, a copy to translate: rename it and translate its text.', { name }), 10000, made.post ? [open] : [rename, open]);
}

/** Move Under's choices: the top, then every Page the row's Page can be under, by address
    (docs/editors/sites/list-and-sidebar.md#the-tree). */
function underItems(sv: SitesView, s: SiteInfo, r: SiteRow): MenuButtonItem[] {
	const now = s.parents?.[r.layout] ?? '';
	const put = (to: string) => void setPageParent(s, r.layout, to);
	return [
		{ id: 'top', label: t('None (at the top)'), checked: !now, onclick: () => !now || put('') },
		...parentChoices(sv.all, s.parents ?? {}, r.layout).map((p, i): MenuButtonItem => ({
			id: `under-${p.layout}`, label: p.title || p.address, description: p.address, separator: i === 0, checked: p.layout === now, onclick: () => p.layout === now || put(p.layout)
		}))
	];
}

/** What acts on a template in the Templates view: open it, or make it (or not) the site's Page,
    Post or Tag Template. */
export function templateItems(sv: SitesView, r: TemplateRow | undefined): MenuButtonItem[] {
	const s = sv.site;
	const web = r?.type === 'web_template';
	const use = (field: 'page_template' | 'template' | 'tag_template' | 'index_template', label: string, step: string): MenuButtonItem => {
		const on = !!r && !!s && s[field] === r.key;
		return { id: field, label, checked: on, disabled: !s || !r || (!web && !on), onclick: () => s && r && void updateSite(s, { [field]: on ? null : r.key }, step) };
	};
	return [
		{ id: 'new', label: t('New Web Template'), icon: 'lucide:plus', onclick: () => void sv.newTemplate() },
		{ id: 'open', label: t('Open in Layout Editor'), icon: 'lucide:layout-template', separator: true, disabled: !r?.type, onclick: () => r && sv.openTemplate(r) },
		{ ...use('page_template', t('The Site’s Page Template'), t('Change Page Template')), separator: true },
		use('template', t('The Site’s Post Template'), t('Change Post Template')),
		use('tag_template', t('The Site’s Tag Template'), t('Change Tag Template')),
		use('index_template', t('The Site’s Index Template'), t('Change Index Template'))
	];
}

/** What acts on a tag in the Tags view (docs/library/sites/posts.md#tags): its posts, renaming it
    in every post, its page's template, its tag page, and deleting it from every post. */
export function tagItems(sv: SitesView, r: TagRow | undefined): MenuButtonItem[] {
	const drawn = r?.template;
	return [
		{ id: 'posts', label: t('Show Its Posts'), icon: 'lucide:file-text', disabled: !r, onclick: () => r && sv.showTagged(r) },
		{ id: 'rename', label: t('Rename'), icon: 'lucide:pencil-line', keys: t('F2', null, 'key'), disabled: !r, onclick: () => r && startRename(sv, r.key) },
		{ id: 'open', label: t('Open Template in Layout Editor'), icon: 'lucide:layout-template', separator: true, disabled: !drawn, onclick: () => drawn && void showLayout(drawn) },
		{ id: 'view', label: t('View Published'), icon: 'lucide:external-link', disabled: !r?.page?.url, onclick: () => r?.page?.url && window.open(r.page.url, '_blank', 'noopener') },
		{ id: 'again', label: t('Publish Again'), icon: 'lucide:refresh-cw', disabled: !r?.page, description: tip('Its page drawn again in its template and theme as they are now'), onclick: () => r && void sv.againTags([r]) },
		{ id: 'delete', label: t('Delete Tag…'), icon: 'lucide:trash-2', separator: true, disabled: !r, description: tip('Taken off every post that has it, its tag page with it'), onclick: () => r && askDeleteTag(sv, r) }
	];
}

/** Delete Tag, asked first, saying how many posts it's taken off
    (docs/editors/sites/the-editor.md#views). */
export function askDeleteTag(sv: SitesView, r: TagRow): void {
	const s = sv.site;
	if (!s) return;
	sv.asking = {
		title: t('Delete the tag “{tag}”?', { tag: r.tag }),
		description: r.posts
			? t(['It’s taken off {n} post, and its tag page goes. Posts published as they are are published again. Undo puts it back.', 'It’s taken off {n} posts, and its tag page goes. Posts published as they are are published again. Undo puts it back.'], { n: r.posts })
			: t('No post has it: its own templates and its place in the Menu go. Undo puts them back.'),
		label: t('Delete Tag'),
		go: async () => {
			if (await deleteTag(s, r.tag)) Object.assign(sv.space, { selected: null, picked: [] });
		}
	};
}

export function headerMenus(sv: SitesView): { id: string; label: string; items: () => MenuButtonItem[] }[] {
	return [
		{ id: 'site', label: t('Site'), items: () => siteItems(sv, sv.site) },
		sv.view === 'templates'
			? { id: 'template', label: t('Template'), items: () => templateItems(sv, sv.template) }
			: sv.view === 'tags'
				? { id: 'tag', label: t('Tag'), items: () => tagItems(sv, sv.tag) }
				: { id: 'page', label: t('Page'), items: () => rowItems(sv, sv.chosen) },
		{
			id: 'view', label: t('View'), items: () => [
				...VIEWS.flatMap((v, i): MenuButtonItem[] => [
					{ id: `view-${v.id}`, label: v.label(), icon: v.icon, checked: sv.view === v.id && (v.id !== 'posts' || sv.kind?.id === POSTS), keys: String(i + 1), onclick: () => sv.go(v.id) },
					...(v.id === 'posts' ? sv.types.slice(1).map((k) => ({ id: `view-type-${k.id}`, label: k.name, icon: 'lucide:folder-open', checked: sv.view === 'posts' && sv.kind?.id === k.id, onclick: () => sv.go('posts', k.id) })) : [])
				]),
				...sortItems(sv.area, sv.sort).map((item, i) => (i === 0 ? { ...item, separator: true } : item)),
				{ id: 'toolbar', label: t('Views'), icon: 'lucide:panel-left', separator: true, checked: sv.space.toolbar, onclick: () => (sv.space.toolbar = !sv.space.toolbar) },
				{ id: 'sidebar', label: t('Sidebar'), icon: 'lucide:panel-right', checked: sv.space.sidebar, disabled: sv.view === 'settings', onclick: () => (sv.space.sidebar = !sv.space.sidebar) }
			]
		}
	];
}

/** A row's right-click: its own, or every selected one's while several are. */
export function rowContext(sv: SitesView, r: SiteRow, e: MouseEvent): void {
	e.preventDefault();
	e.stopPropagation();
	sv.pk.under(r.key);
	const rows = sv.pk.many ? sv.chosen : [r];
	const title = sv.pk.many ? t(['{n} page', '{n} pages'], { n: rows.length }) : r.title || r.address;
	openContextMenu(e.clientX, e.clientY, rowItems(sv, rows), title);
}

/** One row up or down from the one shown. */
function step(sv: SitesView, by: number): void {
	const at = sv.order.indexOf(sv.space.selected ?? '');
	const next = sv.order[Math.max(0, Math.min(sv.order.length - 1, at < 0 ? 0 : at + by))];
	if (next) Object.assign(sv.space, { selected: next, picked: [] });
}

export function keydown(sv: SitesView, e: KeyboardEvent, search: () => void): void {
	if (layout.hovered !== sv.area.id || typing(e) || e.ctrlKey || e.metaKey) return;
	const { space } = sv;
	const key = e.key.toLowerCase();
	if (key === 'escape' && space.writing && !overlayOpen()) sv.closeWriting();
	else if (e.altKey) {
		if (key !== 'a' || space.writing) return;
		sv.pk.selectAll(false);
	} else if (e.shiftKey) return;
	else if (key === 'n' && sv.view !== 'settings') space.sidebar = !space.sidebar;
	else if (key === 't') space.toolbar = !space.toolbar;
	else if (/^[1-5]$/.test(key)) sv.go(VIEWS[Number(key) - 1].id);
	else if (space.writing) return;
	else if (key === 'f2') startRename(sv);
	else if (key === 'a') sv.pk.selectAll(true);
	else if ((key === 'arrowleft' || key === 'arrowright') && sv.row && sv.tree?.kids.has(sv.row.key)) sv.fold(sv.row, false, key === 'arrowright');
	else if (key === 'j' || key === 'arrowdown') step(sv, 1);
	else if (key === 'k' || key === 'arrowup') step(sv, -1);
	else if (key === 'enter' && sv.row) sv.open(sv.row);
	else if (key === 'enter' && sv.template) sv.openTemplate(sv.template);
	else if (key === 'enter' && sv.tag) sv.showTagged(sv.tag);
	else if (key === 'c') void (sv.view === 'posts' ? sv.newPost() : sv.view === 'templates' ? sv.newTemplate() : sv.view === 'pages' ? sv.newPage() : undefined);
	else if (key === '/') search();
	else if ((key === 'x' || key === 'delete') && sv.view === 'tags' && sv.tag) askDeleteTag(sv, sv.tag);
	else if ((key === 'x' || key === 'delete') && (sv.view === 'pages' || sv.view === 'posts')) {
		// A draft is deleted; what's published is unpublished first.
		sv.askRemove(sv.chosen);
	}
	else return;
	e.preventDefault();
}
