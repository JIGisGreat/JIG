/* The site a Page belongs to and the Web Template it's drawn in
   (docs/library/sites/building-a-site.md#slots), as the Layout Editor and the Sites editor show
   them: a Page belongs to the site it's a draft in, or that's published it as its own
   (docs/library/sites/a-site.md#a-sites-pages); it's drawn in its own template, none if it chose No
   Template, or else its site's Page Template. A Web Template is drawn in its parent, if it names
   one (docs/library/sites/building-a-site.md#templates-in-templates). Each is drawn, with no theme
   of its own, in its site's (`siteLook`), as it's published. */

import type { LayoutInfo } from '../layout/layout-types.ts';
import type { Look } from '../layout/page-look.ts';
import { chainOf } from '../layout/template-chain.ts';
import { findLayout } from '../layout/layouts.svelte.ts';
import { sites, type SiteInfo } from './sites.svelte.ts';

/** A Page's `template` that's none, drawn alone even in a site with a Page Template. */
export const NO_TEMPLATE = 'none';

/** The site a Page belongs to: the one it's a draft in, or the one that's published it and
    isn't keeping another site's. */
export const siteOfPage = (key: string): SiteInfo | undefined =>
	sites.list.find((s) => (s.drafts ?? []).some((d) => d.layout === key)) ??
	sites.list.find((s) => s.pages.some((p) => p.layout === key && !p.post && !p.tag && !p.elsewhere));

/** The template a Page is drawn in, by key, and whether it's its own or its site's; a Web
    Template's parent, its own; none for another type, a Page with a page size, one that chose No
    Template, or one with neither. */
export function pageTemplate(w: LayoutInfo | undefined): { key: string; own: boolean } | null {
	if (w?.type === 'web_template') return w.template && w.template !== NO_TEMPLATE ? { key: w.template, own: true } : null;
	if (!w || w.type !== 'page' || w.page || w.template === NO_TEMPLATE) return null;
	if (w.template) return { key: w.template, own: true };
	const key = siteOfPage(w.key)?.page_template;
	return key ? { key, own: false } : null;
}

/** The web templates a site names itself, for its Pages, posts, tag and index pages, and its
    post types' and tags' own. */
const namedBy = (s: SiteInfo): string[] =>
	[
		s.page_template, s.template, s.tag_template, s.index_template,
		...(s.post_types ?? []).flatMap((k) => [k.template, k.index_template]),
		...(s.tag_templates ?? []).flatMap((k) => [k.template, k.post_template])
	].filter((k): k is string => !!k);

/** The site a Web Template is drawn for: the first that names it, or one drawn in it however far
    in, else whose Pages chose it. */
export function siteOfTemplate(key: string): SiteInfo | undefined {
	const inside = (k: string) => chainOf(k, findLayout).some((x) => x.key === key);
	return (
		sites.list.find((s) => namedBy(s).some(inside)) ??
		sites.list.find((s) => [...(s.drafts ?? []).map((d) => d.layout), ...s.pages.filter((p) => !p.post && !p.tag).map((p) => p.layout)].some((l) => {
			const t = findLayout(l)?.template;
			return !!t && t !== NO_TEMPLATE && inside(t);
		}))
	);
}

/** The look a Page or a Web Template with no theme of its own is drawn in: its site's theme and
    side (docs/library/sites/a-site.md#what-a-site-holds), as publishing draws it; none for
    another type, or one of no site. */
export function siteLook(w: Pick<LayoutInfo, 'key' | 'type'> | null | undefined): Look | undefined {
	const s = w?.type === 'page' ? siteOfPage(w.key) : w?.type === 'web_template' ? siteOfTemplate(w.key) : undefined;
	return s ? { theme: s.theme, side: s.side } : undefined;
}

/** What a layout is drawn in: its own theme, else its site's when it's a Page or a Web Template
    of one, else itself (JIG Default on its side). */
export const drawnLook = (w: LayoutInfo | null | undefined): Look | undefined => (w?.theme ? w : (siteLook(w) ?? w ?? undefined));
