/* Where focus goes back to as a pop-up menu closes (docs/editors/window/commands.md#context-menus):
   the button that opened it, else what had focus as it opened, such as a row given the
   context-menu key. A menu opened by a context-menu event gives it back only when what had focus
   is, or holds, what the event was on: a right-click on a canvas while a field elsewhere has
   focus doesn't send focus back into the field. */

// What the last context-menu event was on, until a press or a key that isn't one.
let context_target: EventTarget | null = null;
if (typeof window !== 'undefined') {
	window.addEventListener('contextmenu', (e) => (context_target = e.target), true);
	window.addEventListener('pointerdown', (e) => { if (e.button !== 2) context_target = null; }, true);
	window.addEventListener('keydown', () => (context_target = null), true);
}

/** Called as a menu opens, before it takes focus; `owner` is what holds the button that opened
    it, when one did. Returns what gives focus back, called as it closes with the menu's element:
    only while focus is still in the menu or nowhere, so a dialog or a field what was picked put
    it in keeps it. */
export function focusReturn(owner: () => HTMLElement | undefined): (menu: HTMLElement) => void {
	const now = document.activeElement;
	const had =
		now instanceof HTMLElement && now !== document.body &&
		(!(context_target instanceof Node) || now.contains(context_target))
			? now
			: null;
	return (menu) => {
		const at = document.activeElement;
		if (at && at !== document.body && !menu.contains(at)) return;
		const held = owner();
		const back = (held?.matches('button') ? held : held?.querySelector('button')) ?? had;
		if (back?.isConnected) back.focus({ preventScroll: true });
	};
}
