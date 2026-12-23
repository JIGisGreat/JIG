/* Live Preview (docs/editors/text-editor/editing.md#markdowns-modes): Markdown's formatting shown
   in place while it's edited, as Obsidian's Live Preview. Emphasis, strong, strikethrough, code,
   headings and links are drawn as they look, their marks (`**`, `` ` ``, `# `, `[`, `](…)`)
   hidden unless the cursor is in them; a quote's `>` unless it's on that line. A bullet is a dot
   and a task's `[ ]` a box, unless they're selected; a rule is a line, a code block is set apart
   and its fences hidden, and a picture is shown, unless the cursor is in them. A hidden mark is
   atomic, so the cursor steps over it rather than into nothing. Only what's on screen is looked
   at, so a long text costs no more than a short one; tables and charts are `markdown-live-
   blocks.ts`. Ctrl+click (Cmd+click) on a link to the web opens it in a new tab, as a link in
   Markdown does. */

import { syntaxTree } from '@codemirror/language';
import { RangeSet, type Extension, type Range } from '@codemirror/state';
import { Decoration, EditorView, ViewPlugin, type DecorationSet, type ViewUpdate } from '@codemirror/view';
import { liveBlocks } from './markdown-live-blocks.ts';
import { BulletWidget, RenderedWidget, RuleWidget, TaskWidget, type Resolve } from './markdown-live-widgets.ts';

/** A node of the syntax tree (`@lezer/common`'s, which isn't a dependency of JIG's own). */
type SyntaxNode = ReturnType<ReturnType<typeof syntaxTree>['resolveInner']>;

const HIDE = Decoration.replace({});
const CODE = Decoration.mark({ class: 'cm-lp-code' });
const LINES = [1, 2, 3, 4, 5, 6].map((n) => Decoration.line({ class: `cm-lp-h cm-lp-h${n}` }));
const QUOTE = Decoration.line({ class: 'cm-lp-quote' });
const FENCE = Decoration.line({ class: 'cm-lp-fence' });
const BULLET = Decoration.replace({ widget: new BulletWidget() });
const RULE = Decoration.replace({ widget: new RuleWidget() });
const TASKS = [false, true].map((done) => Decoration.replace({ widget: new TaskWidget(done) }));

/** The marks each inline element hides while the cursor isn't in it. */
const MARKS: Record<string, Set<string>> = {
	Emphasis: new Set(['EmphasisMark']),
	StrongEmphasis: new Set(['EmphasisMark']),
	Strikethrough: new Set(['StrikethroughMark']),
	InlineCode: new Set(['CodeMark']),
	Autolink: new Set(['LinkMark'])
};

/** A link's address, if it's one that opens: the web, or mail. */
const opens = (url: string) => (/^(https?:|mailto:)/i.test(url.trim()) ? url.trim() : null);

interface Built {
	decorations: DecorationSet;
	/** Only the hidden marks: what the cursor steps over. */
	hidden: DecorationSet;
}

function build(view: EditorView, resolve?: Resolve): Built {
	const { state } = view;
	const ranges = view.hasFocus ? state.selection.ranges : [];
	const touched = (from: number, to: number) => ranges.some((r) => r.from <= to && r.to >= from);
	/** Selected, not only beside the cursor: a bullet and a task's box stay drawn while typing. */
	const selected = (from: number, to: number) => ranges.some((r) => r.from < to && r.to > from);
	const touchedLine = (pos: number) => {
		const line = state.doc.lineAt(pos);
		return touched(line.from, line.to);
	};
	const shown: Range<Decoration>[] = [];
	const hidden: Range<Decoration>[] = [];
	const hide = (from: number, to: number) => from < to && hidden.push(HIDE.range(from, to));
	const space = (pos: number) => (state.sliceDoc(pos, pos + 1) === ' ' ? 1 : 0);
	/** A line decoration on each of a block's lines on screen. */
	const lines = (deco: Decoration, from: number, to: number, start: number, end: number) => {
		for (let pos = Math.max(from, start); pos <= Math.min(to, end); ) {
			const line = state.doc.lineAt(pos);
			shown.push(deco.range(line.from));
			pos = line.to + 1;
		}
	};
	const tree = syntaxTree(state);
	for (const { from, to } of view.visibleRanges) {
		tree.iterate({
			from,
			to,
			enter: (ref) => {
				const node = ref.node;
				const heading = /^ATXHeading(\d)$/.exec(ref.name) ?? /^SetextHeading(\d)$/.exec(ref.name);
				if (heading) {
					shown.push(LINES[Number(heading[1]) - 1].range(state.doc.lineAt(node.from).from));
					if (ref.name.startsWith('ATX') && !touched(node.from, node.to)) hideHeading(node, state.sliceDoc(node.from, node.to), hide);
					return;
				}
				switch (ref.name) {
					case 'Blockquote':
						lines(QUOTE, node.from, node.to, from, to);
						return;
					case 'QuoteMark':
						if (!touchedLine(node.from)) hide(node.from, node.to + space(node.to));
						return;
					case 'ListMark':
						if (node.parent?.getChild('Task')) {
							if (!selected(node.from, node.to + space(node.to))) hide(node.from, node.to + space(node.to));
						} else if (node.parent?.parent?.name === 'BulletList' && !selected(node.from, node.to)) {
							shown.push(BULLET.range(node.from, node.to));
						}
						return;
					case 'TaskMarker':
						if (!selected(node.from, node.to)) shown.push(TASKS[/x/i.test(state.sliceDoc(node.from, node.to)) ? 1 : 0].range(node.from, node.to));
						return;
					case 'HorizontalRule':
						if (!touchedLine(node.from)) shown.push(RULE.range(node.from, node.to));
						return;
					case 'FencedCode':
						lines(FENCE, node.from, node.to, from, to);
						if (!touched(node.from, node.to)) {
							for (let c = node.firstChild; c; c = c.nextSibling) if (c.name === 'CodeMark' || c.name === 'CodeInfo') hide(c.from, c.to);
						}
						return false;
					case 'Image':
						if (touched(node.from, node.to)) return;
						shown.push(Decoration.replace({ widget: new RenderedWidget(state.sliceDoc(node.from, node.to), false, resolve) }).range(node.from, node.to));
						return false;
				}
				if (ref.name === 'InlineCode') shown.push(CODE.range(node.from, node.to));
				if (touched(node.from, node.to)) return;
				if (ref.name === 'Link') hideLink(node, hide);
				const marks = MARKS[ref.name];
				if (marks) for (let c = node.firstChild; c; c = c.nextSibling) if (marks.has(c.name)) hide(c.from, c.to);
			}
		});
	}
	return { decorations: RangeSet.of([...shown, ...hidden], true), hidden: RangeSet.of(hidden, true) };
}

/** `## Title ##`: the opening marks with the space after them, and closing ones with the space
    before. */
function hideHeading(node: SyntaxNode, text: string, hide: (from: number, to: number) => void) {
	for (let c = node.firstChild; c; c = c.nextSibling) {
		if (c.name !== 'HeaderMark') continue;
		if (c.from === node.from) hide(c.from, c.to + (text[c.to - node.from] === ' ' ? 1 : 0));
		else hide(c.from - (text[c.from - node.from - 1] === ' ' ? 1 : 0), c.to);
	}
}

/** `[text](address "title")` or `[text][label]`: the `[`, and everything from the `]` on. */
function hideLink(node: SyntaxNode, hide: (from: number, to: number) => void) {
	const marks: SyntaxNode[] = [];
	for (let c = node.firstChild; c; c = c.nextSibling) if (c.name === 'LinkMark') marks.push(c);
	if (marks.length < 2) return;
	hide(marks[0].from, marks[0].to);
	hide(marks[1].from, node.to);
}

/** The address of the link at `pos`, if it opens. */
function linkAt(view: EditorView, pos: number): string | null {
	for (let n: SyntaxNode | null = syntaxTree(view.state).resolveInner(pos, 1); n; n = n.parent) {
		if (n.name !== 'Link' && n.name !== 'Autolink') continue;
		const url = n.getChild('URL');
		return url ? opens(view.state.sliceDoc(url.from, url.to)) : null;
	}
	return null;
}

const livePlugin = (resolve?: Resolve) =>
	ViewPlugin.fromClass(
		class {
			decorations: DecorationSet;
			hidden: DecorationSet;
			constructor(view: EditorView) {
				({ decorations: this.decorations, hidden: this.hidden } = build(view, resolve));
			}
			update(u: ViewUpdate) {
				if (u.docChanged || u.viewportChanged || u.selectionSet || u.focusChanged || syntaxTree(u.startState) !== syntaxTree(u.state)) {
					({ decorations: this.decorations, hidden: this.hidden } = build(u.view, resolve));
				}
			}
		},
		{ decorations: (p) => p.decorations }
	);

/* Drawn as Reading draws it: the text font, headings and code in the text's colour rather than
   Source's highlighting. `&.cm-lp` outweighs CodeEditor's own theme. */
const theme = EditorView.theme({
	'&.cm-lp .cm-scroller': { fontFamily: 'var(--font-family-body)' },
	// The column and room Reading has (the Text Editor's `--page-*`): centred, as wide as a page
	// reads well, the line numbers left at the area's edge.
	'&.cm-lp .cm-content': {
		flexGrow: '1',
		maxInlineSize: 'calc(var(--page-width, 48rem) + 2 * var(--page-pad-inline, var(--space-lg)))',
		marginInline: 'auto',
		padding: 'var(--page-pad-block, var(--space-md)) var(--page-pad-inline, var(--space-lg))'
	},
	'.cm-lp-h': { fontWeight: 'bold' },
	'.cm-lp-h span, .cm-lp-code, .cm-lp-code span': { color: 'var(--colour-text-primary)' },
	'.cm-lp-h1': { fontSize: 'var(--font-size-xl)' },
	'.cm-lp-h2': { fontSize: 'var(--font-size-lg)' },
	'.cm-lp-h3': { fontSize: 'var(--font-size-md)' },
	'.cm-lp-code': {
		fontFamily: 'var(--font-family-mono)',
		backgroundColor: 'color-mix(in srgb, var(--colour-text-primary) 8%, transparent)',
		borderRadius: 'var(--radius-sm)'
	},
	'&.cm-lp .cm-lp-quote': {
		borderInlineStart: 'var(--border-width-lg) solid var(--colour-border-strong, var(--colour-border-default))',
		paddingInlineStart: 'var(--space-sm)',
		color: 'var(--colour-text-secondary)'
	},
	'&.cm-lp .cm-lp-fence': { fontFamily: 'var(--font-family-mono)', backgroundColor: 'color-mix(in srgb, var(--colour-text-primary) 5%, transparent)' },
	// The text's size, as the lines around it, rather than `Markdown`'s own.
	'.cm-lp-block .md, .cm-lp-picture .md': { '--md-font-size': 'inherit' },
	'.cm-lp-bullet': { display: 'inline-block', minInlineSize: '0.6em', fontWeight: 'bold', color: 'var(--colour-text-secondary)' },
	'.cm-lp-task': { margin: '0 0.2em 0 0', verticalAlign: 'middle', cursor: 'pointer' },
	'.cm-lp-hr': { display: 'inline-block', inlineSize: '100%', verticalAlign: 'middle', borderBlockStart: 'var(--border-width-sm) solid var(--colour-border-default)' },
	'.cm-lp-picture': { display: 'inline-block', maxInlineSize: '100%', verticalAlign: 'top' },
	'.cm-lp-block': { position: 'relative', padding: 'var(--space-2xs) 0', fontFamily: 'var(--font-family-body)' },
	'.cm-lp-edit': {
		position: 'absolute',
		insetBlockStart: 'var(--space-2xs)',
		insetInlineEnd: '0',
		padding: '0 var(--space-xs)',
		border: 'var(--border-width-sm) solid var(--colour-border-default)',
		borderRadius: 'var(--radius-sm)',
		background: 'var(--colour-bg-surface-raised)',
		color: 'var(--colour-text-secondary)',
		font: 'inherit',
		fontSize: 'var(--font-size-xs)',
		cursor: 'pointer',
		opacity: '0'
	},
	'.cm-lp-block:hover .cm-lp-edit, .cm-lp-edit:focus-visible': { opacity: '1' },
	'.cm-lp-edit:focus-visible': { outline: 'none', boxShadow: 'var(--shadow-focus-ring)' }
});

/** Live Preview, for a Markdown text's CodeEditor: pictures shown from `resolve`, as `Markdown`'s. */
export function livePreview(resolve?: Resolve): Extension {
	const plugin = livePlugin(resolve);
	return [
		plugin,
		liveBlocks(resolve),
		theme,
		EditorView.editorAttributes.of({ class: 'cm-lp' }),
		EditorView.atomicRanges.of((view) => view.plugin(plugin)?.hidden ?? Decoration.none),
		EditorView.domEventHandlers({
			mousedown(e, view) {
				if (!(e.ctrlKey || e.metaKey) || e.button !== 0) return false;
				const pos = view.posAtCoords(e);
				const url = pos === null ? null : linkAt(view, pos);
				if (!url) return false;
				e.preventDefault();
				window.open(url, '_blank', 'noopener,noreferrer');
				return true;
			}
		})
	];
}
