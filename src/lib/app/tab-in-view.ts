/* A workspace tab brought into view in the scrolled strip
   (docs/editors/window/workspaces.md#workspaces), only as far as showing it whole needs: as it's
   renamed, and once it's renamed or given an icon, which changes its width. Its slot in the strip
   has `data-ws`. */

export function showWhole(strip: HTMLElement | undefined, id: string): void {
	requestAnimationFrame(() => {
		const tab = strip?.querySelector(`[data-ws="${CSS.escape(id)}"]`);
		if (!strip || !tab) return;
		const s = strip.getBoundingClientRect(), r = tab.getBoundingClientRect();
		// Whole pixels, rounded out: a scroll is kept in whole pixels, so a fraction left would cut
		// the tab short by it.
		if (r.left < s.left) strip.scrollLeft -= Math.ceil(s.left - r.left);
		else if (r.right > s.right) strip.scrollLeft += Math.ceil(Math.min(r.right - s.right, r.left - s.left));
	});
}
