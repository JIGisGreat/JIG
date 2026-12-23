/* Where the engine serves a picture: one of the window's backgrounds, and a picture a note names
   (an image resource or a file on the engine's machine), for the design system's `Markdown`,
   which knows none of the engine's routes. */

import { filesFolder, isWhole, join, knownFilesFolder, within } from '#lib/editors/files/files.svelte.ts';
import { imageUrl, isImage } from '#lib/graph/images.svelte.ts';
import { sessionKey } from './account/session-key.ts';

/** Where one of the window's background pictures is shown from. */
export function backgroundUrl(name: string | null | undefined): string | null {
	return name ? `/api/backgrounds/${encodeURIComponent(name)}` : null;
}

/** Where an asset's preview picture is shown from (docs/library/assets.md#previews): this
    install's, or an asset library's (`library`, its id). */
export function previewUrl(name: string | null | undefined, library?: string): string | undefined {
	if (!name) return undefined;
	return library ? `/api/asset-libraries/${encodeURIComponent(library)}/previews/${encodeURIComponent(name)}` : `/api/previews/${encodeURIComponent(name)}`;
}

/** A picture's address as a path on the engine's machine (absolute, `~/`, `file://`, a drive's,
    or in the files folder), or null for a web address. */
function pathOf(href: string): string | null {
	const h = href.trim();
	if (/^file:\/\//i.test(h)) {
		try { return decodeURIComponent(new URL(h).pathname); } catch { return null; }
	}
	if (/^[a-z]:[\\/]/i.test(h)) return h;
	return h && !/^[a-z][a-z0-9+.-]*:/i.test(h) && !h.startsWith('//') ? h : null;
}

/** A picture in text the user keeps (a task's notes), shown from the engine at once, since
    fetching it sends nothing off the machine: an image resource, `image:<id>`, from its images,
    and a path from its files. `where` is what it's called if it can't be found. Null for a web
    address, which `Markdown` loads only when clicked. */
export function enginePicture(href: string): { src: string; where: string } | null {
	const h = href.trim();
	if (isImage(h)) return { src: imageUrl(h), where: h };
	const path = pathOf(h);
	if (!path) return null;
	const src = `/api/files/raw?path=${encodeURIComponent(path)}`;
	return { src: shown(src), where: path };
}

// Asked for as the window opens, so most addresses are judged by the folder, not by a guess.
if (typeof window !== 'undefined') void filesFolder();

/** The addresses that read a file by `path` and which the cookie alone reads only inside the files
    folder (`FILES`, `engine/jig/account/page_key.py`). */
const KEYED_PATHS = /^\/api\/(?:files\/(?:raw|pdf\/page)|media\/(?:thumbnail|frame)|geometry\/thumbnail)\?/;

/** Whether a picture's address is a file the cookie alone can't read, because it's outside the
    files folder (docs/architecture/sign-in/sessions.md#sessions). The folder is asked for on the
    first call, and a whole path is taken as outside until it's known. */
export function needsKey(src: string): boolean {
	if (!KEYED_PATHS.test(src)) return false;
	const path = new URLSearchParams(src.slice(src.indexOf('?') + 1)).get('path') ?? '';
	if (!isWhole(path)) return false;
	const files = knownFilesFolder();
	if (!files) void filesFolder();
	return !files || !within(path, files);
}

/** A picture's or media's address as a page shows it (`<img>`, `<video>`, a CSS background),
    which can't send the page's key as a header: a file outside the files folder has it in the
    address, `key`, which the engine takes for a read of such an address alone. Anything else is
    as it was. Never for `fetch`, which sends the header. */
export function shown(src: string): string {
	const key = needsKey(src) ? sessionKey() : '';
	return key ? `${src}&key=${encodeURIComponent(key)}` : src;
}

/** A picture in a text file (the Text Editor's Live Preview and Reading): as `enginePicture`, a
    relative address (`images/cat.png`, `./cat%20one.png`) taken from the file's folder, as
    Obsidian and GitHub take it. */
export function picturesBeside(folder: string | null): (href: string) => { src: string; where: string } | null {
	return (href) => {
		const h = href.trim();
		if (!folder || !h || /^([\\/~]|[a-z]:|[a-z][a-z0-9+.-]*:|\/\/)/i.test(h)) return enginePicture(h);
		let path = h.replace(/^\.\//, '');
		try { path = decodeURI(path); } catch { /* kept as written */ }
		return enginePicture(join(folder, path));
	};
}
