/* A screenplay highlighted in the CodeEditor's Source (docs/editors/text-editor/fountain.md):
   each line in view coloured as its element, read as the engine reads it (`fountain-view.ts`),
   with its marks (`.`, `@`, `^`, `>`, `~`, `#`…) dimmed, a scene's number and a character's
   extension set apart, emphasis drawn, and notes and the boneyard dimmed as comments. */

import type { Extension, Range } from '@codemirror/state';
import { Decoration, EditorView, ViewPlugin, type DecorationSet, type ViewUpdate } from '@codemirror/view';
import type { LineRead } from './fountain.ts';
import { partsOf, placed, type Stretch } from './fountain-parts.ts';
import { bones, emphasisTheme, inView } from './fountain-view.ts';

const lineOf = new Map<string, Decoration>();
const markOf = new Map<string, Decoration>();
const lineDeco = (kind: string) => lineOf.get(kind) ?? lineOf.set(kind, Decoration.line({ class: `cm-ft-${kind.replaceAll('_', '-')}` })).get(kind)!;
const mark = (cls: string) => markOf.get(cls) ?? markOf.set(cls, Decoration.mark({ class: cls })).get(cls)!;

/** One line's decorations, `at` its start in the document. */
function decorate(line: LineRead, at: number, out: Range<Decoration>[]): void {
	if (line.kind === 'blank') return;
	out.push(lineDeco(line.kind).range(at));
	for (const [a, b] of line.hidden) if (a < b) out.push(mark('cm-ft-hidden').range(at + a, at + b));
	const parts = partsOf(line);
	const put = (cls: string, s: Stretch | null) => {
		if (s && s[0] < s[1]) out.push(mark(cls).range(...placed(line, at, s)));
	};
	put('cm-ft-mark', parts.lead);
	put('cm-ft-mark', parts.tail);
	put('cm-ft-extension', parts.extension);
	put('cm-ft-number', parts.number);
	put('cm-ft-key', parts.key);
	for (const [x, y, style] of parts.styled) put(`cm-ft-${style}`, [x, y]);
	for (const g of parts.groups) for (const m of g.marks) put('cm-ft-mark', m);
}

function build(view: EditorView): DecorationSet {
	const out: Range<Decoration>[] = [];
	for (const { from, line } of inView(view)) decorate(line, from, out);
	return Decoration.set(out, true);
}

const highlight = ViewPlugin.fromClass(
	class {
		decorations: DecorationSet;
		constructor(view: EditorView) {
			this.decorations = build(view);
		}
		update(u: ViewUpdate) {
			if (u.docChanged || u.viewportChanged) this.decorations = build(u.view);
		}
	},
	{ decorations: (v) => v.decorations }
);

const DIM = { color: 'var(--colour-text-tertiary)' };

const theme = EditorView.theme({
	'.cm-ft-scene-heading': { color: 'var(--colour-primary)', fontWeight: 'bold' },
	'.cm-ft-section': { color: 'var(--colour-primary)', fontWeight: 'bold' },
	'.cm-ft-character': { color: 'var(--colour-accent)', fontWeight: 'bold' },
	'.cm-ft-parenthetical': { color: 'var(--colour-text-secondary)' },
	'.cm-ft-transition, .cm-ft-centred': { color: 'var(--colour-feedback-info)' },
	'.cm-ft-lyrics': { fontStyle: 'italic' },
	'.cm-ft-synopsis, .cm-ft-boneyard, .cm-ft-note': { ...DIM, fontStyle: 'italic' },
	'.cm-ft-page-break, .cm-ft-mark': DIM,
	'.cm-ft-title-page': { color: 'var(--colour-text-secondary)' },
	'.cm-ft-key': { color: 'var(--colour-feedback-info)' },
	'.cm-ft-number': { color: 'var(--colour-feedback-warning)', fontWeight: 'normal' },
	'.cm-ft-extension': { color: 'var(--colour-text-secondary)', fontWeight: 'normal' }
});

/** Fountain's Source highlighting, for the CodeEditor's `extensions`. */
export function fountainSource(): Extension {
	return [bones, highlight, theme, emphasisTheme];
}
