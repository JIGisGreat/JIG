/* The Sites editor's Templates view (docs/editors/sites/the-editor.md#views): every web template,
   with what of the site shown is drawn in each, the site's first. Without the page, so `npm run
   test:editor` runs it (./site-templates.test.ts). */

import { matches } from '#lib/utils/search.ts';
import { chainOf } from '../layout/template-chain.ts';
import type { PostInfo, SiteInfo } from './site-rows.ts';

/** What a template list needs of a layout. */
export interface TemplateLayout {
	key: string;
	name: string;
	type: string;
	template?: string | null;
}

/** What the site draws in a template by its own choice: its Pages', posts' (any post type's, or a
    tag's posts'), tag pages' or index pages'. */
export type TemplateUse = 'page' | 'post' | 'tag' | 'index';

export interface TemplateRow {
	key: string;
	name: string;
	/** Its layout's type: a web template, or a Document Template a site chose before they were
	    told apart; '' for one that's missing. */
	type: string;
	/** The site's templates it is. */
	uses: TemplateUse[];
	/** The site's Pages drawn in it by their own choice, published or drafts. */
	pages: number;
	/** The site's posts drawn in it, by its own choice or the site's. */
	posts: number;
	/** The names of the templates it's drawn in, its parent first
	    (docs/library/sites/building-a-site.md#templates-in-templates). */
	inside: string[];
	/** How many web templates are drawn in it, its children. */
	holds: number;
}

/** Every web template, and any other a site names, each with what the site draws in it: those it
    uses first, by name, then the rest. */
export function templateRows(site: SiteInfo, layouts: TemplateLayout[], posts: PostInfo[]): TemplateRow[] {
	const by = new Map(layouts.map((w) => [w.key, w]));
	const rows = new Map<string, TemplateRow>();
	const row = (key: string): TemplateRow => {
		let r = rows.get(key);
		if (!r) {
			const w = by.get(key);
			const around = w?.type === 'web_template' ? chainOf(key, (k) => by.get(k)).slice(1) : [];
			r = { key, name: w?.name ?? '', type: w?.type ?? '', uses: [], pages: 0, posts: 0, inside: around.map((x) => x.name ?? ''), holds: 0 };
			rows.set(key, r);
		}
		return r;
	};
	for (const w of layouts) if (w.type === 'web_template') row(w.key);
	const chosen: [string | null, TemplateUse][] = [
		[site.page_template, 'page'], [site.template, 'post'], [site.tag_template, 'tag'], [site.index_template ?? null, 'index'],
		...(site.post_types ?? []).flatMap((k): [string | null, TemplateUse][] => [[k.template, 'post'], [k.index_template, 'index']]),
		...(site.tag_templates ?? []).flatMap((k): [string | null, TemplateUse][] => [[k.template, 'tag'], [k.post_template, 'post']])
	];
	for (const [key, use] of chosen) if (key && !row(key).uses.includes(use)) row(key).uses.push(use);
	const own = new Set<string>();
	for (const p of site.pages) if (!p.post && !p.tag && p.template && p.template !== site.page_template) own.add(`${p.layout} ${p.template}`);
	for (const d of site.drafts ?? []) {
		const t = by.get(d.layout)?.template;
		if (t && t !== 'none' && by.has(t)) own.add(`${d.layout} ${t}`);
	}
	for (const pair of own) row(pair.split(' ')[1]).pages++;
	for (const p of posts) if (p.template) row(p.template).posts++;
	for (const w of layouts) if (w.type === 'web_template' && w.template && by.get(w.template)?.type === 'web_template') row(w.template).holds++;
	const used = (r: TemplateRow) => (r.uses.length || r.pages || r.posts || r.holds ? 0 : 1);
	return [...rows.values()].sort((a, b) => used(a) - used(b) || a.name.localeCompare(b.name));
}

/** The rows a search leaves, by name. */
export const searchedTemplates = (rows: TemplateRow[], query: string): TemplateRow[] => rows.filter((r) => matches(query, r.name));
