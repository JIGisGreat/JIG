// Moving through a menu or a dropdown by key (docs/editors/window/forms.md#keyboard): Up and
// Down go round, Home and End to the ends, and in a menu the arrow toward the line's end, Enter or
// Space opens a submenu, the other arrow closes it. A dropdown skips disabled options; a menu's
// disabled items are reached, as WAI-ARIA's menu has them, so the reason can be read, but never
// picked or opened. `PopupMenu` and
// `PickerList` draw what these work out.

import type { PopupMenuItem } from './popup-menu.ts';

/** Where `key` moves among `count` items from `at` (-1 for none yet), going round as Blender's
    menus do; null for a key that doesn't move. With none yet, Down comes to the first and Up to
    the last. */
export function stepIndex(key: string, count: number, at: number): number | null {
	if (!count) return null;
	if (key === 'Home') return 0;
	if (key === 'End') return count - 1;
	if (key === 'ArrowDown') return at < 0 ? 0 : (at + 1) % count;
	if (key === 'ArrowUp') return at < 0 ? count - 1 : (at - 1 + count) % count;
	return null;
}

/** The item pointed at by key: its submenu's depth (0 for the menu itself) and its id. */
export type MenuAt = { depth: number; id: string } | null;

/** What a key does: point `to` an item, keeping the first `keep` submenus open, then opening
    `opens`'s (an item at depth `keep`) or picking `pick`. */
export interface MenuStep {
	to: MenuAt;
	keep: number;
	opens?: string;
	pick?: PopupMenuItem;
}

/** What `key` does in a menu whose items at each depth are `levels` (the menu's, then each open
    submenu's, `open` naming the item each was opened from), with `at` pointed at. Null for a key
    it leaves alone. `rtl`: the line runs right to left, so Left opens a submenu. */
export function menuKey(key: string, levels: PopupMenuItem[][], open: string[], at: MenuAt, rtl = false): MenuStep | null {
	if (!levels.length) return null;
	// A submenu gone, or an item, leaves the pointing where the keys still can.
	const depth = Math.min(at?.depth ?? 0, levels.length - 1);
	const here = levels[depth];
	const item = at && at.depth === depth ? here.find((i) => i.id === at.id) : undefined;
	const index = item ? here.indexOf(item) : -1;
	const moved = stepIndex(key, here.length, index);
	if (moved !== null) return { to: { depth, id: here[moved].id }, keep: depth };
	const inward = rtl ? 'ArrowLeft' : 'ArrowRight';
	const outward = rtl ? 'ArrowRight' : 'ArrowLeft';
	if (key === outward) {
		if (depth === 0) return null;
		return { to: { depth: depth - 1, id: open[depth - 1] }, keep: depth - 1 };
	}
	if (!item || (key !== inward && key !== 'Enter' && key !== ' ')) return null;
	if (item.disabled) return { to: at, keep: depth };
	if (item.children?.length) {
		const first = item.children.find((i) => !i.disabled);
		return { to: first ? { depth: depth + 1, id: first.id } : { depth, id: item.id }, keep: depth, opens: item.id };
	}
	return key === inward ? null : { to: at, keep: open.length, pick: item };
}
