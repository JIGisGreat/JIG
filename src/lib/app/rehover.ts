/* Which area is under a pointer that hasn't moved (docs/editors/window/status-bar.md): an area
   learns it's hovered as the pointer comes over it, so when what's under a still pointer changes
   (a workspace switched by a key or a click, an area's editor or mode changed, a dialog closed)
   the status bar's hints and the shortcuts would wait for the pointer to move. After each key and
   click, the area under where it was last is the one hovered. */

import { hover, layout } from './layout.svelte.ts';

let at: { x: number; y: number } | null = null;
let pending = 0;

/** The innermost area under the pointer's last place, hovered once the page has been drawn. */
function rehover(): void {
	cancelAnimationFrame(pending);
	pending = requestAnimationFrame(() => {
		if (!at) return;
		const id = document.elementFromPoint(at.x, at.y)?.closest<HTMLElement>('[data-area]')?.dataset.area;
		if (id && id !== layout.hovered) hover(id);
	});
}

/** Follow the pointer and look again after each key and click; gives the function that stops. */
export function followHover(): () => void {
	const moved = (e: PointerEvent) => (at = { x: e.clientX, y: e.clientY });
	const left = () => (at = null);
	const opts = { capture: true, passive: true };
	window.addEventListener('pointermove', moved, opts);
	document.documentElement.addEventListener('pointerleave', left);
	window.addEventListener('keyup', rehover, opts);
	window.addEventListener('pointerup', rehover, opts);
	return () => {
		cancelAnimationFrame(pending);
		window.removeEventListener('pointermove', moved, opts);
		document.documentElement.removeEventListener('pointerleave', left);
		window.removeEventListener('keyup', rehover, opts);
		window.removeEventListener('pointerup', rehover, opts);
	};
}
