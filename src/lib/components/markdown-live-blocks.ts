/* Live Preview's blocks drawn in place of their lines
   (docs/editors/text-editor/editing.md#markdowns-modes): a table and a `chart` fence, rendered by
   `Markdown` as Reading draws them, unless the cursor is in them. A decoration that replaces whole
   lines must come from the editor's state rather than a view plugin, so this is a state field, and
   it looks only at the text's top-level blocks (a chart in a list or a quote stays code, as
   `markdown-charts.ts` has it), which is quick in a long text. */

import { syntaxTree } from '@codemirror/language';
import { StateEffect, StateField, type EditorState, type Extension, type Range } from '@codemirror/state';
import { Decoration, EditorView, type DecorationSet } from '@codemirror/view';
import { chartFrom } from './markdown-charts.ts';
import { RenderedWidget, type Resolve } from './markdown-live-widgets.ts';

/** Whether the editor has focus: one without it shows every block drawn, as Live Preview's marks. */
const focus = StateEffect.define<boolean>();

interface Blocks {
	focused: boolean;
	decorations: DecorationSet;
}

function build(state: EditorState, focused: boolean, resolve?: Resolve): DecorationSet {
	const ranges = focused ? state.selection.ranges : [];
	const out: Range<Decoration>[] = [];
	for (let node = syntaxTree(state).topNode.firstChild; node; node = node.nextSibling) {
		if (node.name !== 'Table' && node.name !== 'FencedCode') continue;
		const { from, to } = node;
		if (ranges.some((r) => r.from <= to && r.to >= from)) continue;
		if (node.name === 'FencedCode') {
			const info = node.getChild('CodeInfo');
			const body = node.getChild('CodeText');
			if (!info || !body || !chartFrom(state.sliceDoc(info.from, info.to), state.sliceDoc(body.from, body.to))) continue;
		}
		out.push(Decoration.replace({ widget: new RenderedWidget(state.sliceDoc(from, to), true, resolve), block: true }).range(from, to));
	}
	return Decoration.set(out);
}

/** Tables and charts drawn, pictures in them shown from `resolve`. */
export function liveBlocks(resolve?: Resolve): Extension {
	const field = StateField.define<Blocks>({
		create: (state) => ({ focused: false, decorations: build(state, false, resolve) }),
		update(value, tr) {
			let { focused } = value;
			for (const e of tr.effects) if (e.is(focus)) focused = e.value;
			const same = focused === value.focused && !tr.docChanged && !tr.selection && syntaxTree(tr.startState) === syntaxTree(tr.state);
			return same ? value : { focused, decorations: build(tr.state, focused, resolve) };
		},
		provide: (f) => EditorView.decorations.from(f, (v) => v.decorations)
	});
	return [field, EditorView.focusChangeEffect.of((_, focusing) => focus.of(focusing))];
}
