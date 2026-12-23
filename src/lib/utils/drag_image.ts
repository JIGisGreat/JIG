/* A drag's image: a small label, rather than the browser's snapshot of the dragged element,
   which Firefox on Linux draws with whatever is behind it (071f). Call from `dragstart`. */

export function dragLabel(e: DragEvent, label: string): void {
	if (!e.dataTransfer) return;
	const el = document.createElement('div');
	el.textContent = label;
	el.className = 'win-chrome';
	// Drawn off screen: an element must be rendered to become a drag image.
	el.style.cssText = `
		position: fixed; top: -100px; left: 0;
		padding: var(--space-2xs) var(--space-xs);
		border: var(--border-width-sm) solid var(--colour-border-default);
		border-radius: var(--radius-sm);
		background: var(--colour-bg-surface);
		color: var(--colour-text-primary);
		font-family: var(--font-family-body);
		font-size: var(--font-size-xs);
		white-space: nowrap;
	`;
	document.body.append(el);
	e.dataTransfer.setDragImage(el, -12, -12);
	// The browser takes its picture during dragstart; the element can go after it.
	requestAnimationFrame(() => el.remove());
}

/** A label for whatever's dragged, from its name or its first line of text, for drags whose
    source sets none: on a canvas, moved and scaled, the browser draws its picture of the element
    well away from the pointer (11be). A source's own label replaces it. */
export function dragLabelOf(e: DragEvent): void {
	const el = e.target instanceof Element ? e.target : null;
	if (!el) return;
	const text = el.getAttribute('aria-label') || el.getAttribute('alt') || (el instanceof HTMLElement ? el.innerText : el.textContent) || '';
	const line = text.split('\n').map((s) => s.trim()).find(Boolean);
	if (line) dragLabel(e, line.length > 40 ? `${line.slice(0, 39)}…` : line);
}
