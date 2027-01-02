// What `MegaMenu.svelte` does that isn't drawing: its tabs (the menu's top-level submenus), each
// laid out whole as titled groups in balanced columns, moving between its items by key, and the
// path searching shows for each item.

import type { PopupMenuItem } from './popup-menu.ts';

/** A group's line: an item, a smaller title (a submenu inside a group's; `continued` where it's
    repeated at the top of a split group's later part), or a thin rule. */
export type MegaEntry =
	| { kind: 'item'; key: string; item: PopupMenuItem }
	| { kind: 'title'; key: string; label: string; continued?: boolean }
	| { kind: 'line'; key: string };

/** A titled group of a tab: one of its submenus, or its own items gathered by their hint. A
    group too tall for a column is split, its later parts `continued`: their title is shown again,
    marked so, and so is the smaller title they start under. */
export interface MegaGroup {
	key: string;
	title?: string;
	continued?: boolean;
	entries: MegaEntry[];
}

/** A top-level submenu, shown whole while it's chosen; or a top-level item, a tab that acts
    (`action`) when clicked, its body one item doing the same, so it isn't found empty. */
export interface MegaTab {
	id: string;
	label: string;
	icon?: string;
	separator: boolean;
	groups: MegaGroup[];
	action?: PopupMenuItem;
}

/** Each line's height in rows, for balancing columns: a group's title, a smaller title, an item,
    a rule, and the space between groups. */
const ROWS = { group: 1.5, title: 1.25, item: 1, line: 0.5, gap: 0.75 };
/** The rows a group can have and never be split. */
const SHORT = 16;

/** The menu's top-level submenus as tabs. Within one, each submenu is a group, its own submenus
    smaller titles in it (deeper ones titled by their path, "Find › Regex"); items directly in the
    tab are gathered into groups by their hint (a catalogue's path), those with none first. A line
    between items is kept where something follows it in the same group. A top-level item without
    children is a tab that acts, its one group that item (labelled by its `item_label`, if it has
    one); an empty submenu is left out. */
export function tabsOf(items: PopupMenuItem[]): MegaTab[] {
	return items
		.filter((i) => i.children?.length || !i.children)
		.map((tab) => {
			if (!tab.children) {
				const item = { ...tab, label: tab.item_label ?? tab.label, separator: undefined };
				const groups: MegaGroup[] = [{ key: `${tab.id}/!`, entries: [{ kind: 'item', key: `${tab.id}/!/0`, item }] }];
				return { id: tab.id, label: tab.label, icon: tab.icon, separator: !!tab.separator, groups, action: tab };
			}
			const groups: MegaGroup[] = [];
			const loose = new Map<string, MegaGroup>();
			for (const [i, child] of tab.children!.entries()) {
				if (child.children) {
					const entries = flatten(child.children, `${tab.id}/${i}`);
					if (entries.length) groups.push({ key: `${tab.id}/${i}`, title: child.label, entries });
					continue;
				}
				const hint = child.hint ?? '';
				let group = loose.get(hint);
				if (!group) {
					group = { key: `${tab.id}/~${hint}`, title: hint || undefined, entries: [] };
					loose.set(hint, group);
					if (hint) groups.push(group);
					else groups.unshift(group);
				}
				if (child.separator && group.entries.length) group.entries.push({ kind: 'line', key: `${group.key}/-${i}` });
				group.entries.push({ kind: 'item', key: `${group.key}/${i}`, item: { ...child, hint: undefined } });
			}
			return { id: tab.id, label: tab.label, icon: tab.icon, separator: !!tab.separator, groups };
		});
}

/** A group's submenu as lines, walked with a stack: deeper submenus become titles. */
function flatten(items: PopupMenuItem[], key: string): MegaEntry[] {
	const out: MegaEntry[] = [];
	const stack: [PopupMenuItem, string, string | undefined][] = items.map((c, i): [PopupMenuItem, string, string | undefined] => [c, `${key}/${i}`, undefined]).reverse();
	while (stack.length) {
		const [item, at, path] = stack.pop()!;
		if (item.children) {
			if (!item.children.length) continue;
			const label = path ? `${path} › ${item.label}` : item.label;
			out.push({ kind: 'title', key: at, label });
			for (const [i, c] of [...item.children.entries()].reverse()) stack.push([c, `${at}/${i}`, label]);
			continue;
		}
		const last = out[out.length - 1];
		if (item.separator && last && last.kind === 'item') out.push({ kind: 'line', key: `${at}-` });
		out.push({ kind: 'item', key: at, item });
	}
	return out;
}

/** A group's height in rows, its title and the space after it included. */
export function rowsOf(group: MegaGroup): number {
	return (group.title ? ROWS.group : 0) + ROWS.gap + group.entries.reduce((n, e) => n + ROWS[e.kind], 0);
}

/** A tab's groups in at most `count` columns, in order down each column and then across, as even
    in height as whole groups allow. A group taller than `fits`, the rows the view shows, so one
    that can't be seen whole anyway, is split between items first (never after a title, nor at a
    rule) into parts of about an even share, so one long list doesn't leave the rest short; one
    that fits is kept whole, as is one of a few rows. A later part starts with the smaller title
    it's under, repeated. */
export function columnsOf(groups: MegaGroup[], count: number, fits = Infinity): MegaGroup[][] {
	const total = groups.reduce((n, g) => n + rowsOf(g), 0);
	// Never a group short enough to read at a glance: split, it would only fill columns better.
	const most = Math.max(SHORT, total / Math.max(1, count));
	const parts = groups.flatMap((g) => (rowsOf(g) > fits ? split(g, most) : [g]));
	const k = Math.max(1, Math.min(count, parts.length));
	if (!parts.length) return [];
	// The fewest rows the tallest column can have, by trying each first part of the last column.
	const sums = [0];
	for (const p of parts) sums.push(sums[sums.length - 1] + rowsOf(p));
	const n = parts.length;
	const best: number[][] = Array.from({ length: k + 1 }, () => Array(n + 1).fill(Infinity));
	const from: number[][] = Array.from({ length: k + 1 }, () => Array(n + 1).fill(0));
	best[0][0] = 0;
	for (let c = 1; c <= k; c++) {
		for (let j = 1; j <= n; j++) {
			for (let i = c - 1; i < j; i++) {
				const tallest = Math.max(best[c - 1][i], sums[j] - sums[i]);
				if (tallest < best[c][j]) {
					best[c][j] = tallest;
					from[c][j] = i;
				}
			}
		}
	}
	const columns: MegaGroup[][] = [];
	for (let c = k, j = n; c > 0; c--) {
		const i = from[c][j];
		columns.unshift(parts.slice(i, j));
		j = i;
	}
	return columns;
}

/** The rows the tallest of `tabs` takes laid out in `count` columns: how tall a menu sized to
    what it holds is, so it doesn't change height as its tabs are shown (a data-block browser). */
export function tallestRows(tabs: MegaTab[], count: number, fits = Infinity): number {
	let most = 0;
	for (const tab of tabs) {
		for (const column of columnsOf(tab.groups, count, fits)) most = Math.max(most, column.reduce((n, g) => n + rowsOf(g), 0));
	}
	return most;
}

/** A group in as many parts as `most` rows each would take, when it's taller: the parts as even
    as they can be with their titles repeated, so the last isn't a scrap. */
function split(group: MegaGroup, most: number): MegaGroup[] {
	const rows = rowsOf(group);
	if (rows <= most) return [group];
	const count = Math.ceil(rows / most);
	let parts = cut(group, (rows + (count - 1) * ROWS.group) / count);
	for (let room = 0.25; parts.length > count; room += 0.25) parts = cut(group, (rows + (count - 1) * ROWS.group) / count + room);
	return parts;
}

/** A group in parts of at most `most` rows. */
function cut(group: MegaGroup, most: number): MegaGroup[] {
	const out: MegaGroup[] = [];
	let part: MegaGroup = { ...group, entries: [] };
	let sub: Extract<MegaEntry, { kind: 'title' }> | undefined;
	for (const e of group.entries) {
		const room = rowsOf(part) + ROWS[e.kind] <= most;
		const end = part.entries[part.entries.length - 1];
		if (!room && e.kind !== 'line' && end && end.kind !== 'title') {
			out.push(part);
			part = { ...group, key: `${group.key}+${out.length}`, continued: true, entries: [] };
			if (sub && e.kind !== 'title') part.entries.push({ ...sub, key: `${sub.key}+${out.length}`, continued: true });
		}
		if (e.kind === 'title') sub = e;
		if (e.kind === 'line' && (!part.entries.length || part.entries[part.entries.length - 1].kind === 'title')) continue;
		part.entries.push(e);
	}
	out.push(part);
	return out.map((p) => ({ ...p, entries: p.entries[p.entries.length - 1]?.kind === 'line' ? p.entries.slice(0, -1) : p.entries }));
}

/** An item as it's laid out: its key, the row it starts at in its column, and the path of
    titles it's under in its tab ("Text › Find"). */
export interface ItemRow {
	key: string;
	item: PopupMenuItem;
	row: number;
	path: string;
}

/** Each column's items in order, with where each is, for moving by key and naming its place. */
export function itemRows(columns: MegaGroup[][]): ItemRow[][] {
	return columns.map((groups) => {
		const out: ItemRow[] = [];
		let row = 0;
		for (const g of groups) {
			if (g.title) row += ROWS.group;
			let sub: string | undefined;
			for (const e of g.entries) {
				if (e.kind === 'title') sub = e.label;
				if (e.kind === 'item' && !e.item.disabled) out.push({ key: e.key, item: e.item, row, path: [g.title, sub].filter(Boolean).join(' › ') });
				row += ROWS[e.kind];
			}
			row += ROWS.gap;
		}
		return out;
	});
}

/** The item a key moves to from `key`: Up and Down to the one before or after, on into the next
    column; Left and Right to the nearest in the column beside. Null when there's none that way
    (Left from the first column goes back to the tabs). With no `key`, the first item. */
export function moveFrom(rows: ItemRow[][], key: string | null, dir: 'up' | 'down' | 'left' | 'right'): string | null {
	const flat = rows.flat();
	if (!flat.length) return null;
	if (key === null) return flat[0].key;
	const column = rows.findIndex((c) => c.some((i) => i.key === key));
	if (column < 0) return flat[0].key;
	const at = rows[column].find((i) => i.key === key)!;
	if (dir === 'up' || dir === 'down') {
		const i = flat.findIndex((x) => x.key === key);
		const next = flat[i + (dir === 'down' ? 1 : -1)];
		return next ? next.key : key;
	}
	const step = dir === 'right' ? 1 : -1;
	for (let c = column + step; c >= 0 && c < rows.length; c += step) {
		if (!rows[c].length) continue;
		return rows[c].reduce((a, b) => (Math.abs(b.row - at.row) < Math.abs(a.row - at.row) ? b : a)).key;
	}
	return dir === 'left' ? null : key;
}

/** Every item searching lists, each with its path ("Media › Generate", and its own hint after)
    as its hint; an untitled group (a browser's Recent list) adds nothing to it. Walked with a
    stack. */
export function pathLeaves(items: PopupMenuItem[]): PopupMenuItem[] {
	const out: PopupMenuItem[] = [];
	const stack: [PopupMenuItem, string | undefined][] = items.map((i): [PopupMenuItem, string | undefined] => [i, undefined]).reverse();
	while (stack.length) {
		const [item, path] = stack.pop()!;
		if (item.children?.length) {
			const inner = !item.label ? path : path ? `${path} › ${item.label}` : item.label;
			for (const c of [...item.children].reverse()) stack.push([c, inner]);
		} else if (!item.children) {
			const hint = [path, item.hint ?? item.keys].filter(Boolean).join(' › ');
			out.push({ ...item, hint: hint || undefined, keys: undefined });
		}
	}
	return out;
}

/** The columns as far down as `rows`, for drawing a page at a time: each column's groups up to
    that row, the last of them cut short; and whether any was. */
export function cutColumns(columns: MegaGroup[][], rows: number): { columns: MegaGroup[][]; cut: boolean } {
	let cut = false;
	const out = columns.map((groups) => {
		const kept: MegaGroup[] = [];
		let row = 0;
		for (const g of groups) {
			if (row >= rows) {
				cut = true;
				break;
			}
			const height = rowsOf(g);
			if (row + height <= rows) {
				kept.push(g);
				row += height;
				continue;
			}
			const entries: MegaEntry[] = [];
			let at = row + (g.title ? ROWS.group : 0);
			for (const e of g.entries) {
				if (at >= rows) break;
				entries.push(e);
				at += ROWS[e.kind];
			}
			kept.push({ ...g, entries });
			cut = true;
			row = rows;
		}
		return kept;
	});
	return { columns: out, cut };
}

/** A heading as it's drawn in its column: where it starts, and where the first items under it
    (two, or all it has) end. */
export interface HeadingMark {
	top: number;
	keep: number;
}

/** The heading of a column that the bottom of the view (`fold`, from the column's top) would show
    without its first items, and how far down it goes to start just below the view instead, so a
    heading is never left at the bottom of a column with its items out of sight. One at the
    column's top stays. */
export function orphaned(marks: HeadingMark[], fold: number): { index: number; by: number } | null {
	const index = marks.findIndex((m) => m.top > 0 && m.top < fold && m.keep > fold);
	return index < 0 ? null : { index, by: fold - marks[index].top };
}

/** What a box `width` wide leaves inside its padding and border, less `beside` and the column gap
    before it when something is beside (MegaMenu's details). One submenu's columns take their
    width from it rather than from their view, which they make as tall as they are: measured, a
    new count of columns would change the menu's height as it's measured, a ResizeObserver loop. */
export function innerWidth(el: Element, width: number, beside: number): number {
	const css = getComputedStyle(el);
	const px = (v: string) => parseFloat(v) || 0;
	const edges = px(css.paddingLeft) + px(css.paddingRight) + px(css.borderLeftWidth) + px(css.borderRightWidth);
	return width - edges - (beside ? beside + px(css.columnGap) : 0);
}

/** What an item adds to its name: its padding on both sides, its icon and the gap after it. */
const ROOMS = 3;

const widths = new WeakMap<MegaTab, number>();

/** The width a column of `tab` needs, in px, to fit its longest name, kept between `least` and
    `most` rem: a language with longer names gets fewer, wider columns rather than names cut to
    "…", and each tab is as wide as what it holds (Blender sizes a menu's columns to what they
    hold). Measured with the menu's own font, once for each tab. */
export function columnWidth(tab: MegaTab | undefined, rem: number, least: number, most: number): number {
	let widest = tab ? widths.get(tab) : 0;
	if (widest === undefined && tab) {
		const probe = document.createElement('div');
		probe.style.cssText = 'position:absolute;visibility:hidden;font-family:var(--font-family-body);font-size:var(--control-compact-font-size)';
		document.body.appendChild(probe);
		const font = getComputedStyle(probe).font;
		probe.remove();
		const canvas = document.createElement('canvas').getContext('2d');
		widest = 0;
		if (canvas && font) {
			canvas.font = font;
			for (const group of tab.groups)
				for (const entry of group.entries) if (entry.kind === 'item') widest = Math.max(widest, canvas.measureText(entry.item.label ?? '').width);
		}
		widths.set(tab, widest);
	}
	return Math.min(most * rem, Math.max(least * rem, (widest ?? 0) + ROOMS * rem));
}

/** Where it opens, kept inside the window: centred on the point, or its top corner there under a
    button (`corner`), or centred under a box. */
export function placeMega(at: { x: number; y: number; corner: boolean; under?: { left: number; width: number }; rtl: boolean }, width: number, height: number) {
	const { x, y, corner, under, rtl } = at;
	const left = under ? under.left + under.width / 2 - width / 2 : !corner ? x - width / 2 : rtl ? x - width : x;
	return {
		top: Math.max(4, Math.min(corner || under ? y : y - height / 2, window.innerHeight - height - 4)),
		left: Math.max(4, Math.min(left, window.innerWidth - width - 4))
	};
}

/** Call `near` as `el`, the end of what's drawn, nears the view of `root`, for the next page. */
export function watchEnd(el: HTMLElement, root: Element | undefined, near: () => void): () => void {
	const io = new IntersectionObserver(([e]) => { if (e?.isIntersecting) near(); }, { root, rootMargin: '0px 0px 200px 0px' });
	io.observe(el);
	return () => io.disconnect();
}
