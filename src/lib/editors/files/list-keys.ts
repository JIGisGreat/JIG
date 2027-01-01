/* Up, Down, Home and End over a File Browser's list, Shift extending the selection from where it
   was started, for the folder's files and the trash's items alike. */

import { pick, type Selection } from '#lib/app/select-many.ts';

/** What the key selects among `order`, the items as shown, and the one it moved to (`at`), or
    null for another key. */
export function step(e: KeyboardEvent, order: string[], was: Selection): (Selection & { at: string }) | null {
	if (!['ArrowUp', 'ArrowDown', 'Home', 'End'].includes(e.key) || !order.length) return null;
	const picked = new Set(was.keys);
	const first = order.findIndex((k) => picked.has(k));
	const last = order.findLastIndex((k) => picked.has(k));
	// The end of the selection that moves: the one away from where it was started.
	const start = was.anchor === null ? -1 : order.indexOf(was.anchor);
	const from = first < 0 ? -1 : start > first ? first : last;
	const by = e.key === 'ArrowDown' ? 1 : -1;
	const to = e.key === 'Home' ? 0 : e.key === 'End' ? order.length - 1 : from < 0 ? 0 : Math.max(0, Math.min(order.length - 1, from + by));
	const at = order[to];
	const anchor = start < 0 ? (order[from] ?? at) : was.anchor;
	return { ...pick({ shiftKey: e.shiftKey, ctrlKey: false, metaKey: false } as KeyboardEvent, at, order, { keys: was.keys, anchor }), at };
}
