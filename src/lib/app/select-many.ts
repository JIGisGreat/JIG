/* Selecting many (docs/editors/window/area-header.md#selecting-many): one way for every editor that
   lists things to select several, the File Browser's and the Resource Manager's. A click selects
   one, Ctrl+click adds one or takes it away, Shift+click selects the range from the last one
   clicked (with Ctrl, added to what's selected), and a drag from empty space draws a box that
   selects what it touches, as Blender's File Browser does: with Shift it adds, with Ctrl it takes
   away. A list that shows one of them beside it (the Agents, Skills, Prompts and Chats lists) keeps
   that one apart (`shownWith`, `choosing`). */

import type { Attachment } from 'svelte/attachments';
import { drawnScale } from '#lib/utils/drawn_scale.ts';

export interface Selection {
	keys: string[];
	/** The last one clicked, where a Shift+click's range starts. */
	anchor: string | null;
}

/** What a click on `key` selects, `order` being the items as shown. */
export function pick(e: MouseEvent | KeyboardEvent, key: string, order: string[], was: Selection): Selection {
	const mod = e.ctrlKey || e.metaKey;
	const a = was.anchor === null ? -1 : order.indexOf(was.anchor);
	if (e.shiftKey && a >= 0) {
		const b = order.indexOf(key);
		const range = order.slice(Math.min(a, b), Math.max(a, b) + 1);
		return { keys: mod ? [...new Set([...was.keys, ...range])] : range, anchor: was.anchor };
	}
	if (mod) return { keys: was.keys.includes(key) ? was.keys.filter((k) => k !== key) : [...was.keys, key], anchor: key };
	return { keys: [key], anchor: key };
}

/** What's selected in a list that shows one beside it: `picked` while it holds the one shown,
    else that one alone, so showing another from elsewhere selects it alone. In `order`, the
    items shown. */
export function shownWith(picked: string[], shown: string | null | undefined, order: string[]): string[] {
	if (!shown) return [];
	if (!picked.includes(shown)) return [shown];
	const kept = new Set(picked);
	const out = order.filter((k) => kept.has(k));
	return out.includes(shown) ? out : [shown];
}

/** The one to show once `keys` are selected: `key` (the one clicked) if it is, else the one
    shown if it still is, else the first; undefined to leave it. */
export function choosing(keys: string[], shown: string | null | undefined, key?: string): string | undefined {
	const next = key && keys.includes(key) ? key : shown && keys.includes(shown) ? shown : keys[0];
	return next && next !== shown ? next : undefined;
}

/** How far the pointer moves before a press on empty space is a box, in pixels. */
const DRAG = 4;

/* What drags a list's row (a ListRow): its icon and its name, so the rest of a row is empty space
   for a box, as desktop file managers' lists have it, and a long list still has somewhere to
   start one. A tile drags from anywhere on it. */
const ROW = '.lr';
const ROW_GRIP = '.lr > :first-child, .lc.is-primary > *';

/** A box drag on the element (the scrolling list) over the items inside it that have
    `attribute`, whose value is the item's key. It starts only on empty space, since a drag on an
    item moves it (or on a button, a tree's row or what's marked `data-no-box`), and scrolls the
    list while the pointer is past its top or bottom. `set` is given what's selected as the box
    changes. Items a `VirtualList` draws as the list scrolls are measured as they come. `empty`
    is called for a press that didn't become a box on empty space, outside every item. */
export function boxSelect(attribute: string, get: () => string[], set: (keys: string[]) => void, empty?: () => void): Attachment<HTMLElement> {
	return (el) => {
		function down(e: PointerEvent) {
			const target = e.target as HTMLElement;
			if (e.button !== 0 || target.closest('input, textarea, button, [role="columnheader"], [role="button"], [role="treeitem"], [data-no-box]')) return;
			const item = target.closest(`[${attribute}]`);
			if (item && (!item.matches(ROW) || target.closest(ROW_GRIP))) return;
			// The scroll bar.
			if (e.offsetX > el.clientWidth || e.offsetY > el.clientHeight) return;
			const mode = e.shiftKey ? 'add' : e.ctrlKey || e.metaKey ? 'remove' : 'set';
			const before = get();
			const frame = el.getBoundingClientRect();
			// In the list's content, laid out: a canvas window's zoom divided out (drawn_scale.ts).
			const k = drawnScale(el);
			const at = (x: number, y: number) => ({ x: (x - frame.left) / k + el.scrollLeft, y: (y - frame.top) / k + el.scrollTop });
			const start = at(e.clientX, e.clientY);
			// Where each item is in the list's content, which scrolling doesn't change, measured
			// again once it has scrolled for those drawn since.
			const items = new Map<string, { l: number; t: number; r: number; b: number }>();
			let measured_at = NaN;
			let box: HTMLDivElement | null = null;
			let pointer = { x: e.clientX, y: e.clientY };
			let frame_id = 0;

			function draw() {
				const end = at(pointer.x, pointer.y);
				const l = Math.min(start.x, end.x), t = Math.min(start.y, end.y);
				const r = Math.max(start.x, end.x), b = Math.max(start.y, end.y);
				if (el.scrollTop !== measured_at) {
					measured_at = el.scrollTop;
					for (const item of el.querySelectorAll<HTMLElement>(`[${attribute}]`)) {
						const rect = item.getBoundingClientRect();
						const p = at(rect.left, rect.top);
						items.set(item.getAttribute(attribute) ?? '', { l: p.x, t: p.y, r: p.x + rect.width / k, b: p.y + rect.height / k });
					}
				}
				if (!box) {
					box = document.createElement('div');
					box.className = 'select-box';
					if (getComputedStyle(el).position === 'static') el.style.position = 'relative';
					el.append(box);
				}
				Object.assign(box.style, { left: `${l}px`, top: `${t}px`, width: `${r - l}px`, height: `${b - t}px` });
				const hit = new Set([...items].filter(([, i]) => i.l < r && i.r > l && i.t < b && i.b > t).map(([key]) => key));
				set(mode === 'set' ? [...hit] : mode === 'add' ? [...new Set([...before, ...hit])] : before.filter((k) => !hit.has(k)));
			}

			// Past the top or bottom, the list scrolls as fast as the pointer is far.
			function scroll() {
				const past = pointer.y < frame.top ? pointer.y - frame.top : pointer.y > frame.bottom ? pointer.y - frame.bottom : 0;
				if (past && box) {
					el.scrollTop += past / 4;
					draw();
				}
				frame_id = requestAnimationFrame(scroll);
			}

			function move(m: PointerEvent) {
				pointer = { x: m.clientX, y: m.clientY };
				if (!box && Math.hypot(m.clientX - e.clientX, m.clientY - e.clientY) < DRAG) return;
				draw();
			}

			// A row pressed outside its grip doesn't drag.
			const no_drag = (d: DragEvent) => d.preventDefault();

			function up() {
				el.removeEventListener('dragstart', no_drag, { capture: true });
				window.removeEventListener('pointermove', move);
				window.removeEventListener('pointerup', up);
				window.removeEventListener('pointercancel', up);
				cancelAnimationFrame(frame_id);
				if (!box) return void (!item && empty?.());
				box.remove();
				// The click that ends the drag isn't one on empty space, which would select nothing.
				const swallow = (c: MouseEvent) => c.stopPropagation();
				window.addEventListener('click', swallow, { capture: true });
				setTimeout(() => window.removeEventListener('click', swallow, { capture: true }));
			}

			// Not text selection.
			e.preventDefault();
			el.addEventListener('dragstart', no_drag, { capture: true });
			window.addEventListener('pointermove', move);
			window.addEventListener('pointerup', up);
			window.addEventListener('pointercancel', up);
			frame_id = requestAnimationFrame(scroll);
		}

		el.addEventListener('pointerdown', down);
		return () => el.removeEventListener('pointerdown', down);
	};
}

/** What to show once `gone` are deleted: the next one shown after the last of them, else the
    nearest before. */
export function nextAfter(order: string[], gone: string[]): string | null {
	const out = new Set(gone);
	// One walk of the list, not a search of it for each gone: thousands go at once.
	let i = -1;
	for (let j = 0; j < order.length; j++) if (out.has(order[j])) i = j;
	return order.slice(i + 1).find((k) => !out.has(k)) ?? order.slice(0, Math.max(0, i)).reverse().find((k) => !out.has(k)) ?? null;
}
