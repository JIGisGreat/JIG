/* Whether a key press belongs to the control it's pressed in rather than the area under the
   pointer (src/CLAUDE.md#editor-conventions), every editor's shortcuts asking the same. Read from
   the target's tag, type and contenteditable alone, so it's tested beside it without a page. */

/** Inputs that type nothing: a check box, a radio (a header's display toggle) or a button. */
export const UNTYPED = new Set(['checkbox', 'radio', 'button', 'submit', 'reset']);

/** The keys a focused one of those still takes as its own: Space and Enter press it, and the
    arrows move a radio group's choice. */
const PRESSES = new Set([' ', 'Enter']);
const ARROWS = new Set(['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight']);

interface Target { tagName?: string; type?: string; isContentEditable?: boolean }

/** True when a key press belongs to the field it's in, which has its own undo and keys: editors'
    shortcuts and the window's undo leave it alone. In a check box, a radio or a button input only
    the keys that press it (and a radio's arrows) are its own; any other key pressed after clicking
    one is still the editor's (QA-116). */
export function typing(e: { key: string; target: EventTarget | null }): boolean {
	const el = e.target as Target | null;
	if (!el?.tagName) return false;
	if (el.tagName === 'INPUT' && UNTYPED.has(el.type ?? '')) return PRESSES.has(e.key) || (el.type === 'radio' && ARROWS.has(e.key));
	return !!el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName);
}
