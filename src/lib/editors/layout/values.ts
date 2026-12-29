/* Values for a widget's components (./instance.svelte.ts): converted to their properties' socket
   types, as the engine converts between its basic types. */

import { shown } from '#lib/app/picture-urls.ts';
import { rawUrl } from '#lib/editors/files/files.svelte.ts';
import { imageUrl, isImage } from '#lib/graph/images.svelte.ts';
import { coerced, toBool } from './coerce.ts';

/** A value converted to a socket type, for a component property, as the engine's `coerce()`
    converts between its basic types (./coerce.ts): a number or a whole number as Python reads one,
    0 when it can't be one; a yes or no as Python's `bool`, a word for one (a Visible bound to a
    list shows while it has items: Breadcrumbs). */
export function convert(v: unknown, type: string): unknown {
	if (v === undefined || v === null) return v;
	switch (type) {
		case 'string':
		case 'enum':
			return typeof v === 'string' ? v : typeof v === 'object' ? JSON.stringify(v) : String(v);
		case 'float':
		case 'int': {
			const n = coerced(v, type);
			return typeof n === 'number' ? n : 0;
		}
		case 'bool':
			return toBool(v);
		default:
			return v;
	}
}

/** Nothing, in a socket type: what a bound property shows before its value comes. */
export function empty(type: string): unknown {
	return type === 'string' || type === 'enum' ? '' : type === 'bool' ? false : type === 'float' || type === 'int' ? 0 : undefined;
}

/** A list from a value: a list, JSON text of one, or text separated by commas. */
export function listOf(v: unknown): unknown[] {
	if (Array.isArray(v)) return v;
	if (typeof v === 'string') {
		const trimmed = v.trim();
		if (trimmed.startsWith('[')) {
			try {
				const parsed = JSON.parse(trimmed);
				if (Array.isArray(parsed)) return parsed;
			} catch {
				/* not JSON: commas */
			}
		}
		return trimmed ? trimmed.split(',').map((x) => x.trim()).filter(Boolean) : [];
	}
	return v === undefined || v === null ? [] : [v];
}

/** A picture a list of posts gives, its copy in a site's `assets/` as the way there from a page
    (docs/library/sites/posts.md#what-spans-pages), its name its contents' hash. */
const PUBLISHED = /^(?:\.\.?\/)+assets\/([0-9a-f]{16}\.(?:png|jpg|gif|webp|avif|svg|ico))$/;

/** Where a picture's value is shown from: a web address or the engine's own as it is, an image
    resource's reference (`image:<id>`) where the engine serves it, or a path in the files folder. */
export function pictureUrl(src: string): string {
	const s = src.trim();
	if (!s || /^https?:\/\//i.test(s) || s.startsWith('/api/')) return s;
	const published = PUBLISHED.exec(s);
	if (published) return `/api/site-assets/${published[1]}`;
	return isImage(s) ? imageUrl(s) : shown(rawUrl(s));
}
