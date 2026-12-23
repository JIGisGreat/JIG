/* An outline's tree (`Outline.svelte`): entries in reading order, each with its depth, made into
   the rows shown, an entry under the one before it that's shallower. Worked out in one pass with
   a stack, never by recursion, so a deep outline costs no more than a flat one. An entry folded
   hides those under it; folds are kept by an entry's key, its depth, words and how many alike
   came before, so they stay on the same heading as the text above it changes. */

export interface OutlineEntry {
	/** Its words, as shown. */
	label: string;
	/** How deep it is, 1 at the top; a jump (1 to 3) is drawn one step in. */
	depth: number;
	/** Its key, for folds kept by the caller (the Docs editor's groups, by name); worked out
	    from its depth and words otherwise. */
	key?: string;
	/** Said on hover. */
	tooltip?: string;
}

export interface OutlineRow {
	/** The entry's index. */
	index: number;
	/** How far it's drawn in, 0 at the top. */
	level: number;
	/** Whether entries come under it. */
	parent: boolean;
	key: string;
}

/** Each entry's key: its own, or its depth and words and how many alike came before it. */
export function outlineKeys(entries: readonly OutlineEntry[]): string[] {
	const seen = new Map<string, number>();
	return entries.map((e) => {
		if (e.key !== undefined) return e.key;
		const base = `${e.depth}\u0000${e.label}`;
		const n = seen.get(base) ?? 0;
		seen.set(base, n + 1);
		return `${base}\u0000${n}`;
	});
}

/** Each entry's level, how far in it's drawn, and the entry it's under (-1 for none). */
export function outlineLevels(entries: readonly OutlineEntry[]): { level: number[]; under: number[] } {
	const level: number[] = [];
	const under: number[] = [];
	// The entries open above this one, shallowest first.
	const stack: number[] = [];
	entries.forEach((e, i) => {
		while (stack.length && entries[stack[stack.length - 1]].depth >= e.depth) stack.pop();
		under.push(stack.length ? stack[stack.length - 1] : -1);
		level.push(stack.length);
		stack.push(i);
	});
	return { level, under };
}

/** The rows shown: every entry but those under one folded (by its key). */
export function outlineRows(entries: readonly OutlineEntry[], folded: ReadonlySet<string>): OutlineRow[] {
	const { level } = outlineLevels(entries);
	const keys = outlineKeys(entries);
	const rows: OutlineRow[] = [];
	// Entries deeper than this are hidden, under a folded one.
	let hiding = Infinity;
	for (let i = 0; i < entries.length; i++) {
		if (level[i] > hiding) continue;
		hiding = Infinity;
		const parent = i + 1 < entries.length && level[i + 1] > level[i];
		rows.push({ index: i, level: level[i], parent, key: keys[i] });
		if (parent && folded.has(keys[i])) hiding = level[i];
	}
	return rows;
}

/** The row that stands for entry `at`: its own, or the nearest one it's folded under; -1 for
    none. `under` is from `outlineLevels`. */
export function rowFor(rows: readonly OutlineRow[], under: readonly number[], at: number): number {
	if (at < 0 || !rows.length) return -1;
	for (let i = at; i >= 0; i = under[i]) {
		let lo = 0;
		let hi = rows.length - 1;
		while (lo <= hi) {
			const mid = (lo + hi) >> 1;
			if (rows[mid].index === i) return mid;
			if (rows[mid].index < i) lo = mid + 1;
			else hi = mid - 1;
		}
	}
	return -1;
}

/** The last of `places` (in order) at or before `place`: the entry being read; -1 for none. */
export function entryAt(places: readonly number[], place: number): number {
	let lo = 0;
	let hi = places.length;
	while (lo < hi) {
		const mid = (lo + hi) >> 1;
		if (places[mid] <= place) lo = mid + 1;
		else hi = mid;
	}
	return lo - 1;
}
