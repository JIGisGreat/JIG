/* What Compress takes in a File Browser (docs/editors/file-browser/nodes.md#archives-and-encryption):
   the entries selected and shown, or the one right-clicked when none is, each once, leaving out any
   inside another (in the Tree display a folder and what's in it), as the engine's `outermost`
   does. Its menu item counts these, so the label says what's compressed. Tested beside it. */

interface Entry { path: string }

const inside = (path: string, folder: string) => path.startsWith(folder + '/') || path.startsWith(folder + '\\');

export function compressing<E extends Entry>(selected: E[], entry: E | null): E[] {
	const given = selected.length ? selected : entry ? [entry] : [];
	const kept: E[] = [];
	for (const e of given) {
		if (kept.some((k) => k.path === e.path) || given.some((o) => inside(e.path, o.path))) continue;
		kept.push(e);
	}
	return kept;
}
