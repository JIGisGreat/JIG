/* The site model in words (docs/library/sites/building-a-site.md#the-model), said the same wherever
   the UI says it: the Settings view, the Add menu's Web Template, and a web template's Layout tab.
   */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { ListItemField } from '#lib/graph/list-items.ts';

/** How a site is made, in a sentence. */
export const modelSentence = (): string =>
	t('Pages, posts and tag pages are drawn in a web template, whose slots show where each one’s own content goes; a header, footer or menu is a widget placed in it.');

/** What a web template is given, by the name of a parameter (matched as the engine matches it),
    and the component that shows it best, its property bound to the parameter: for a post's
    template, a tag's, a Page's, or any
    (docs/library/sites/building-a-site.md#what-a-web-template-is-given). */
export interface Given {
	name: string;
	/** The parameter's socket type. */
	type: string;
	/** A List's items' fields, as what spans pages gives them
	    (docs/library/sites/posts.md#what-spans-pages), so its sample is set by hand. */
	fields?: ListItemField[];
	component: string;
	prop: string;
	to: 'post' | 'tag' | 'page' | 'any';
	/** The component's Visible bound to it too, and its other properties set. */
	also?: { visible?: boolean; props?: Record<string, unknown> };
}

/** A post's fields as the lists give them, those a sample needs. */
const POST_FIELDS: ListItemField[] = [{ name: 'Title' }, { name: 'Link', kind: 'link' }, { name: 'Date' }, { name: 'Summary' }];

export const GIVEN: Given[] = [
	{ name: 'Title', type: 'string', component: 'text', prop: 'text', to: 'post' },
	{ name: 'Body', type: 'string', component: 'markdown', prop: 'text', to: 'post' },
	{ name: 'Date', type: 'string', component: 'text', prop: 'text', to: 'post' },
	{ name: 'Tags', type: 'list', component: 'taggroup', prop: 'items', to: 'post' },
	{ name: 'Summary', type: 'string', component: 'text', prop: 'text', to: 'post' },
	{ name: 'Address', type: 'string', component: 'text', prop: 'text', to: 'post' },
	{ name: 'Related', type: 'list', fields: POST_FIELDS, component: 'linklist', prop: 'items', to: 'post' },
	{ name: 'Tag', type: 'string', component: 'text', prop: 'text', to: 'tag' },
	{ name: 'Posts', type: 'list', fields: POST_FIELDS, component: 'linklist', prop: 'items', to: 'tag' },
	{ name: 'Latest', type: 'list', fields: POST_FIELDS, component: 'linklist', prop: 'items', to: 'any' },
	{ name: 'All Tags', type: 'list', fields: [{ name: 'Label' }, { name: 'Link', kind: 'link' }, { name: 'Badge' }], component: 'linklist', prop: 'items', to: 'any' },
	{ name: 'Pages', type: 'list', fields: [{ name: 'Title' }, { name: 'Link', kind: 'link' }], component: 'linklist', prop: 'items', to: 'any' },
	{ name: 'Breadcrumbs', type: 'list', fields: [{ name: 'Label' }, { name: 'Link', kind: 'link' }], component: 'linklist', prop: 'items', to: 'page', also: { visible: true, props: { direction: 'across', breadcrumbs: true } } }
];

/** Whom a given value is given to, in words. */
export const givenTo = (g: Given): string =>
	g.to === 'post' ? t('A post’s') : g.to === 'tag' ? t('A tag’s') : g.to === 'page' ? t('A subpage’s') : t('Any page’s');

/** What a web template is given, by the names of its parameters. */
export const givenSentence = (): string =>
	t('Given to a post’s template: Title, Body, Date, Tags, Summary, Address, Related, Latest, All Tags and Pages. To a tag’s: Tag, Posts, Latest, All Tags and Pages. To a subpage’s: Breadcrumbs too.');

/** The Add menu's and the Layout menu's words for a new Web Template. */
export const webTemplateAbout = (): string =>
	tip('What a site’s pages, posts and tag pages are drawn in, flowing at the reader’s width, with slots where each one’s own content goes');

/** New Simple Site's words (docs/library/sites/a-site.md#starters): what a site started from it
 * has. */
export const simpleSiteAbout = (): string =>
	tip('A site started with a site template (its header, a Content slot and its footer) and templates for its Pages, posts and Posts’ index drawn in it');

/** What a published page shows but a reader can't use, and why (its Still,
    docs/library/sites/forms.md#what-a-visitor-can-use): the list's mark's tooltip. It's the page's
    own HTML, drawn as it starts, with no workflow behind it. */
export const stillSays = (still: string[]): string =>
	tip(['Shown but not usable when published: {list}. A published page has no workflows behind it, so it shows how it starts. Forms, Search and link Buttons still work.', 'Shown but not usable when published: {list}. A published page has no workflows behind it, so these show how they start. Forms, Search and link Buttons still work.'], { n: still.length, list: still.join(', ') });

/** The same, as the sidebar says it. */
export const stillNote = (still: string[]): string =>
	t(['Shown but not usable when published: {list}. A published page has no workflows behind it, so it shows how it starts. Forms, Search and link Buttons still work.', 'Shown but not usable when published: {list}. A published page has no workflows behind it, so these show how they start. Forms, Search and link Buttons still work.'], { n: still.length, list: still.join(', ') });
