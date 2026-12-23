/** How much larger an element is drawn than it's laid out: the zoom of the canvas window it's in
    (docs/editors/window/canvases.md), 1 elsewhere. A drag measured in `clientX` is
    divided by it before it becomes a size. */
export function drawnScale(el: Element | null | undefined): number {
	const laid = (el as HTMLElement | null)?.offsetWidth;
	return el && laid ? el.getBoundingClientRect().width / laid : 1;
}
