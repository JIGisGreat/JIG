/* Tab completing a Fountain script's characters' names and scene headings' parts
   (docs/editors/text-editor/fountain.md#completion), on CodeMirror's autocompletion: the words are
   read from the whole script (`fountain-words.ts`) when it's shown and again once typing pauses, so
   a key costs only a look at its line, and the list shows while a cue or a heading is typed.
   Tab takes the one chosen, at once (no `interactionDelay`, which would let a quick Tab
   indent instead), Up and Down choose, Esc closes; Enter is left a new line, as a name or a
   heading is often typed whole. With no list, Tab does what it did. */

import { acceptCompletion, autocompletion, closeCompletion, moveCompletionSelection, type CompletionContext, type CompletionResult } from '@codemirror/autocomplete';
import { Prec, type Extension } from '@codemirror/state';
import { EditorView, keymap, ViewPlugin, type ViewUpdate } from '@codemirror/view';
import { offerAt, scriptWords, type ScriptWords } from './fountain-words.ts';

/** How long typing pauses before the words are read again. */
const SETTLE = 400;

const words = ViewPlugin.fromClass(
	class {
		words: ScriptWords;
		#timer: ReturnType<typeof setTimeout> | undefined;
		constructor(view: EditorView) {
			this.words = scriptWords(view.state.sliceDoc());
		}
		update(u: ViewUpdate) {
			if (!u.docChanged) return;
			clearTimeout(this.#timer);
			this.#timer = setTimeout(() => (this.words = scriptWords(u.view.state.sliceDoc())), SETTLE);
		}
		destroy() {
			clearTimeout(this.#timer);
		}
	}
);

function complete(context: CompletionContext): CompletionResult | null {
	const found = context.view?.plugin(words)?.words;
	if (!found) return null;
	const line = context.state.doc.lineAt(context.pos);
	const before = line.text.slice(0, context.pos - line.from);
	const after = line.text.slice(context.pos - line.from);
	const blank = line.number === 1 || !context.state.doc.line(line.number - 1).text.trim();
	const offer = offerAt(found, before, after, blank);
	if (!offer) return null;
	return {
		from: line.from + offer.from,
		options: offer.words.map((label) => ({ label, apply: label + (offer.then ?? '') })),
		filter: false
	};
}

const theme = EditorView.theme({
	'.cm-tooltip.cm-tooltip-autocomplete': {
		background: 'var(--colour-menu-inner)',
		border: 'var(--border-width-sm) solid var(--colour-menu-outline)',
		borderRadius: 'var(--radius-md)',
		boxShadow: 'var(--shadow-md)',
		padding: 'var(--space-3xs)'
	},
	'.cm-tooltip.cm-tooltip-autocomplete > ul': {
		fontFamily: 'var(--font-family-mono)',
		fontSize: 'var(--font-size-sm)',
		maxHeight: '16rem'
	},
	// The design system's base layer styles bare lists and spans: undone here.
	'.cm-tooltip.cm-tooltip-autocomplete > ul > li': {
		margin: '0',
		padding: 'var(--space-3xs) var(--space-xs)',
		borderRadius: 'var(--radius-sm)',
		font: 'inherit',
		lineHeight: '1.4',
		color: 'var(--colour-menu-item-text)'
	},
	'.cm-tooltip-autocomplete .cm-completionLabel': { font: 'inherit', color: 'var(--colour-menu-item-text)' },
	'.cm-tooltip-autocomplete li[aria-selected] .cm-completionLabel': { color: 'var(--colour-menu-item-text-selected)' },
	'.cm-tooltip.cm-tooltip-autocomplete > ul > li[aria-selected]': {
		background: 'var(--colour-menu-item-inner-selected)',
		color: 'var(--colour-menu-item-text-selected)'
	}
});

/** The extension: a script's completion, its keys before the editor's own. */
export function fountainCompletion(): Extension {
	return [
		words,
		autocompletion({ override: [complete], defaultKeymap: false, icons: false, activateOnTypingDelay: 50, interactionDelay: 0 }),
		Prec.highest(
			keymap.of([
				{ key: 'Tab', run: acceptCompletion },
				{ key: 'ArrowDown', run: moveCompletionSelection(true) },
				{ key: 'ArrowUp', run: moveCompletionSelection(false) },
				{ key: 'PageDown', run: moveCompletionSelection(true, 'page') },
				{ key: 'PageUp', run: moveCompletionSelection(false, 'page') },
				{ key: 'Escape', run: closeCompletion }
			])
		),
		theme
	];
}
