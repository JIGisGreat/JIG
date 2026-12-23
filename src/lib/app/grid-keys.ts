/* The arrow keys in a grid of tiles, as Blender's File Browser has them in its thumbnails: Left and
   Right move the selection one tile, Up and Down a row. In a list, which has no columns, Up and
   Down move it one row. The Resource Manager's (docs/editors/resource-manager.md#resources) and
   the file dialog's images (docs/graph/images/image-values.md#images-as-resources). */

const columns = (grid: HTMLElement | null | undefined): number =>
	grid ? getComputedStyle(grid).gridTemplateColumns.split(' ').length : 0;

/** Where an arrow key moves the selection from `at` (-1 for nothing selected) among `count`
    tiles laid out in `grid`, a CSS grid (none for a list): the index, or null for a key that
    doesn't move it. */
export function gridMove(key: string, at: number, count: number, grid?: HTMLElement | null): number | null {
	const across = columns(grid);
	const sideways = key === 'ArrowLeft' || key === 'ArrowRight';
	const step = sideways ? (across ? 1 : 0) : key === 'ArrowUp' || key === 'ArrowDown' ? across || 1 : 0;
	if (!step || !count) return null;
	if (at < 0) return 0;
	const back = key === 'ArrowLeft' || key === 'ArrowUp';
	return Math.max(0, Math.min(count - 1, at + (back ? -step : step)));
}

/** Scroll the tile or row with `data-key="<key>"` inside `root` into view and focus it. */
export function reveal(root: HTMLElement | null | undefined, key: string): void {
	const found = root?.querySelector<HTMLElement>(`[data-key="${CSS.escape(key)}"]`);
	found?.scrollIntoView({ block: 'nearest' });
	found?.focus({ preventScroll: true });
}
