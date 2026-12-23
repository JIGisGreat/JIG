/* A toolbar or sidebar slid in on a phone closes with a swipe towards the edge it came from
   (docs/editors/window/phone.md), as a drawer does on a phone's own apps. It follows the
   finger once the movement is clearly sideways, and closes past a third of its width or a quick
   flick; otherwise it slides back. Vertical movement is left to scrolling. A swipe that starts in
   something scrolling sideways that can still go that way, such as a wide table, scrolls that
   instead, as a phone's own sheets do (`scrollsAlong`).

   The browser pans nothing sideways in the region (`[data-swipe]`, `window.css`), not even what
   scrolls that way: a scroller lets a touch pan whatever its ancestors' `touch-action`, and the
   browser would take the swipe from us. So the sideways scrolling is done here. */

import type { Attachment } from 'svelte/attachments';

/** How far, in pixels, a finger moves before it's a swipe or a scroll. */
const SLOP = 12;

/** What, from `target` up to `region`, scrolls sideways and can still go the way a finger
    moving by `dx` takes it. Its `scrollLeft` runs from 0 at its start, which is its right end
    written right to left, where it goes negative. */
function scrollsAlong(target: EventTarget | null, region: HTMLElement, dx: number): Element | null {
	for (let el = target instanceof Element ? target : null; el && el !== region; el = el.parentElement) {
		const range = el.scrollWidth - el.clientWidth;
		if (range < 1) continue;
		const style = getComputedStyle(el);
		if (style.overflowX !== 'auto' && style.overflowX !== 'scroll') continue;
		const from_start = Math.abs(el.scrollLeft);
		// A finger moving right shows what's to the left: towards the start, left to right.
		const to_start = dx > 0 === (style.direction !== 'rtl');
		if (to_start ? from_start >= 1 : from_start <= range - 1) return el;
	}
	return null;
}

/** `edge` is the side of the screen the region came from. */
export function swipeToClose(edge: 'left' | 'right', close: () => void): Attachment<HTMLElement> {
	return (el) => {
		let start: { x: number; y: number; t: number; id: number; target: EventTarget | null } | null = null;
		let swiping = false;
		let by = 0;
		/** What the finger scrolls instead, and where it was. */
		let scrolling: { el: Element; from: number } | null = null;
		/** The press moved something, so it isn't a click. */
		let dragged = false;

		const toward = (dx: number) => (edge === 'left' ? Math.min(0, dx) : Math.max(0, dx));

		function down(e: PointerEvent) {
			if (!e.isPrimary || e.button !== 0) return;
			start = { x: e.clientX, y: e.clientY, t: e.timeStamp, id: e.pointerId, target: e.target };
			swiping = false;
			scrolling = null;
			dragged = false;
			by = 0;
		}

		function move(e: PointerEvent) {
			if (!start || e.pointerId !== start.id) return;
			const dx = e.clientX - start.x, dy = e.clientY - start.y;
			if (!swiping && !scrolling) {
				if (Math.abs(dy) > SLOP && Math.abs(dy) > Math.abs(dx)) return void (start = null);
				if (Math.abs(dx) < SLOP || Math.abs(dx) < Math.abs(dy) * 1.5) return;
				const along = scrollsAlong(start.target, el, dx);
				if (along) scrolling = { el: along, from: along.scrollLeft };
				else if (toward(dx)) swiping = true;
				else return void (start = null);
				dragged = true;
				el.setPointerCapture(e.pointerId);
				if (swiping) el.style.transition = 'none';
			}
			if (scrolling) return void (scrolling.el.scrollLeft = scrolling.from - dx);
			by = toward(dx);
			el.style.translate = `${by}px 0`;
		}

		function up(e: PointerEvent) {
			if (!start || e.pointerId !== start.id) return;
			const was = start;
			start = null;
			scrolling = null;
			if (!swiping) return;
			swiping = false;
			el.style.transition = '';
			const quick = Math.abs(by) / Math.max(1, e.timeStamp - was.t) > 0.5;
			if (Math.abs(by) > el.offsetWidth / 3 || (quick && Math.abs(by) > SLOP * 2)) close();
			else el.style.translate = '';
		}

		// A press that became a swipe or a scroll isn't a click on what it started over.
		function click(e: MouseEvent) {
			if (dragged) {
				e.stopPropagation();
				e.preventDefault();
				dragged = false;
			}
		}

		el.dataset.swipe = '';
		el.addEventListener('pointerdown', down);
		el.addEventListener('pointermove', move);
		el.addEventListener('pointerup', up);
		el.addEventListener('pointercancel', up);
		el.addEventListener('click', click, true);
		return () => {
			delete el.dataset.swipe;
			el.removeEventListener('pointerdown', down);
			el.removeEventListener('pointermove', move);
			el.removeEventListener('pointerup', up);
			el.removeEventListener('pointercancel', up);
			el.removeEventListener('click', click, true);
		};
	};
}
