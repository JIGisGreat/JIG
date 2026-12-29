/* Posts lists (docs/library/sites/building-a-site.md#posts-lists): a List, Link List, Timeline or
   Repeat whose Source is Posts shows a site's published posts, set where it's placed: a post type
   (or every type), a tag, how many and in what order. The engine fills it when its page is
   published (engine/jig/sites/post_lists.py, its twin, whose property ids these are), and a
   published page finds what it was given here (`seeded`, by the instance's scope and the
   component's id); the Layout Editor's canvas and a dashboard ask the engine for the posts it
   would list (../sites/post-lists.svelte.ts). Its Site is for a layout that isn't a site's (a
   widget on a dashboard), and a Status but Published only for where it's drawn inside JIG: the
   engine refuses one on a page it publishes. */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { PropDesc } from './components.ts';
import { keeping } from './layout.ts';

/** The components that take a Posts source: their Items are the posts. */
export const POST_LISTS: ReadonlySet<string> = new Set(['linklist', 'list', 'timeline', 'repeat']);

/** How many a list shows at first, and at most. */
export const POSTS_COUNT = 5;
export const POSTS_MOST = 100;

const WHEN = { prop: 'source', is: 'posts' };
const option = (value: string, label: () => string) => ({ value, get label() { return label(); } });

const SOURCE: PropDesc = {
	id: 'source', get name() { return t('Source'); }, type: 'enum', default: 'items',
	options: [option('items', () => t('Items')), option('posts', () => t('Posts'))],
	get description() { return tip('Items: a list set here or bound to one. Posts: a site’s posts, as the settings below choose; on a site’s page, filled in when it’s published and drawn again when they change'); }
};

/** The sites a list can show the posts of, each by its key and name: set by
    ../sites/post-lists.svelte.ts, so this module needn't import the sites' state. */
export const siteChoices: { list: () => { value: string; label: string }[] } = { list: () => [] };

const POSTS_PROPS: PropDesc[] = [
	{
		id: 'posts_site', get name() { return t('Site'); }, type: 'enum', default: '', when: WHEN, off_site: true,
		get options() { return [{ value: '', label: t('None') }, ...siteChoices.list()]; },
		get description() { return tip('The site whose posts it lists, chosen here or bound to a parameter, so one widget serves several sites. In a site’s own page or template, that site'); }
	},
	{
		id: 'posts_status', get name() { return t('Status'); }, type: 'enum', default: 'published', when: WHEN,
		options: [option('published', () => t('Published')), option('draft', () => t('Drafts')), option('scheduled', () => t('Scheduled')), option('all', () => t('All'))],
		get description() { return tip('Which posts it lists. Drafts, Scheduled and All show only inside JIG, on a dashboard or in the Layout Editor: a page with one isn’t published'); }
	},
	{ id: 'posts_type', get name() { return t('Post Type'); }, type: 'string', default: '', when: WHEN, get description() { return tip('A post type’s name, Posts or Projects say; empty, every type'); } },
	{ id: 'posts_tag', get name() { return t('Tag'); }, type: 'string', default: '', when: WHEN, get description() { return tip('Only the posts with this tag; empty, any'); } },
	{ id: 'posts_count', get name() { return t('How Many'); }, type: 'int', default: POSTS_COUNT, min: 1, max: POSTS_MOST, when: WHEN },
	{
		id: 'posts_order', get name() { return t('Order'); }, type: 'enum', default: 'newest', when: WHEN,
		options: [option('newest', () => t('Newest First')), option('oldest', () => t('Oldest First')), option('title', () => t('By Title'))]
	},
	{ id: 'posts_exclude', get name() { return t('Leave Out This Post'); }, type: 'bool', default: true, when: WHEN, get description() { return tip('On a post’s page, the post itself isn’t listed'); } }
];

/** A component's own properties, with a list's Source before its Items, Items shown while it's
    Items, and the Posts settings after it while it's Posts. */
export function withSource(type: string, props: PropDesc[]): PropDesc[] {
	if (!POST_LISTS.has(type)) return props;
	return props.flatMap((p) => (p.id === 'items' ? [SOURCE, keeping(p, { when: { prop: 'source', not: 'posts' } }), ...POSTS_PROPS] : [p]));
}

/** What a Posts list asks for, as the engine reads it. */
export interface PostQuery {
	type: string;
	tag: string;
	count: number;
	order: string;
	/** The site it lists, by key, id or name, where the layout isn't a site's; '' for none. */
	site: string;
	status: string;
}

/** A Posts list's settings, read through `get` (an instance's properties). */
export function postQuery(get: (id: string) => unknown): PostQuery {
	const n = Math.round(Number(get('posts_count')));
	return {
		type: String(get('posts_type') ?? '').trim(),
		tag: String(get('posts_tag') ?? '').trim(),
		count: Number.isFinite(n) ? Math.max(1, Math.min(POSTS_MOST, n)) : POSTS_COUNT,
		order: String(get('posts_order') ?? 'newest'),
		site: String(get('posts_site') ?? '').trim(),
		status: String(get('posts_status') || 'published')
	};
}

/** What a published page's Posts lists were given, by the scope of the instance that draws each
    and its component's id (`publish/c4`, `publish/template/0/c7/c9`): set before it's drawn
    (./still.ts), read as it's drawn. */
export const seeded: Record<string, unknown[]> = {};
