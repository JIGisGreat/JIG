/* A canvas's keys (docs/editors/window/canvases.md), as the app's and Blender's. Anywhere
   its area has the pointer, T and N show and hide the toolbar and sidebar, as every editor's do
   (8e46). Over its empty plane: X or Delete for the selected notes, texts and pictures (181c),
   Shift+N for a note, Shift+T for a text, Home or Shift+1 to fit, Shift+0 for 100%, Shift+A for
   Add, and the Node Editor's A, Alt+A and Ctrl+I to select, and its Ctrl+J and Alt+P to put the
   selected in a new frame and take them out of theirs (30f2). Otherwise not with Ctrl, Alt or
   Cmd, which are the window's. */

export interface PlaneKeys {
	/** Delete what's selected; false if nothing would be. */
	remove: () => boolean;
	note: () => void;
	text: () => void;
	/** Ctrl+J: false with nothing selected, as the Node Editor's does nothing then. */
	frame: () => boolean | void;
	unframe: () => void;
	fit: () => void;
	actual: () => void;
	add: () => void;
	select: (how: 'all' | 'none' | 'invert') => void;
}

/** T or N over the canvas's area: its toolbar or sidebar shown or hidden; true if it was one. */
export function regionKey(e: KeyboardEvent, space: { toolbar: boolean; sidebar: boolean }): boolean {
	if (e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return false;
	const region = e.code === 'KeyT' ? 'toolbar' : e.code === 'KeyN' ? 'sidebar' : null;
	if (!region) return false;
	if (!e.repeat) space[region] = !space[region];
	e.preventDefault();
	return true;
}

/** Act on a key over the empty plane; true if it was one of the canvas's. */
export function planeKey(e: KeyboardEvent, o: PlaneKeys): boolean {
	const how = selecting(e);
	if (how) {
		o.select(how);
		e.preventDefault();
		return true;
	}
	const frames = !e.shiftKey && !e.metaKey && e.code === 'KeyJ' && e.ctrlKey && !e.altKey ? o.frame
		: !e.shiftKey && !e.metaKey && e.code === 'KeyP' && e.altKey && !e.ctrlKey ? o.unframe
		: null;
	if (frames) {
		if (frames() === false) return false;
		e.preventDefault();
		return true;
	}
	if (e.ctrlKey || e.metaKey || e.altKey) return false;
	const run: (() => boolean | void) | null =
		e.key === 'Delete' || e.key === 'Backspace' || (!e.shiftKey && e.code === 'KeyX') ? o.remove
		: e.shiftKey && e.code === 'KeyN' ? o.note
		: e.shiftKey && e.code === 'KeyT' ? o.text
		: e.key === 'Home' || (e.shiftKey && e.code === 'Digit1') ? o.fit
		: e.shiftKey && e.code === 'Digit0' ? o.actual
		: e.shiftKey && e.code === 'KeyA' ? o.add
		: null;
	if (!run || run() === false) return false;
	e.preventDefault();
	return true;
}

/** A, Alt+A and Ctrl+I, as the Node Editor selects. */
function selecting(e: KeyboardEvent): 'all' | 'none' | 'invert' | null {
	if (e.shiftKey || e.metaKey) return null;
	if (e.code === 'KeyA' && !e.ctrlKey) return e.altKey ? 'none' : 'all';
	if (e.code === 'KeyI' && e.ctrlKey && !e.altKey) return 'invert';
	return null;
}
