/* Which rows of a long list of rows all one height to draw, and where to scroll to bring one into
   view: ListView's (`rows`), without the page, tested beside it. Positions are in px; `top` is
   where the view starts, measured from the first row's top, so it's negative while the list
   starts below the top of the view. */

/** The rows from `start` up to `end` to draw: those in a view `height` tall from `top`, and
    `overscan` px more each side, of `count` rows `pitch` px apart. */
export function windowOf(top: number, height: number, pitch: number, count: number, overscan: number): { start: number; end: number } {
	if (count <= 0) return { start: 0, end: 0 };
	if (!(pitch > 0)) return { start: 0, end: count };
	const start = Math.min(count, Math.max(0, Math.floor((top - overscan) / pitch)));
	const end = Math.min(count, Math.max(start, Math.ceil((top + height + overscan) / pitch)));
	return { start, end };
}

/** Where to scroll so row `index` shows whole, or null when it does already: the least move, as
    `scrollIntoView({ block: 'nearest' })` makes. `scroll` is the scroller's position, `origin` the
    first row's top within what it scrolls, `height` its view, and `cover` how much of the view's
    top a heading that stays there hides. */
export function revealAt(index: number, pitch: number, scroll: number, origin: number, height: number, cover = 0): number | null {
	const top = origin + index * pitch;
	const bottom = top + pitch;
	if (top < scroll + cover) return Math.max(0, top - cover);
	if (bottom > scroll + height) return bottom - height;
	return null;
}
