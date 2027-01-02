// What `PopupMenu.svelte` does that isn't drawing: its items, searching them, and keeping the
// menu and its submenus on screen.

import { page_rtl } from '#lib/utils/popup_style.ts';
import { closeness } from '#lib/utils/search.ts';

export interface PopupMenuItem {
    id:           string;
    label:        string;
    /** Secondary text on the right that isn't a key: a count, a value, a category, a path. */
    hint?:        string;
    /** The key or keys that do the same, drawn where `hint` is (an item gives one or the other):
        `t('Ctrl+Z', null, 'key')`. A phone, which has no keys, leaves them out. */
    keys?:        string;
    /** Other words searching finds it by, not shown ("exists" for File Info). */
    keywords?:    string;
    /** Shown as a tooltip. */
    description?: string;
    icon?:        string;
    /** A colour, as CSS, drawn as a dot in the icon's place (a note's colours). */
    swatch?:      string;
    disabled?:    boolean;
    /** Shows a check mark, for options that are on. */
    checked?:     boolean;
    /** Draws a line above the item, to group items. */
    separator?:   boolean;
    /** A small label above the item, naming the group it starts ("Recent", "All").
        Not shown while searching. */
    section?:     string;
    /** A line under its section label: it heads every item below, not only the next. */
    section_line?: boolean;
    children?:    PopupMenuItem[];
    /** Of items found as closely, the higher comes first, before a label that is the query. */
    boost?:       number;
    /** As a mega menu's tab that acts (a top-level item without children), the label of the one
        item its body shows, doing the same ("New Canvas" for Canvas); its own label when unset. */
    item_label?:  string;
    /** Right-clicking it offers these, in a menu at the pointer (a browser's item: Rename,
        Delete). Picking one closes both menus. */
    context?:     () => PopupMenuItem[];
}

/** The items searching lists, every leaf, walked with a stack; the path of submenus each is in
    ("Agents › Skills") becomes its hint. */
export function leavesOf(items: PopupMenuItem[]): PopupMenuItem[] {
    const out: PopupMenuItem[] = [];
    const stack: [PopupMenuItem, string | undefined][] = items.map((i) => [i, undefined]);
    stack.reverse();
    while (stack.length) {
        const [item, parent] = stack.pop()!;
        if (item.children?.length) {
            const path = parent ? `${parent} › ${item.label}` : item.label;
            for (const c of [...item.children].reverse()) stack.push([c, path]);
        } else {
            out.push(parent && !item.hint && !item.keys ? { ...item, hint: parent } : item);
        }
    }
    return out;
}

/** The leaves `query` finds. An item listed in two sections ("Recent" and "All") or two menus
    (an asset in its catalogue's and its kind's) keeps its id, so it's found once, where it's
    listed first; two that only look alike (one name twice in a catalogue) are both found. The
    closest come first, in tiers: how closely the words were found (a whole word before the start
    of one, the label before the hint or keywords); among those alike, a boosted item (a heading
    most workflows use); then a label that is the query; then the shorter label. So a boost never
    lifts a worse match over a better one, and "trim" finds Trim String, under Text, before
    Media's Trim. */
export function search(leaves: PopupMenuItem[], query: string): PopupMenuItem[] {
    if (!query.trim()) return [];
    const seen = new Set<string>();
    const exact = query.trim().toLowerCase();
    return leaves
        .map((item, i) => ({ item, i, ...closeness(query, item.label, item.hint ?? item.keys, item.keywords) }))
        .filter((r) => r.found > 0)
        .map((r) => ({ ...r, boost: r.item.boost ?? 0, exact: r.item.label.toLowerCase() === exact ? 1 : 0 }))
        .sort((a, b) => b.found - a.found || b.boost - a.boost || b.exact - a.exact || b.tight - a.tight || a.i - b.i)
        .map((r) => r.item)
        .filter((i) => {
            if (i.disabled || seen.has(i.id)) return false;
            seen.add(i.id);
            return true;
        });
}

/** The menu's top: at `y`, moved up by as much as it's tall (`height`, once measured) when it
    doesn't fit (a long menu opened near the bottom of the window), or opening upward from
    `above` when it's given; it scrolls when it's taller than the window. */
export function menuTop(y: number, above: number | undefined, height: number): number {
    const h = height || 320;
    if (above !== undefined && y + h > window.innerHeight - 4) return Math.max(4, above - h);
    return Math.max(4, Math.min(y, window.innerHeight - h - 4));
}

/** The menu's left edge: from `x` (the pointer, or a button's `line_start`) it opens toward the
    line's end, leftward under right to left; or centred under the box it drops from. */
export function menuLeft(x: number, under: { left: number; width: number } | undefined, width: number): number {
    const w = width || 240;
    const at = under ? under.left + (under.width - Math.max(w, under.width)) / 2 : page_rtl() ? x - w : x;
    return Math.max(4, Math.min(at, window.innerWidth - w - 4));
}

/** Places a submenu beside the item that opened it: to the right (the left under a language
    written right to left), or the other side when there's no room, and moved up to stay on screen. Submenus are fixed, so a scrolling menu doesn't clip
    the ones it opens. */
export function placeBeside(el: HTMLElement, anchor: DOMRect) {
    const pad = 4;
    const { width, height } = el.getBoundingClientRect();
    const right = anchor.right + width <= window.innerWidth - pad;
    const left = anchor.left - width >= pad;
    const toRight = page_rtl() ? !left : right;
    const at = toRight ? anchor.right : anchor.left - width;
    const top = Math.min(anchor.top - pad, window.innerHeight - height - pad);
    el.style.left = `${Math.max(pad, at)}px`;
    el.style.top = `${Math.max(pad, top)}px`;
}

/** The right-click menu of a menu's own item (`context`), where it was pressed, or none: never the
    browser's menu in a menu. */
export function itemMenu(item: PopupMenuItem, e: MouseEvent) {
	e.preventDefault();
	e.stopPropagation();
	const items = item.disabled ? [] : item.context?.() ?? [];
	return items.length ? { x: e.clientX, y: e.clientY, title: item.label, items } : null;
}
