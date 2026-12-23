/* What `showModal()` does for a modal dialog, without making the rest of the page inert: Chromium
   works out the style of every element again for inertness, about 55 ms in a large window, every
   time one opens (E118). The dialog is a body child drawn as a manual popover, so it's over
   everything and covers the window, taking every click outside; this keeps focus in it, hides
   the rest of the page from assistive technology (`aria-hidden` on what isn't the dialog or a
   toaster, which no style reads), and gives focus back as it closes. The command palette's.
   `holdFocus` is the part of it a portaled modal (`Modal`, `ConfirmDialog`, `AlertDialog`) needs,
   being `aria-modal` already: Tab kept inside, a name's field given the caret, focus given back. */

/** What Tab stops at in `root`, in order. */
function tabStops(root: HTMLElement): HTMLElement[] {
	return [...root.querySelectorAll<HTMLElement>('input, button, select, textarea, a[href], [tabindex]')].filter(
		(el) => el.tabIndex >= 0 && !(el as HTMLButtonElement).disabled && el.getClientRects().length
	);
}

/** Tab and Shift+Tab kept inside `root`, round from the last to the first. */
function tabWithin(root: HTMLElement): (e: KeyboardEvent) => void {
	return (e) => {
		if (e.key !== 'Tab' || e.defaultPrevented) return;
		// An editor in the panel (the pop-up window's) owns its keys, as it does in the window:
		// Tab is the node editor's Add, Shift+Tab the Sequencer's snap. It has them while it has
		// focus or is under the pointer, as every shortcut does.
		const at = document.activeElement;
		const editor = at instanceof Element && root.contains(at) ? at.closest('[data-area]') : null;
		if ((editor && root.contains(editor)) || root.querySelector('[data-area]:hover')) return;
		const stops = tabStops(root);
		if (!stops.length) return;
		const here = stops.indexOf(document.activeElement as HTMLElement);
		const next = e.shiftKey ? (here <= 0 ? stops.length - 1 : here - 1) : here < 0 || here === stops.length - 1 ? 0 : here + 1;
		e.preventDefault();
		stops[next].focus();
	};
}

/** Keep focus in a modal panel while it's open: a field marked `data-caret` takes the caret, its
    text selected to type over (a name's dialog, TextField's `caret`), else the panel. Tab goes
    round inside, and focus goes back where it was as it closes. Pickers it opens are portaled
    outside it, and keep theirs. Esc isn't here: the dialog closes on an Esc nothing else used,
    from a handler on the window (Svelte's own run first, on the page), so a field that handles
    it itself (a rename, a message being edited, a cell, a terminal) is left to, as is an IME's. */
export function holdFocus(panel: HTMLElement): () => void {
	const was = document.activeElement;
	const before = was instanceof HTMLElement && was !== document.body && !panel.contains(was) ? was : null;
	const field = panel.querySelector<HTMLInputElement | HTMLTextAreaElement>('[data-caret]');
	if (field && field.getClientRects().length) {
		field.focus();
		field.select();
	} else panel.focus();
	const tab = tabWithin(panel);
	panel.addEventListener('keydown', tab);
	return () => {
		panel.removeEventListener('keydown', tab);
		const now = document.activeElement;
		const inside = !now || now === document.body || panel.contains(now) || !now.isConnected;
		if (inside && before?.isConnected) before.focus({ preventScroll: true });
	};
}

/** Trap focus in `dialog`, focusing `first`, until the function it gives is called. */
export function trapModal(dialog: HTMLElement, first: HTMLElement): () => void {
	const before = document.activeElement instanceof HTMLElement ? document.activeElement : null;
	first.focus();

	// Tab and Shift+Tab stay inside: among what can take focus, round from the last to the first.
	const tab = tabWithin(dialog);
	// Focus that gets out anyway (a script, a click the page took) comes back.
	const keep = (e: FocusEvent) => {
		if (e.target instanceof Node && !dialog.contains(e.target)) first.focus();
	};
	dialog.addEventListener('keydown', tab);
	document.addEventListener('focusin', keep, true);

	// After focusing, so no hidden element keeps focus; only what wasn't hidden already. The
	// toasts (live regions) stay heard: what holds them is walked into, its other children hidden.
	const keeping = [dialog, ...document.querySelectorAll('.toaster')].filter((el) => !el.closest('[aria-hidden]'));
	const hidden: Element[] = [];
	const hide = (parent: Element) => {
		for (const el of parent.children) {
			if (keeping.includes(el) || el.hasAttribute('aria-hidden') || ['SCRIPT', 'STYLE', 'TEMPLATE'].includes(el.tagName)) continue;
			if (keeping.some((k) => el.contains(k))) hide(el);
			else {
				el.setAttribute('aria-hidden', 'true');
				hidden.push(el);
			}
		}
	};
	hide(document.body);

	return () => {
		dialog.removeEventListener('keydown', tab);
		document.removeEventListener('focusin', keep, true);
		for (const el of hidden) el.removeAttribute('aria-hidden');
		// Back where it was, unless what the dialog ran put it somewhere else.
		const inside = dialog.contains(document.activeElement) || document.activeElement === document.body;
		if (inside && before?.isConnected) before.focus({ preventScroll: true });
	};
}
