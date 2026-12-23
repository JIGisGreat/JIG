/* A screenplay's Live Preview (docs/editors/text-editor/fountain.md): each line in view laid out
   as its element is on the page, in Courier Prime, from the engine's places
   (`documents/fountain_pages.py`): a character's name 22 characters in, a parenthetical 16 and
   dialogue 10, each as wide as printed, transitions to the right and centred text centred. The
   marks that force an element (`.`, `@`, `!`, `>`, `~`) and those at its end (`^`, `<`) are
   hidden unless the cursor is on their line, and emphasis's unless it's in what they style, as
   Markdown's Live Preview hides its own; the cursor steps over a hidden mark. Sections' and
   synopses' marks stay, dimmed, as they aren't printed. A line is read again only when the text
   or what's in view changes, not when the cursor moves. */

import { RangeSet, type Extension, type Range } from '@codemirror/state';
import { Decoration, EditorView, ViewPlugin, type DecorationSet, type ViewUpdate } from '@codemirror/view';
import './courier-prime.css';
import { partsOf, placed, type Stretch } from './fountain-parts.ts';
import { bones, emphasisTheme, inView, type Seen } from './fountain-view.ts';

const HIDE = Decoration.replace({});
const lineOf = new Map<string, Decoration>();
const markOf = new Map<string, Decoration>();
const lineDeco = (kind: string) => lineOf.get(kind) ?? lineOf.set(kind, Decoration.line({ class: `cm-fl-${kind.replaceAll('_', '-')}` })).get(kind)!;
const mark = (cls: string) => markOf.get(cls) ?? markOf.set(cls, Decoration.mark({ class: cls })).get(cls)!;
/** Kinds whose marks stay, as they aren't printed. */
const KEPT = new Set(['section', 'synopsis']);

interface Built {
	decorations: DecorationSet;
	/** Only the hidden marks: what the cursor steps over. */
	hidden: DecorationSet;
}

function build(view: EditorView, lines: Seen[]): Built {
	const ranges = view.hasFocus ? view.state.selection.ranges : [];
	const touched = (from: number, to: number) => ranges.some((r) => r.from <= to && r.to >= from);
	const shown: Range<Decoration>[] = [];
	const hidden: Range<Decoration>[] = [];
	for (const { from: at, line } of lines) {
		if (line.kind === 'blank') continue;
		shown.push(lineDeco(line.kind).range(at));
		for (const [a, b] of line.hidden) if (a < b) shown.push(mark('cm-ft-hidden').range(at + a, at + b));
		const parts = partsOf(line);
		const { seen } = line;
		const put = (cls: string, s: Stretch | null) => {
			if (s && s[0] < s[1]) shown.push(mark(cls).range(...placed(line, at, s)));
		};
		const hide = (s: Stretch | null) => {
			if (s && s[0] < s[1]) hidden.push(HIDE.range(...placed(line, at, s)));
		};
		const on = touched(at, view.state.doc.lineAt(at).to);
		if (KEPT.has(line.kind)) put('cm-ft-mark', parts.lead);
		else if (!on) {
			// The mark with a space after it at the start, and before it at the end.
			const lead = parts.lead;
			if (lead) hide([lead[0], lead[1] + (seen[lead[1]] === ' ' ? 1 : 0)]);
			const tail = parts.tail;
			if (tail) hide([tail[0] - (seen[tail[0] - 1] === ' ' ? 1 : 0), tail[1]]);
		}
		put('cm-ft-extension', parts.extension);
		put('cm-ft-number', parts.number);
		put('cm-ft-key', parts.key);
		for (const [x, y, style] of parts.styled) put(`cm-ft-${style}`, [x, y]);
		for (const g of parts.groups) {
			const [a, b] = placed(line, at, g.around);
			for (const m of g.marks) (touched(a, b) ? put('cm-ft-mark', m) : hide(m));
		}
	}
	return { decorations: RangeSet.of([...shown, ...hidden], true), hidden: RangeSet.of(hidden, true) };
}

const plugin = ViewPlugin.fromClass(
	class {
		lines: Seen[];
		decorations: DecorationSet;
		hidden: DecorationSet;
		constructor(view: EditorView) {
			this.lines = inView(view);
			({ decorations: this.decorations, hidden: this.hidden } = build(view, this.lines));
		}
		update(u: ViewUpdate) {
			const moved = u.docChanged || u.viewportChanged;
			if (moved) this.lines = inView(u.view);
			if (moved || u.selectionSet || u.focusChanged) ({ decorations: this.decorations, hidden: this.hidden } = build(u.view, this.lines));
		}
	},
	{ decorations: (p) => p.decorations }
);

/* Places in characters of Courier Prime, as the page has them: a line 60 wide. `&.cm-fl`
   outweighs CodeMirror's own padding of a line. */
const theme = EditorView.theme({
	'&.cm-fl .cm-scroller': { fontFamily: '"Courier Prime", var(--font-family-mono)' },
	'&.cm-fl .cm-content': { flexGrow: '1', maxInlineSize: 'calc(60ch + 1rem)', marginInline: 'auto', paddingInline: '0.5rem' },
	'&.cm-fl .cm-line': { paddingInline: '0' },
	'&.cm-fl .cm-fl-scene-heading': { fontWeight: 'bold' },
	'&.cm-fl .cm-fl-character': { paddingInlineStart: '22ch' },
	'&.cm-fl .cm-fl-parenthetical': { paddingInline: '16ch 19ch' },
	'&.cm-fl .cm-fl-dialogue': { paddingInline: '10ch 15ch' },
	'&.cm-fl .cm-fl-lyrics': { paddingInline: '10ch 15ch', fontStyle: 'italic' },
	'&.cm-fl .cm-fl-transition': { textAlign: 'end' },
	'&.cm-fl .cm-fl-centred': { textAlign: 'center' },
	'&.cm-fl .cm-fl-section': { color: 'var(--colour-primary)', fontWeight: 'bold' },
	'&.cm-fl .cm-fl-synopsis, &.cm-fl .cm-fl-note, &.cm-fl .cm-fl-boneyard': { color: 'var(--colour-text-tertiary)', fontStyle: 'italic' },
	'&.cm-fl .cm-fl-page-break': { color: 'var(--colour-text-tertiary)', borderBlockEnd: 'var(--border-width-sm) dashed var(--colour-border-default)' },
	'.cm-ft-mark, .cm-ft-key': { color: 'var(--colour-text-tertiary)' },
	'.cm-ft-number, .cm-ft-extension': { color: 'var(--colour-text-secondary)', fontWeight: 'normal' }
});

/** Fountain's Live Preview, for the CodeEditor's `extensions`. */
export function fountainLive(): Extension {
	return [
		bones,
		plugin,
		theme,
		emphasisTheme,
		EditorView.lineWrapping,
		EditorView.editorAttributes.of({ class: 'cm-fl' }),
		EditorView.atomicRanges.of((view) => view.plugin(plugin)?.hidden ?? Decoration.none)
	];
}
