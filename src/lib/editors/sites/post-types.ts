/* A site's post types and its tags' own templates as the Sites editor changes them
   (docs/library/sites/posts.md#post-types): each change is the whole list sent with Update Site, as
   the engine checks and fills it in. Without the page, so `npm run test:editor` runs it
   (./post-types.test.ts). */

import type { PostType, TagTemplate } from './site-rows.ts';

/** Latin letters with no ASCII in them, written as English does (the engine's `LATIN`). */
const LATIN: Record<string, string> = { ø: 'o', ł: 'l', æ: 'ae', œ: 'oe', đ: 'd', ð: 'd', þ: 'th', ħ: 'h', ı: 'i', ß: 'ss' };

/** A tag as its address names it, so `Cats` and `cats` are one, as the engine's `slug` tells tags
    apart (near enough: it only compares). Empty for a name of only emoji, symbols or
    punctuation. */
export const tagKey = (tag: string): string =>
	tag.normalize('NFKC').toLowerCase().replace(/[øłæœđðþħıß]/g, (c) => LATIN[c]).normalize('NFKD').replace(/\p{M}/gu, '').replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '');

/** What makes two tags one, as the engine's `tag_key` has it (held to it by `tag-cases.json`): their
    address's part, or with none, the whole name, spaces and case aside. */
export const tagIdentity = (tag: string): string => tagKey(tag) || tag.normalize('NFKC').toLowerCase().split(/\s+/).filter(Boolean).join(' ');

export const sameTag = (a: string, b: string): boolean => tagIdentity(a) === tagIdentity(b);

/** What the engine is sent for a post type: its fields, `id` and `table` left for it to make for a
    new one. */
export type TypeFields = Partial<PostType> & { name: string };

/** The post types with one added, named `name`; the engine gives it its id, table and addresses. */
export const withType = (types: PostType[], name: string): TypeFields[] => [...types, { name }];

/** The post types with the one `id` changed. */
export const changedType = (types: PostType[], id: string, changes: Partial<PostType>): TypeFields[] =>
	types.map((k) => (k.id === id ? { ...k, ...changes } : k));

/** The post types without the one `id`. */
export const withoutType = (types: PostType[], id: string): TypeFields[] => types.filter((k) => k.id !== id);

/** The ids no post type has: Posts' own, and the one every type's posts are fed together in. */
export const RESERVED_TYPES = ['posts', 'all'];

/** Whether a new post type named `name` would have the id of one there, or a reserved one (the
    engine makes the id from the name and refuses a clash); a name with nothing to make an id of
    clashes with none here, the engine says. */
export function typeClash(types: PostType[], name: string): boolean {
	const id = tagKey(name).slice(0, 40).replace(/-$/, '');
	return !!id && (RESERVED_TYPES.includes(id) || types.some((k) => k.id === id));
}

/** The tags' own templates with `tag`'s set, a new tag's added at the end; one left with neither
    the engine takes away. */
export function withTagTemplate(all: TagTemplate[], tag: string, changes: Partial<TagTemplate>): TagTemplate[] {
	const was = all.find((x) => sameTag(x.tag, tag));
	const now: TagTemplate = { tag: was?.tag ?? tag, template: was?.template ?? null, post_template: was?.post_template ?? null, ...changes };
	return was ? all.map((x) => (x === was ? now : x)) : [...all, now];
}

/** The tags' own templates without `tag`'s. */
export const withoutTagTemplate = (all: TagTemplate[], tag: string): TagTemplate[] => all.filter((x) => !sameTag(x.tag, tag));
