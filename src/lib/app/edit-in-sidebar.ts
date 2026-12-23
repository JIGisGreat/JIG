/* Select to edit (docs/editors/window/toolbar-and-sidebar.md#select-to-edit): a field an editor's
   page shows, its title, status or a date, that's edited in the sidebar. Clicked, or Enter or Space
   while it has the focus, it opens the sidebar on the editor's own tab, scrolls to the field there
   and focuses it. The page's field is `edit(key)` as an attachment, the sidebar's is the element
   with `data-field={key}`, or the control inside it. A link or button inside the page's field keeps
   doing what it does, and so does selecting its text. The Task, Event and Contact editors use it. */

import { tick } from 'svelte';
import type { Attachment } from 'svelte/attachments';
import { showOwnTab } from './EditorSidebar.svelte';
import type { AreaLeaf } from './layout.svelte.ts';

/** What can take the focus in a sidebar's field: what's typed in first, past a list's buttons. */
const TYPED = 'input:not([type="hidden"]):not([type="checkbox"]):not(:disabled), textarea:not(:disabled)';
const CONTROL = 'input:not([type="hidden"]):not(:disabled), textarea:not(:disabled), select:not(:disabled), button:not(:disabled), [tabindex]:not([tabindex="-1"])';
/** What a click inside a page's field does for itself. */
const OWN = 'a, button, input, textarea, select, label, [role="button"], [role="link"], [role="checkbox"]';

/** A page's field edited in the sidebar's field `key`; `off` while it can't be changed. */
export type EditField = (key: string, off?: boolean) => Attachment<HTMLElement>;

/** The page's fields of an editor whose sidebar `open` opens. */
export function editInSidebar(area: () => AreaLeaf, open: () => void): EditField {
	return (key, off = false) => (node) => {
		if (off) return;
		const role = node.getAttribute('role');
		node.classList.add('edits-field');
		node.tabIndex = 0;
		node.setAttribute('role', 'button');
		const go = () => void focusField(node, area(), open, key);
		const click = (e: MouseEvent) => {
			if (e.button !== 0 || (e.target as Element | null)?.closest(OWN) !== node) return;
			if (getSelection()?.isCollapsed === false && node.contains(getSelection()?.anchorNode ?? null)) return;
			go();
		};
		const keydown = (e: KeyboardEvent) => {
			if (e.target !== node || (e.key !== 'Enter' && e.key !== ' ') || e.ctrlKey || e.metaKey || e.altKey) return;
			e.preventDefault();
			go();
		};
		node.addEventListener('click', click);
		node.addEventListener('keydown', keydown);
		return () => {
			node.removeEventListener('click', click);
			node.removeEventListener('keydown', keydown);
			node.classList.remove('edits-field');
			node.removeAttribute('tabindex');
			if (role) node.setAttribute('role', role);
			else node.removeAttribute('role');
		};
	};
}

/** The field gone to glows once, so the eye finds it, as Preferences' cards do (E82b): a click
    leaves a picker's focus unringed. */
function flash(field: HTMLElement): void {
	field.classList.remove('edits-field-flash');
	void field.offsetWidth;
	field.classList.add('edits-field-flash');
	setTimeout(() => field.classList.remove('edits-field-flash'), 1600);
}

/** Open the sidebar of the area `from` is in on the editor's tab, and focus its field `key`: drawn
    a frame or two later when the sidebar was closed. Nothing is focused when the field isn't
    there (a calendar that can't be changed has no Calendar) or the area is too small for the
    sidebar; it's open for when there's room. */
async function focusField(from: Element, area: AreaLeaf, open: () => void, key: string, select = false): Promise<void> {
	open();
	showOwnTab(area);
	const root = from.closest('[data-area]') ?? document;
	for (let frame = 0; frame < 30; frame++) {
		await tick();
		const field = root.querySelector<HTMLElement>(`[data-field="${CSS.escape(key)}"]`);
		if (field?.offsetParent) {
			const control = field.matches(CONTROL) ? field : (field.querySelector<HTMLElement>(TYPED) ?? field.querySelector<HTMLElement>(CONTROL));
			field.scrollIntoView({ block: 'nearest' });
			control?.focus({ preventScroll: true, focusVisible: true });
			if (select && control instanceof HTMLInputElement) control.select();
			flash(field);
			return;
		}
		await new Promise((done) => requestAnimationFrame(done));
	}
}

/** Open the sidebar of `area` on the editor's tab and focus its field `key`, its text selected to
    be typed over: something just made where it can't be renamed in place (a Tasks board's card). */
export function nameInSidebar(area: AreaLeaf, open: () => void, key: string): Promise<void> {
	const from = document.querySelector(`[data-area="${CSS.escape(area.id)}"]`) ?? document.body;
	return focusField(from, area, open, key, true);
}
