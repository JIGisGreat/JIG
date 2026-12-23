/* The wheel over a canvas (docs/editors/window/canvases.md). Ctrl (or a trackpad's
   pinch, which browsers send as Ctrl) zooms anywhere, before an editor or the browser takes it.
   Over a window the wheel is its editor's; over empty space it zooms as a mouse's wheel, or pans
   as a trackpad's two fingers. */

import { isTrackpadScroll, wheelFactor } from './view.ts';

interface WheelHost {
	/** A window is maximized: the wheel is its editor's. */
	off: () => boolean;
	/** Over a window's editors. */
	inWindow: (target: EventTarget | null) => boolean;
	pan: (dx: number, dy: number) => void;
	/** Zoom by a factor toward the pointer. */
	zoom: (factor: number, e: WheelEvent) => void;
}

/** Take the wheel over a canvas's element; the function it returns lets it go. */
export function canvasWheel(node: HTMLElement, host: WheelHost): () => void {
	const wheel = (e: WheelEvent) => {
		if (host.off()) return;
		const zooming = e.ctrlKey || e.metaKey;
		if (!zooming && host.inWindow(e.target)) return;
		e.preventDefault();
		e.stopPropagation();
		if (!zooming && isTrackpadScroll(e)) return host.pan(-e.deltaX, -e.deltaY);
		host.zoom(wheelFactor(e.deltaY, e.deltaMode), e);
	};
	node.addEventListener('wheel', wheel, { passive: false, capture: true });
	return () => node.removeEventListener('wheel', wheel, { capture: true });
}
