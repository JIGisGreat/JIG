/* Dictating into any text field (docs/editors/window/status-bar.md#dictation): one dictation for
   the window, into the field that has the caret, or the one that had it last, so a menu or the
   command palette can start it. Its words go in where the caret was, replacing what was selected,
   and are written again as each piece comes and when the whole settles; the field takes no typing
   meanwhile.

   A text field or a one-line text input is written through the DOM, each change sent as an
   `input` event, so the component's state follows as if it were typed, and the settled words are
   put in with the browser's own insertText, one step of its undo. A CodeMirror editor (the Text
   Editor) is written through its view: the pieces kept out of its history, the settled words one
   step of it. If the field goes, or its text there changes, dictation stops. */

import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { Dictation } from './dictation.svelte.ts';
import { report } from './engine.svelte.ts';

/** Where dictated words are written, and whether it's still there as it was left. */
interface Writer {
	field: HTMLElement;
	put(text: string, settled: boolean): void;
}

/** The field dictation writes into, while it's on. Reactive. */
export const dictating = $state<{ field: HTMLElement | null }>({ field: null });

let writer: Writer | null = null;
// The field that had the caret last, for a start from a menu or the palette.
let last: HTMLElement | null = null;

/** The window's one dictation; its phase and time are the buttons' and the status bar's. */
export const dictation = new Dictation(
	(text, settled) => writer?.put(text, settled),
	() => {
		writer = null;
		dictating.field = null;
	}
);

// One-line inputs that hold words; a password never does, and a search or a picker's field (the
// command palette's, a combobox; a menu's, a picker's or a filter's, in their pop-ups) is for
// finding, not writing.
const WORDS = new Set(['text', 'url', 'email', 'tel']);
const FINDING = '[role="combobox"], .pm, .mega, .picker-panel, .fbn-panel, .ctxm-panel';

/** The field dictation would write into for an element, if it's one: a text area, a text input
    or a CodeMirror editor's content, which can be written in. */
export function dictatable(el: Element | null | undefined): HTMLElement | null {
	if (el instanceof HTMLTextAreaElement || (el instanceof HTMLInputElement && WORDS.has(el.type))) {
		return el.readOnly || el.disabled || el.closest(FINDING) ? null : el;
	}
	const cm = el instanceof HTMLElement ? el.closest<HTMLElement>('.cm-content') : null;
	return cm?.contentEditable === 'true' ? cm : null;
}

/** Follow which field had the caret last, and keep typing out of the one being dictated into.
    The window calls it once; returns what undoes it. */
export function followFields(): () => void {
	const focused = (e: FocusEvent) => (last = dictatable(e.target as Element) ?? last);
	const typed = (e: InputEvent) => {
		if (dictating.field && e.isTrusted && dictating.field.contains(e.target as Node)) e.preventDefault();
	};
	document.addEventListener('focusin', focused);
	document.addEventListener('beforeinput', typed, true);
	return () => {
		document.removeEventListener('focusin', focused);
		document.removeEventListener('beforeinput', typed, true);
	};
}

/** Start dictating into `field`, a button's, or with none given into the field with the caret,
    else the one that had it last; or stop and settle if it's on. */
export async function toggleDictation(field?: Element | null): Promise<void> {
	if (dictation.on) return dictation.stop();
	const into = field !== undefined
		? dictatable(field)
		: (dictatable(document.activeElement) ?? (last?.isConnected ? dictatable(last) : null));
	if (!into) return report('info', rpt('Put the caret in a text field first, then dictate into it.'));
	writer = into instanceof HTMLInputElement || into instanceof HTMLTextAreaElement ? fieldWriter(into) : await codeWriter(into);
	if (!writer) return report('info', rpt("This field can't be dictated into."));
	dictating.field = into;
	await dictation.start();
}

/** Stop because the field went or changed, keeping what was written. */
function lost(): void {
	dictation.cancel();
	report('info', rpt('Dictation stopped: its field closed or its text changed.'));
}

/** A space between the words and what's on each side of them, where none is. */
function spaced(before: string, text: string, after: string): string {
	const said = text.trim();
	if (!said) return '';
	return (before && !/\s$/.test(before) ? ' ' : '') + said + (after && !/^\s/.test(after) ? ' ' : '');
}

function fieldWriter(el: HTMLInputElement | HTMLTextAreaElement): Writer {
	const start = el.selectionStart ?? el.value.length;
	let end = el.selectionEnd ?? start;
	const before = el.value.slice(0, start);
	const after = el.value.slice(end);
	let written: string | null = null;
	const set = (s: string) => {
		el.setRangeText(s, start, end, 'end');
		end = start + s.length;
		el.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText', data: s }));
	};
	return {
		field: el,
		put(text, settled) {
			if (!el.isConnected || (written !== null && el.value.slice(start, end) !== written)) return lost();
			const s = spaced(before, text, after);
			if (!settled) return set((written = s));
			set('');
			if (s && document.activeElement === el) {
				el.setSelectionRange(start, start);
				// The browser's own insert, so its undo takes the words out in one step.
				if (!document.execCommand('insertText', false, s)) set(s);
			} else if (s) set(s);
			el.setSelectionRange(start + s.length, start + s.length);
		}
	};
}

async function codeWriter(el: HTMLElement): Promise<Writer | null> {
	const [{ EditorView }, { Transaction }] = await Promise.all([import('@codemirror/view'), import('@codemirror/state')]);
	const view = EditorView.findFromDOM(el);
	if (!view) return null;
	const { from, to } = view.state.selection.main;
	let end = to;
	const before = view.state.doc.sliceString(Math.max(0, from - 1), from);
	const after = view.state.doc.sliceString(to, to + 1);
	let written: string | null = null;
	const set = (s: string, history: boolean) => {
		view.dispatch({
			changes: { from, to: end, insert: s },
			selection: { anchor: from + s.length },
			annotations: history ? Transaction.userEvent.of('input.dictate') : Transaction.addToHistory.of(false)
		});
		end = from + s.length;
	};
	return {
		field: el,
		put(text, settled) {
			if (!el.isConnected || (written !== null && view.state.doc.sliceString(from, end) !== written)) return lost();
			const s = spaced(before, text, after);
			if (!settled) return set((written = s), false);
			set('', false);
			set(s, true);
		}
	};
}
