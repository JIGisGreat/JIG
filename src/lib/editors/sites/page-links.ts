/* The site's pages a Link can go to (docs/library/sites/publishing.md#links-to-the-sites-pages), as
   the Layout Editor's link picker offers them: those of the site of the layout being edited. A
   Page's site is the one it's a draft in or that's published it; a Web Template's, each site that
   draws something in it (its Page, Post or Tag Template, or a Page's own); with none known, every
   site's. Each page is offered by its target (`page:<layout key>`, `post:<id>`, `tag:<tag>`,
   `index:<post type>`), first by address. Given the sites (`sites.list`), so it's tested beside it
   (page-links.test.ts). */

import type { SelectOption } from '#lib/components/Select.svelte';
import type { PublishedPage, SiteInfo } from './site-rows.ts';

/** A published page's target, as the engine's `links.target_of` makes it. */
export const targetOf = (p: Pick<PublishedPage, 'tag' | 'post' | 'layout' | 'index'>): string =>
	p.tag ? `tag:${p.tag}` : p.index ? `index:${p.index}` : p.post ? `post:${p.post}` : `page:${p.layout}`;

/** Every template a site draws something in by its own choice: its Page, Post, Tag and Index
    Templates, its post types' and its tags'. */
export const siteTemplates = (s: SiteInfo): (string | null)[] => [
	s.template, s.tag_template, s.page_template, s.index_template,
	...(s.post_types ?? []).flatMap((k) => [k.template, k.index_template]),
	...(s.tag_templates ?? []).flatMap((k) => [k.template, k.post_template])
];

/** The sites a layout links within. */
export function sitesOf(key: string, all: SiteInfo[]): SiteInfo[] {
	const mine = all.filter(
		(s) =>
			siteTemplates(s).includes(key) ||
			s.pages.some((p) => p.layout === key || p.template === key) || (s.drafts ?? []).some((d) => d.layout === key)
	);
	return mine.length ? mine : all;
}

/** The pages a layout can link to: Pages first, the home page (`/`) first of all, marked with a
    house, then index pages, posts and tag pages, each once, its address
    beside it, and its site's name when there are several; a site's draft Pages after its
    published ones, `drafted` saying so beside the address (a link to one goes nowhere until
    it's published). */
export const pageChoices = (key: string, all: SiteInfo[], drafted?: (where: string) => string): SelectOption[] => choicesIn(sitesOf(key, all), drafted);

/** The pages of `from` to link to, as `pageChoices` offers them. */
export function choicesIn(from: SiteInfo[], drafted: (where: string) => string = (where) => where): SelectOption[] {
	const seen = new Set<string>();
	const out: (SelectOption & { rank: number })[] = [];
	const add = (value: string, label: string, where: string, rank: number, home = false) => {
		if (seen.has(value)) return;
		seen.add(value);
		out.push({ value, label, description: where, rank, ...(home ? { icon: 'lucide:house' } : {}) });
	};
	for (const s of from) {
		const at = (address: string) => (from.length > 1 ? `${s.name} ${address}` : address);
		for (const p of [...s.pages].sort((a, b) => a.address.localeCompare(b.address))) {
			add(targetOf(p), p.title || p.address, at(p.address), p.tag ? 3 : p.post ? 2 : p.index ? 1 : 0, p.address === '/');
		}
		for (const d of s.drafts ?? []) add(`page:${d.layout}`, d.title, drafted(at(d.address)), 1);
	}
	return out.sort((a, b) => a.rank - b.rank).map(({ rank: _, ...o }) => o);
}
