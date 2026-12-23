/* How much of an editor's body the toolbar and sidebar cover while they overlap it: the
   `--region-inset-left` and `-right` that `EditorToolbar` and `EditorSidebar` put on the body's
   row (docs/editors/window/toolbar-and-sidebar.md#overlap-and-sides), read as pixels for a view
   that fits what they leave (the Image Viewer's Frame All). Physical left and right, as the
   properties are. */

export interface Insets {
	left: number;
	right: number;
}

export const NO_INSETS: Insets = { left: 0, right: 0 };

/** What covers the body's left and right edges now; `row` is the body's parent. */
export function readInsets(row: Element | null | undefined): Insets {
	if (!row) return NO_INSETS;
	const style = getComputedStyle(row);
	return {
		left: parseFloat(style.getPropertyValue('--region-inset-left')) || 0,
		right: parseFloat(style.getPropertyValue('--region-inset-right')) || 0
	};
}

/** Calls `set` with the insets now and whenever the regions change them (they set the properties
    as inline style on the row), and returns what stops it. */
export function watchInsets(row: Element, set: (insets: Insets) => void): () => void {
	let last = NO_INSETS;
	const update = () => {
		const next = readInsets(row);
		if (next.left !== last.left || next.right !== last.right) set((last = next));
	};
	update();
	const mo = new MutationObserver(update);
	mo.observe(row, { attributes: true, attributeFilter: ['style'] });
	return () => mo.disconnect();
}
