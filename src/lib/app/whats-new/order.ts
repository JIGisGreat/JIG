/* What's New's entries in order (docs/editors/window/commands.md#whats-new). An entry is named by
   the tag of the build it came with, as `scripts/release/tags.mjs` has them: a test build
   (`v0.2-test.3`, or a patch release's `v0.4.1-test.1`) or a release (`v0.2.0`). A line's test
   builds come before its first release, a patch's after the release before it, and a line's
   releases before the next line's test builds. Plain TypeScript, so `npm run test:editor` runs it.
   */

const TAG = /^v(\d+)\.(\d+)(?:-test\.(\d+)|\.(\d+)(?:-test\.(\d+))?)$/;

/** What an install updated from v0.1 is taken to have seen: no entries were kept before. */
export const BEFORE_NOTES = 'v0.1.0';

/** A tag's place: its release's numbers (a line's test build is its `.0`'s), then 0 for a test
    build or 1 for the release, then the test build's number. Null for anything else, and for a
    `.0`'s test build named as a patch's (`v0.2.0-test.1`, which is `v0.2-test.1`). */
export function place(tag: string): [number, number, number, number, number] | null {
	const m = TAG.exec(tag);
	if (!m || m[4] === '0' && m[5] !== undefined) return null;
	const test = m[3] ?? m[5];
	return [Number(m[1]), Number(m[2]), Number(m[4] ?? 0), test === undefined ? 1 : 0, Number(test ?? 0)];
}

/** Above 0 when `a` came after `b`. A tag that isn't one comes first. */
export function compareTags(a: string, b: string): number {
	const [x, y] = [place(a), place(b)];
	if (!x || !y) return (x ? 1 : 0) - (y ? 1 : 0);
	return x.reduce((d, n, i) => d || n - y[i], 0);
}

/** Whether `tag` came after what was seen: everything did when nothing was. */
export const unseen = (tag: string, seen: string | null): boolean => !seen || compareTags(tag, seen) > 0;

/** What was seen when the layout loads: everything for a new install (`first`), what the layout
    saved, or v0.1 for a layout from before What's New. */
export const seenAtStart = (saved: unknown, first: boolean, newest: string): string =>
	first ? newest : typeof saved === 'string' ? saved : BEFORE_NOTES;

/** What's seen once the window closes: the newest entry, unless an install moved back a build
    had seen a newer one. */
export const seenAfter = (newest: string, seen: string | null): string =>
	seen && !unseen(newest, seen) ? seen : newest;

/** Whether `notes.ts`'s text has the tag's entry, dated `YYYY-MM-DD`, as the release scripts
    require (`scripts/release/tags.mjs`). */
export function dated(text: string, tag: string): boolean {
	const id = tag.replace(/[.\\]/g, '\\$&');
	return new RegExp(`^\\t\\tid: '${id}',\\n\\t\\tdate: '\\d{4}-\\d{2}-\\d{2}',$`, 'm').test(text);
}

/** A tag's version and test build, for its title: `{ version: '0.2', test: 3 }`, a patch's
    `{ version: '0.4.1', test: 1 }`, or a release's `{ version: '0.2.0', test: null }`. */
export function named(tag: string): { version: string; test: number | null } {
	const p = place(tag);
	if (!p) return { version: tag, test: null };
	const line = `${p[0]}.${p[1]}`;
	if (p[3] === 1) return { version: `${line}.${p[2]}`, test: null };
	return { version: p[2] ? `${line}.${p[2]}` : line, test: p[4] };
}

/** A tag's version, which What's New heads its releases with: its line, `0.4` for
    `v0.4.1-test.2` as for `v0.4.0`. */
export function version(tag: string): string {
	const p = place(tag);
	return p ? `${p[0]}.${p[1]}` : tag;
}

/** The release a tag's build leads to, `0.4.1` for `v0.4.1-test.2` and `0.3.0` for
    `v0.3-test.1`. */
function leadsTo(tag: string): string {
	const p = place(tag);
	return p ? `${p[0]}.${p[1]}.${p[2]}` : tag;
}

/** A release's section: its builds newest first, the release itself once it's out (else the
    newest build stands for it), and their items merged, the newest build's first. */
export interface Release<T extends { items: unknown[] }> {
	/** Its newest build's tag: the release's once it's out. */
	id: string;
	builds: T[];
	release: T | null;
	items: T['items'];
}

/** Entries grouped by version, newest first, and in each, by the release their builds lead to,
    newest first: a line's test builds go with its `.0`, a patch's with that patch. */
export function byVersion<T extends { id: string; items: unknown[] }>(entries: T[]): { version: string; releases: Release<T>[] }[] {
	const groups: { version: string; releases: Release<T>[] }[] = [];
	for (const entry of [...entries].sort((a, b) => compareTags(b.id, a.id))) {
		const v = version(entry.id);
		if (groups.at(-1)?.version !== v) groups.push({ version: v, releases: [] });
		const releases = groups.at(-1)!.releases;
		const last = releases.at(-1);
		const into = last && leadsTo(last.id) === leadsTo(entry.id) ? last : null;
		const isRelease = place(entry.id)?.[3] === 1;
		if (into) {
			into.builds.push(entry);
			if (isRelease) into.release = entry;
			into.items.push(...entry.items);
		} else {
			releases.push({ id: entry.id, builds: [entry], release: isRelease ? entry : null, items: [...entry.items] });
		}
	}
	return groups;
}

/** A release's items grouped by domain, in `order`'s order, each keeping its place within its
    own; a domain with none is left out. */
export function byDomain<D, T extends { domain: D }>(items: T[], order: readonly D[]): { domain: D; items: T[] }[] {
	return order.map((domain) => ({ domain, items: items.filter((i) => i.domain === domain) })).filter((g) => g.items.length);
}

/** Whether any of a release's builds came after what was `shown` as seen. */
export const unseenIn = (builds: { id: string }[], shown: string | null): boolean => builds.some((b) => unseen(b.id, shown));

/** Which releases open by themselves, by their `id`: the newest, and any with a build the user
    hasn't seen. */
export function opened(releases: { id: string; builds: { id: string }[] }[], shown: string | null): Set<string> {
	const newestId = [...releases].sort((a, b) => compareTags(a.id, b.id)).at(-1)?.id;
	return new Set(releases.filter((r) => r.id === newestId || unseenIn(r.builds, shown)).map((r) => r.id));
}
