/* Live Preview's widgets (docs/editors/text-editor/editing.md#markdowns-modes): what a Markdown
   mark or block is drawn as while the cursor isn't in it. A bullet, a task's box (ticked by a
   click), a rule, and Markdown rendered by the design system's `Markdown` (a table, a chart, a
   picture), so each looks as Reading draws it. */

import { mount, unmount } from 'svelte';
import { WidgetType, type EditorView } from '@codemirror/view';
import { t } from '#lib/i18n/i18n.svelte.ts';
import Markdown from './Markdown.svelte';

/** Where a picture is shown from, as `Markdown`'s `resolve`. */
export type Resolve = (href: string) => { src: string; where: string } | null;

export class BulletWidget extends WidgetType {
	eq() {
		return true;
	}
	toDOM() {
		const span = document.createElement('span');
		span.className = 'cm-lp-bullet';
		span.textContent = '•';
		return span;
	}
}

/** A task's `[ ]` or `[x]` as a box; a click ticks it in the text, as a key would. */
export class TaskWidget extends WidgetType {
	constructor(readonly done: boolean) {
		super();
	}
	eq(other: TaskWidget) {
		return other.done === this.done;
	}
	toDOM(view: EditorView) {
		const box = document.createElement('input');
		box.type = 'checkbox';
		box.className = 'cm-lp-task';
		box.checked = this.done;
		box.tabIndex = -1;
		box.setAttribute('aria-label', t('Done'));
		box.addEventListener('mousedown', (e) => {
			e.preventDefault();
			if (view.state.readOnly) return;
			const at = view.posAtDOM(box);
			const was = view.state.sliceDoc(at, at + 3);
			if (!/^\[[ xX]\]$/.test(was)) return;
			view.dispatch({ changes: { from: at, to: at + 3, insert: this.done ? '[ ]' : '[x]' }, userEvent: 'input' });
		});
		box.addEventListener('click', (e) => e.preventDefault());
		return box;
	}
	ignoreEvent() {
		return true;
	}
}

export class RuleWidget extends WidgetType {
	eq() {
		return true;
	}
	toDOM() {
		const span = document.createElement('span');
		span.className = 'cm-lp-hr';
		return span;
	}
}

/** Markdown drawn by `Markdown`: a block (a table or a chart, with Edit to show its Markdown) or
    a picture in its line. A click on it puts the cursor there, showing its Markdown, except on
    what it does itself: a link, a button, a chart. */
export class RenderedWidget extends WidgetType {
	private shown: ReturnType<typeof mount> | null = null;

	constructor(
		readonly source: string,
		readonly block: boolean,
		readonly resolve?: Resolve
	) {
		super();
	}

	eq(other: RenderedWidget) {
		return other.source === this.source && other.block === this.block && other.resolve === this.resolve;
	}

	get estimatedHeight() {
		if (!this.block) return -1;
		return /^\s*```/.test(this.source) ? 270 : this.source.split('\n').length * 30;
	}

	toDOM(view: EditorView) {
		const box = document.createElement(this.block ? 'div' : 'span');
		box.className = this.block ? 'cm-lp-block' : 'cm-lp-picture';
		const target = document.createElement('div');
		box.append(target);
		this.shown = mount(Markdown, { target, props: { source: this.source, resolve: this.resolve } });
		if (this.block) {
			const edit = document.createElement('button');
			edit.type = 'button';
			edit.className = 'cm-lp-edit';
			edit.textContent = t('Edit');
			edit.dataset.tooltip = t('Show its Markdown');
			edit.addEventListener('mousedown', (e) => e.preventDefault());
			edit.addEventListener('click', () => {
				view.dispatch({ selection: { anchor: view.posAtDOM(box) } });
				view.focus();
			});
			box.append(edit);
		}
		return box;
	}

	destroy() {
		if (this.shown) void unmount(this.shown);
		this.shown = null;
	}

	ignoreEvent(e: Event) {
		return e.target instanceof Element && !!e.target.closest('a, button, input, .md-chart');
	}
}
