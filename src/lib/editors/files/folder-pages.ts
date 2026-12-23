/* A folder read a page at a time (docs/editors/file-browser/browsing.md#big-folders): the first
   page shown at once, the rest read after it, so a folder of 200,000 shows its first rows as
   quickly as one of ten, and sorting, the search, the selection and the keys work on all of it
   once it's read. The engine keeps one order from page to page while the folder is unchanged; one
   that changes as it's read (its total) is read again. */

import { untrack } from 'svelte';
import type { Browser } from './browser.svelte.ts';
import { listFolder, rememberFolder, type FileEntry, type Listing } from './files.svelte.ts';

/** The first page's size, what shows at once. */
export const FIRST_PAGE = 1000;
/** Each page after it. */
export const PAGE = 10_000;

/** The entries after `first` (asked for with `FIRST_PAGE`), joined to it: null when `stale()` says
    it's no longer wanted, or when the folder changed while it was read. `onpage` is given what's
    read so far after each page. */
export async function readRest(
	path: string,
	hidden: boolean,
	first: Listing,
	stale: () => boolean,
	onpage?: (sofar: FileEntry[]) => void
): Promise<FileEntry[] | null> {
	const seen = new Set(first.entries.map((e) => e.path));
	const all = [...first.entries];
	for (let offset = FIRST_PAGE; offset < first.total; offset += PAGE) {
		const page = await listFolder(path, hidden, offset, PAGE);
		if (stale() || page.total !== first.total) return null;
		// One gone and one come between pages could list one twice: never twice in the rows.
		for (const e of page.entries) {
			if (seen.has(e.path)) continue;
			seen.add(e.path);
			all.push(e);
		}
		onpage?.(all);
	}
	return all;
}

/** A whole folder, for one opened in the Tree display: a page at a time, read again (up to three
    times) while it changes as it's read. */
export async function readWhole(path: string, hidden: boolean): Promise<Listing> {
	for (let tries = 0; ; tries++) {
		const first = await listFolder(path, hidden, 0, FIRST_PAGE);
		if (first.total <= FIRST_PAGE) return first;
		const rest = await readRest(path, hidden, first, () => false);
		if (rest) return { ...first, entries: rest };
		if (tries >= 2) return first;
	}
}

/** Lists the folder a File Browser shows. A folder opened shows its first page at once and the
    rest as it's read; the folder listed again (a change, Refresh) keeps what's shown until it's
    read whole, so its rows and scroll stay. Resolves once what it shows is listed. */
export async function loadFolder(b: Browser, retry = 0): Promise<void> {
	const { space } = b;
	const path = space.path;
	if (path == null) return;
	const mine_request = ++b.request;
	const stale = () => mine_request !== b.request;
	// Untracked: FileBrowser's effect that loads must not run again each time a listing sets it.
	const again = untrack(() => b.folder?.path === path);
	// Read before waiting: the Browser's deriveds are inert once its editor is gone (a dialog closed).
	const { hidden, tree } = b;
	b.loading = true;
	try {
		const first = await listFolder(path, hidden, 0, FIRST_PAGE);
		if (stale()) return;
		const lists = tree ? await b.list_open(first.folder.path) : new Map<string, FileEntry[]>();
		if (stale()) return;
		b.folder = first.folder;
		b.inside = lists;
		b.error = null;
		// A path typed as `~/x` or `notes` becomes the full one the engine resolved.
		if (first.folder.path !== path) space.path = first.folder.path;
		rememberFolder(first.folder.path);
		b.total = first.total;
		if (first.total <= FIRST_PAGE) return listed(b, first.entries, lists);
		if (!again) b.entries = first.entries;
		b.loading = false;
		// Shown as it's read, a few times a second at most, each page sorting every row again.
		let shown_at = performance.now();
		const rest = readRest(first.folder.path, hidden, first, stale, (sofar) => {
			if (again || performance.now() - shown_at < 1500) return;
			b.entries = [...sofar];
			shown_at = performance.now();
		}).then((all) => {
			if (stale()) return;
			if (all) listed(b, all, b.inside);
			// Changed as it was read: again, three times at most, then as far as it's read.
			else if (retry < 2) void loadFolder(b, retry + 1);
		});
		if (again) await rest;
	} catch (e) {
		if (stale()) return;
		b.error = e instanceof Error ? e.message : String(e);
		b.entries = [];
		b.total = 0;
	} finally {
		if (!stale()) b.loading = false;
	}
}

/** The folder read whole: shown, and the selection kept to what's in it. */
function listed(b: Browser, entries: FileEntry[], lists: Map<string, FileEntry[]>): void {
	b.entries = entries;
	const here = new Set([...entries, ...[...lists.values()].flat()].map((e) => e.path));
	const { space } = b;
	if (space.selected.some((p) => !here.has(p))) space.selected = space.selected.filter((p) => here.has(p));
}
