/* What a web template's components show in the Layout Editor while a value they're bound to is
   empty (docs/editors/layout-editor/web-pages.md#samples-while-its-built): a sample in the
   component's own style, so a Title added bound to its parameter is seen, and its font, size and
   colour with it. Only the editor's canvas asks (`WidgetInstance`'s `samples`): a published page
   is drawn with what it's given, and never these. Each is matched to a parameter by name, as the
   engine gives a post's fields (./site-words.ts' `GIVEN`); any other parameter shows its name. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import type { PropDesc } from '../layout/components.ts';

/** A name as the engine matches it: no spaces, dashes or underscores, any case. */
const plain = (x: string) => x.replace(/[\s_-]+/g, '').toLowerCase();

/** The day the samples are dated, as the lists give a post's (`2026-02-01`). */
export const SAMPLE_DATE = '2026-02-01';

/** Sample posts, as a list of them gives each: for a parameter that lists posts, and a Posts list
    on the canvas while its site has none (./post-lists.svelte.ts). */
export const samplePosts = () => [
	{ Title: t('Post Title'), Link: '', Date: SAMPLE_DATE, Summary: t('A sentence or two that sums up the post.') },
	{ Title: t('Another Post Title'), Link: '', Date: '2026-01-18', Summary: t('A sentence or two that sums up the post.') },
	{ Title: t('A Third Post Title'), Link: '', Date: '2026-01-04', Summary: t('A sentence or two that sums up the post.') }
];

/** The samples by a parameter's plain name; read each time, so they're in the language shown. */
const SAMPLES: Record<string, () => string | unknown[]> = {
	title: () => t('Post Title'),
	body: () =>
		[
			t('The post’s body goes here: a paragraph or two of what it says, long enough to show how its text reads, its size, its spacing between lines and how far it runs across the page.'),
			`## ${t('A Heading in the Post')}`,
			t('Another paragraph, with **words in bold**, *words in italics* and [a link](https://example.com), as a post written in Markdown has them.')
		].join('\n\n'),
	date: () => SAMPLE_DATE,
	summary: () => t('A sentence or two that sums up the post, shown under its title and in lists of posts.'),
	address: () => '/2026/post-title/',
	tag: () => t('Tag Name'),
	type: () => t('Post Type'),
	tags: () => [t('Tag'), t('Another Tag')],
	related: samplePosts,
	posts: samplePosts,
	latest: samplePosts,
	alltags: () => [
		{ Label: t('Tag'), Link: '', Badge: '3' },
		{ Label: t('Another Tag'), Link: '', Badge: '2' }
	],
	pages: () => [
		{ Title: t('Home'), Link: '' },
		{ Title: t('About'), Link: '' },
		{ Title: t('Posts'), Link: '' }
	],
	breadcrumbs: () => [
		{ Label: t('Home'), Link: '' },
		{ Label: t('Parent Page'), Link: '' },
		{ Label: t('This Page'), Link: '' }
	]
};

/** Whether a value is nothing to see: empty text or an empty list. */
export const isBlank = (v: unknown): boolean =>
	v === undefined || v === null || (typeof v === 'string' && !v.trim()) || (Array.isArray(v) && !v.length);

/** The sample a parameter of this name shows: one of `SAMPLES`, Latest of a post type's
    (`Latest Projects`) the posts', else its name as text. */
export function sampleOf(name: string): string | unknown[] {
	const key = plain(name);
	const got = SAMPLES[key] ?? (key.startsWith('latest') ? samplePosts : undefined);
	return got ? got() : name;
}

/** What a property bound to a parameter shows in its place while it's empty, or undefined to show
    it empty: text that's read (a Text's, a Markdown's, a Button's label) takes text, a list
    (Items) a list, and Visible is shown, as the sample would have it. A picture, a link, a
    path or a choice never does, so an Image draws its own placeholder. */
export function sampleFor(name: string, d: PropDesc | undefined): unknown {
	if (!d) return undefined;
	const s = sampleOf(name);
	if (d.type === 'string') {
		const read = !d.subtype && !d.edit && !d.picture && !d.options && d.id !== 'src';
		return read && typeof s === 'string' ? s : undefined;
	}
	if (d.type === 'json') return Array.isArray(s) ? s : undefined;
	if (d.type === 'bool') return d.id === 'visible' ? true : undefined;
	return undefined;
}
