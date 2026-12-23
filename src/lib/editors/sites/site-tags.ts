/* The Sites editor's Tags view (docs/editors/sites/the-editor.md#views): the tags a site's posts
   name, each once (Cats and cats are one tag, as the engine tells them apart), with how many posts
   have it and how many of them are published, its tag page if it has one, and its own templates.
   Without the page, so `npm run test:editor` runs it (./site-tags.test.ts). */

import { matches } from '#lib/utils/search.ts';
import { tagIdentity } from './post-types.ts';
import type { PostInfo, PublishedPage, SiteInfo, TagTemplate } from './site-rows.ts';

/** One tag of the site. */
export interface TagRow {
	/** `tag:` and the tag as its address names it, so it's never another view's key. */
	key: string;
	/** The tag as its posts name it: its tag page's, else the first post's. */
	tag: string;
	/** Its tag page's address; '' while it has none. */
	address: string;
	/** How many posts name it, and how many of those are published. */
	posts: number;
	published: number;
	/** Its tag page, published while its published posts have it and there's a Tag Template. */
	page?: PublishedPage;
	/** Its own templates, over the site's. */
	own?: TagTemplate;
	/** The web template its page is drawn in: its own, else the site's Tag Template; '' for none. */
	template: string;
}

/** Every tag of the site: those its posts name (every post type's), its tag pages', and those
    given templates of their own, by name. */
export function tagRows(site: SiteInfo, posts: PostInfo[]): TagRow[] {
	const rows = new Map<string, TagRow>();
	const row = (tag: string): TagRow => {
		const key = `tag:${tagIdentity(tag)}`;
		let r = rows.get(key);
		if (!r) {
			r = { key, tag, address: '', posts: 0, published: 0, template: '' };
			rows.set(key, r);
		}
		return r;
	};
	for (const p of site.pages) {
		if (!p.tag) continue;
		const r = row(p.tag);
		Object.assign(r, { tag: p.tag, address: p.address, page: p });
	}
	for (const post of posts) {
		const seen = new Set<string>();
		for (const tag of post.tags ?? []) {
			const r = row(tag);
			if (seen.has(r.key)) continue;
			seen.add(r.key);
			r.posts++;
			if (post.status === 'published') r.published++;
		}
	}
	for (const own of site.tag_templates ?? []) row(own.tag).own = own;
	for (const r of rows.values()) r.template = r.own?.template ?? site.tag_template ?? '';
	return [...rows.values()].sort((a, b) => a.tag.localeCompare(b.tag) || a.key.localeCompare(b.key));
}

/** The tags a search leaves: a tag's name and address are searched. */
export const searchedTags = (rows: TagRow[], query: string): TagRow[] => rows.filter((r) => matches(query, r.tag, r.address));
