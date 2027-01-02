/* A list that's one Tab stop, as a listbox is (docs/editors/window/forms.md#keyboard): Tab comes into
   it on its selected item (else its first) and leaves it from any item for what's after it, and
   the arrow keys go between its items. An attachment on the list, with the items found by a
   selector, so nothing is added per row: a long list costs only the key pressed. Items keep
   their own `tabindex` for clicking; this works out what Tab does each time it's pressed. The
   Resource Manager's and the Sites editor's lists (`ListView`), and the Resource Manager's grid.
   A focused item taken off the list (deleted or restored from its menu) gives focus to the one
   now in its place, or the last. */

const FOCUSABLE = 'input, button, select, textarea, a[href], [tabindex]';

/** Whether focus was last moved by Tab rather than a press: a list's or the tabs' keys act only
    then, and otherwise go to the area under the pointer, as every shortcut does (Home in a node
    editor while a tab clicked keeps focus). `:focus-visible` can't tell, since a key pressed
    while something clicked has focus makes it match. One pair of listeners for the page. */
let tabbed = false;
if (typeof document !== 'undefined') {
	document.addEventListener('pointerdown', () => (tabbed = false), true);
	document.addEventListener('keydown', (e) => { if (e.key === 'Tab') tabbed = true; }, true);
}
export const focusTabbed = (): boolean => tabbed;

export interface OneTabStop {
	/** The list's items, inside the element it's attached to. */
	items: string;
	/** The one Tab comes into, inside the list: the selected item. */
	chosen?: string;
	/** Which arrows go between items: Up and Down (a list), or all four, by where items are drawn
	    (a grid of tiles). */
	arrows?: 'vertical' | 'grid';
}

/** What Tab stops at on the page, in order, with the list's items as one: the list itself stands
    for them. In a dialog, only what's in it: Tab doesn't leave a dialog. */
function pageStops(list: HTMLElement, items: string, scope: ParentNode): HTMLElement[] {
	return [...scope.querySelectorAll<HTMLElement>(FOCUSABLE)].filter(
		(el) => el.tabIndex >= 0 && !(el as HTMLButtonElement).disabled && !el.closest('[inert], [aria-hidden="true"]') && el.getClientRects().length && !(list.contains(el) && el.matches(items))
	);
}

/** The item nearest `from` in the row above or below it, by where they're drawn. */
function gridNext(all: HTMLElement[], from: HTMLElement, down: boolean): HTMLElement | undefined {
	const r = from.getBoundingClientRect(), x = r.left + r.width / 2;
	const rows = all
		.map((el) => ({ el, r: el.getBoundingClientRect() }))
		.filter(({ r: o }) => (down ? o.top >= r.bottom - 1 : o.bottom <= r.top + 1));
	if (!rows.length) return undefined;
	const edge = down ? Math.min(...rows.map((o) => o.r.top)) : Math.max(...rows.map((o) => o.r.top));
	const row = rows.filter((o) => Math.abs(o.r.top - edge) < 2);
	row.sort((a, b) => Math.abs(a.r.left + a.r.width / 2 - x) - Math.abs(b.r.left + b.r.width / 2 - x));
	return row[0]?.el;
}

export function oneTabStop(given: () => OneTabStop) {
	return (list: HTMLElement) => {
		const itemsOf = () => [...list.querySelectorAll<HTMLElement>(given().items)];
		const itemOf = (el: EventTarget | null) => (el instanceof Element ? el.closest<HTMLElement>(given().items) : null);

		// The item focus was last on, and its place among them: let go once the list is scrolled
		// or something else is pressed, so a long list dropping rows out of view moves nothing.
		let held: { el: HTMLElement; at: number } | null = null;
		const release = (e: Event) => {
			const on = e.target instanceof Element ? e.target : null;
			if (e.type === 'wheel' || !(on && (list.contains(on) || on.closest('.pm, [role="dialog"], [role="alertdialog"]')))) held = null;
		};
		const removed = new MutationObserver(() => {
			if (!held || held.el.isConnected || document.activeElement !== document.body) return;
			const all = itemsOf();
			const next = all[Math.min(held.at, all.length - 1)];
			held = null;
			next?.focus({ preventScroll: true });
		});
		removed.observe(list, { childList: true, subtree: true });

		// Coming in from outside onto any item but the chosen one goes to the chosen one, as Tab
		// does from before the list and Shift+Tab from after it.
		const focusin = (e: FocusEvent) => {
			const to = itemOf(e.target);
			if (to && list.contains(to)) held = { el: to, at: itemsOf().indexOf(to) };
			if (!to || !list.contains(to) || (e.relatedTarget instanceof Node && list.contains(e.relatedTarget))) return;
			if (!(e.relatedTarget instanceof Node)) return; // a script's choice: as it is
			if (!tabbed) return; // a click: the item clicked, as it is
			const o = given();
			const chosen = (o.chosen && list.querySelector<HTMLElement>(o.chosen)) || itemsOf()[0];
			const came = e.relatedTarget instanceof HTMLElement && e.relatedTarget.matches(FOCUSABLE) && !e.relatedTarget.closest('.popover-panel, .pm');
			if (came && chosen && chosen !== to) chosen.focus();
		};

		const keydown = (e: KeyboardEvent) => {
			if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey) return;
			const at = itemOf(e.target);
			if (!at || e.target !== at) return; // a field or a button inside an item keeps its keys
			if (e.key === 'Tab') {
				// Out of the list: to what Tab reaches next after it, or before it.
				const dialog = list.closest<HTMLElement>('[aria-modal="true"], [role="dialog"]');
				const stops = pageStops(list, given().items, dialog ?? document);
				const before = stops.filter((el) => list.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_PRECEDING && !list.contains(el));
				const after = stops.filter((el) => list.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING && !list.contains(el));
				const to = e.shiftKey ? before.at(-1) : after[0];
				// A dialog goes round: from its last stop to its first, and back.
				const target = to ?? (dialog ? (e.shiftKey ? stops.at(-1) : stops[0]) : undefined);
				if (target) {
					e.preventDefault();
					target.focus();
				}
				return;
			}
			// The arrows only once the list was reached by keyboard: an item clicked leaves them to
			// the editor under the pointer, as every shortcut is.
			if (!tabbed) return;
			const all = itemsOf();
			const i = all.indexOf(at);
			const grid = given().arrows === 'grid';
			const rtl = getComputedStyle(at).direction === 'rtl';
			let to: HTMLElement | undefined;
			if (e.key === 'ArrowDown') to = grid ? gridNext(all, at, true) : all[i + 1];
			else if (e.key === 'ArrowUp') to = grid ? gridNext(all, at, false) : all[i - 1];
			else if (grid && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) to = all[i + ((e.key === 'ArrowRight') !== rtl ? 1 : -1)];
			else if (e.key === 'Home') to = all[0];
			else if (e.key === 'End') to = all.at(-1);
			else return;
			if (to) to.focus();
			// The editor's own arrows (moving the selection) still see the key: only the browser's
			// scrolling is stopped.
			e.preventDefault();
		};

		list.addEventListener('focusin', focusin);
		list.addEventListener('keydown', keydown);
		list.addEventListener('wheel', release, { passive: true });
		document.addEventListener('pointerdown', release, true);
		return () => {
			removed.disconnect();
			list.removeEventListener('wheel', release);
			document.removeEventListener('pointerdown', release, true);
			list.removeEventListener('focusin', focusin);
			list.removeEventListener('keydown', keydown);
		};
	};
}
