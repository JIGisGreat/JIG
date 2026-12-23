/* What Source and Live Preview share of a screenplay in the CodeEditor
   (docs/editors/text-editor/fountain.md): the lines in view, read by `fountain.ts` as the engine
   reads them. Only the stretch around what's in view is read (`stretch`), so a long script costs
   no more than a short one; the boneyard, which can reach past an empty line, is found in the
   whole text, again only when a change could make or break a `/*` or `*\/`. */

import { StateField, type ChangeSet, type Text } from '@codemirror/state';
import { EditorView } from '@codemirror/view';
import { boneyardOf, read, stretch, type LineRead } from './fountain.ts';

type Places = [number, number][];

/** Whether a change could make or break a `/*` or `*\/`: a `/` or `*` typed, deleted or beside. */
function touchesBones(update: { startState: { doc: Text }; state: { doc: Text }; changes: ChangeSet }): boolean {
	let touched = false;
	const near = /[/*]/;
	update.changes.iterChanges((fromA, toA, fromB, toB, inserted) => {
		if (touched) return;
		const doc = update.state.doc;
		touched =
			near.test(inserted.toString()) ||
			near.test(update.startState.doc.sliceString(fromA, toA)) ||
			near.test(doc.sliceString(Math.max(0, fromB - 1), fromB)) ||
			near.test(doc.sliceString(toB, Math.min(doc.length, toB + 1)));
	});
	return touched;
}

/** The boneyard's places in the whole text. */
export const bones = StateField.define<Places>({
	create: (state) => boneyardOf(state.doc.toString()),
	update(places, tr) {
		if (!tr.docChanged) return places;
		if (touchesBones(tr)) return boneyardOf(tr.state.doc.toString());
		return places.map(([a, b]): [number, number] => [tr.changes.mapPos(a, 1), tr.changes.mapPos(b, -1)]);
	}
});

/** Whether `at` is inside one of `places`, sorted. */
function inside(places: Places, at: number): boolean {
	let lo = 0;
	let hi = places.length;
	while (lo < hi) {
		const mid = (lo + hi) >> 1;
		if (places[mid][1] <= at) lo = mid + 1;
		else hi = mid;
	}
	return lo < places.length && places[lo][0] < at;
}

/** A line in view, read, and where it starts in the document. */
export interface Seen {
	from: number;
	line: LineRead;
}

/** The lines in view, each read as the whole text reads it. Needs `bones`. */
export function inView(view: EditorView): Seen[] {
	const { doc } = view.state;
	const places = view.state.field(bones);
	const ranges = view.visibleRanges;
	if (!ranges.length) return [];
	const first = doc.lineAt(ranges[0].from).number - 1;
	const last = doc.lineAt(ranges[ranges.length - 1].to).number - 1;
	const [a, b] = stretch((n) => doc.line(n + 1).text, doc.lines, first, last, (n) => inside(places, doc.line(n + 1).from));
	const from = doc.line(a + 1).from;
	const to = doc.line(b + 1).to;
	const within = places.filter(([x, y]) => y > from && x < to).map(([x, y]): [number, number] => [Math.max(x, from) - from, Math.min(y, to) - from]);
	const lines = read(doc.sliceString(from, to), a === 0, within);
	const out: Seen[] = [];
	for (let n = first; n <= last; n++) out.push({ from: doc.line(n + 1).from, line: lines[n - a] });
	return out;
}

/** Emphasis, notes and the boneyard, drawn alike in both modes. */
export const emphasisTheme = EditorView.theme({
	'.cm-ft-hidden': { color: 'var(--colour-text-tertiary)', fontStyle: 'italic' },
	'.cm-ft-b, .cm-ft-bi, .cm-ft-bu, .cm-ft-biu': { fontWeight: 'bold' },
	'.cm-ft-i, .cm-ft-bi, .cm-ft-iu, .cm-ft-biu': { fontStyle: 'italic' },
	'.cm-ft-u, .cm-ft-bu, .cm-ft-iu, .cm-ft-biu': { textDecoration: 'underline' }
});
