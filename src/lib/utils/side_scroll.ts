/* A strip that scrolls sideways when it doesn't fit, without a scrollbar, as Blender's headers
   do: by the wheel, or dragged with the middle button anywhere or the left on its empty space
   (`empty`). Every area's header, and the top bar's workspace tabs. An attachment:
   `{@attach sideScroll(empty)}`. */

export function sideScroll(empty: (target: HTMLElement, strip: HTMLElement) => boolean) {
	return (el: HTMLElement) => {
		const wheel = (e: WheelEvent) => {
			if (el.scrollWidth <= el.clientWidth) return;
			const by = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY;
			const before = el.scrollLeft;
			el.scrollLeft += by;
			if (el.scrollLeft !== before) e.preventDefault();
		};
		const down = (e: PointerEvent) => {
			const left = e.button === 0 && empty(e.target as HTMLElement, el);
			if (!(e.button === 1 || left) || el.scrollWidth <= el.clientWidth) return;
			e.preventDefault();
			const x = e.clientX;
			const from = el.scrollLeft;
			el.setPointerCapture(e.pointerId);
			const move = (m: PointerEvent) => (el.scrollLeft = from - (m.clientX - x));
			const end = () => {
				el.removeEventListener('pointermove', move);
				el.removeEventListener('pointerup', end);
				el.removeEventListener('pointercancel', end);
			};
			el.addEventListener('pointermove', move);
			el.addEventListener('pointerup', end);
			el.addEventListener('pointercancel', end);
		};
		el.addEventListener('wheel', wheel, { passive: false });
		el.addEventListener('pointerdown', down);
		return () => {
			el.removeEventListener('wheel', wheel);
			el.removeEventListener('pointerdown', down);
		};
	};
}
