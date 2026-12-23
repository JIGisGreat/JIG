/* A Text Editor area's outline (docs/editors/text-editor/editing.md#outline), shown in its toolbar:
   a Markdown text's headings or a Fountain script's scenes (`outline-read.ts`), read at once when
   a text is shown and again once typing pauses, never on the keystroke; the entry being read,
   followed as the view scrolls or the cursor moves; and going to one, in every mode. In Source
   and Live Preview the entry being read is the one the cursor is under while the cursor is in
   view, else the one at the top of the view; in Reading, the one at the top of the page. */

import type { Extension } from '@codemirror/state';
import { EditorView, ViewPlugin } from '@codemirror/view';
import { untrack } from 'svelte';
import { isMarkdown, languageOf } from '#lib/components/CodeEditor.svelte';
import { entryAt } from '#lib/components/outline.ts';
import { fountainOutline, markdownOutline, matchDrawn, type TextHeading } from './outline-read.ts';
import { isFountain, type MarkdownMode } from './modes.ts';

/** How long typing must pause before the outline is read again, in ms. */
const SETTLE = 300;

/** A Fountain script's Reading, as `ScreenplayPages` gives it. */
export interface ScriptPages {
	goTo(line: number): void;
	/** The source line at `y` on the screen, or null above the first page. */
	lineAt(y: number): number | null;
}

/** What has an outline: Markdown and Fountain. */
export const outlined = (name: string | null | undefined): 'markdown' | 'fountain' | null =>
	isFountain(name) ? 'fountain' : isMarkdown(languageOf(name)) ? 'markdown' : null;

const HEADINGS = '.md > .md-part > :is(h1, h2, h3, h4, h5, h6)';

export class TextOutline {
	entries = $state.raw<TextHeading[]>([]);
	/** The entry being read, or -1. */
	at = $state(-1);
	/** What the entries were read from: a text's key, or null for none. */
	#key: string | null = null;
	#lines: number[] = [];
	#mode: MarkdownMode = 'source';
	#kind: 'markdown' | 'fountain' | null = null;
	/** Whether a script's scenes were numbered (View's Number Scenes). */
	#numbered = false;
	#view: EditorView | null = null;
	#reading: HTMLElement | null = null;
	/** Reading's headings drawn, each with the entry it is (-1 for none). */
	#drawn: { els: HTMLElement[]; entry: number[] } | null = null;
	#frame = 0;
	/** A script's Reading, while it's shown. */
	script: ScriptPages | null = null;

	/** Given to the `CodeEditor`: the view to go in, and its scrolling and cursor followed. */
	readonly extension: Extension = [
		ViewPlugin.define((view) => {
			this.#view = view;
			this.schedule();
			return {
				update: (u) => {
					if (u.selectionSet || u.geometryChanged) this.schedule();
				},
				destroy: () => {
					if (this.#view === view) this.#view = null;
				}
			};
		}),
		EditorView.domEventObservers({ scroll: () => this.schedule() })
	];

	/** Reads the text's outline: at once for a text just shown, otherwise once typing pauses.
	    Null content (the toolbar closed, no text) reads nothing. Called from an effect, whose
	    cleanup it returns. */
	follow(content: string | null, name: string | null | undefined, key: string | null, numbered = false): (() => void) | void {
		const kind = outlined(name);
		if (content === null || !kind || !key) {
			untrack(() => this.#set([], null, null));
			return;
		}
		const run = () => {
			this.#numbered = numbered;
			this.#set(kind === 'fountain' ? fountainOutline(content, numbered) : markdownOutline(content), kind, key);
		};
		if (key !== this.#key || kind !== this.#kind || numbered !== this.#numbered) return untrack(run);
		const timer = setTimeout(run, SETTLE);
		return () => clearTimeout(timer);
	}

	#set(entries: TextHeading[], kind: 'markdown' | 'fountain' | null, key: string | null): void {
		this.entries = entries;
		this.#lines = entries.map((e) => e.line);
		this.#kind = kind;
		this.#key = key;
		this.#drawn = null;
		this.locate();
	}

	/** The mode shown, as it changes. */
	shown(mode: MarkdownMode): void {
		this.#mode = mode;
		this.#drawn = null;
		this.schedule();
	}

	/** Reading's scrolling element, as an attachment. */
	readonly reading = (el: HTMLElement) => {
		this.#reading = el;
		this.#drawn = null;
		const scroll = () => this.schedule();
		el.addEventListener('scroll', scroll, { passive: true });
		this.schedule();
		return () => {
			el.removeEventListener('scroll', scroll);
			if (this.#reading === el) this.#reading = null;
			cancelAnimationFrame(this.#frame);
			this.#frame = 0;
		};
	};

	/** Works out the entry being read on the next frame, at most once a frame: in Source and Live
	    Preview in CodeMirror's own measuring, so the layout it reads is laid out once a frame, as
	    a read of its own before CodeMirror's made typing in a long text take a frame longer. */
	schedule(): void {
		if (!this.entries.length) return;
		const view = this.#view;
		if (this.#mode !== 'reading' && view) {
			view.requestMeasure({ key: this, read: (v) => this.#lineIn(v), write: (line) => this.#atLine(line) });
			return;
		}
		if (this.#frame) return;
		this.#frame = requestAnimationFrame(() => {
			this.#frame = 0;
			this.locate();
		});
	}

	locate(): void {
		if (!this.entries.length) return void (this.at = -1);
		if (this.#mode === 'reading') {
			const top = this.#reading?.getBoundingClientRect();
			if (!top) return;
			const y = top.top + top.height / 4;
			if (this.#kind === 'fountain') {
				const line = this.script?.lineAt(y);
				this.at = line === null || line === undefined ? -1 : entryAt(this.#lines, line);
			} else this.at = this.#readingAt(y);
			return;
		}
		if (this.#view) this.#atLine(this.#lineIn(this.#view));
	}

	/** The line being read: the cursor's while it's in view, else the one a quarter down. */
	#lineIn(view: EditorView): number {
		const box = view.scrollDOM.getBoundingClientRect();
		const head = view.lineBlockAt(view.state.selection.main.head);
		const headY = view.documentTop + head.top;
		const block = headY >= box.top && headY < box.bottom ? head : view.lineBlockAtHeight(box.top + box.height / 4 - view.documentTop);
		return view.state.doc.lineAt(block.from).number - 1;
	}

	#atLine(line: number): void {
		const at = entryAt(this.#lines, line);
		if (at !== this.at) this.at = at;
	}

	/** Reading's headings drawn, matched with the entries by their words. */
	#headings(): { els: HTMLElement[]; entry: number[] } {
		const d = this.#drawn;
		if (d?.els.length && d.els[0].isConnected) return d;
		const els = [...(this.#reading?.querySelectorAll<HTMLElement>(HEADINGS) ?? [])];
		const entry = new Array<number>(els.length).fill(-1);
		matchDrawn(this.entries, els.map((e) => e.textContent ?? '')).forEach((k, i) => {
			if (k >= 0) entry[k] = i;
		});
		const drawn = { els, entry };
		this.#drawn = drawn;
		return drawn;
	}

	/** The entry of the last heading drawn above `y`. */
	#readingAt(y: number): number {
		const { els, entry } = this.#headings();
		let lo = 0;
		let hi = els.length;
		while (lo < hi) {
			const mid = (lo + hi) >> 1;
			if (els[mid].getBoundingClientRect().top <= y) lo = mid + 1;
			else hi = mid;
		}
		for (let k = lo - 1; k >= 0; k--) if (entry[k] >= 0) return entry[k];
		return -1;
	}

	/** Goes to entry `i`: the cursor to its line in Source and Live Preview, its heading or scene
	    to the top of the page in Reading. */
	go(i: number): void {
		const e = this.entries[i];
		if (!e) return;
		this.at = i;
		if (this.#mode === 'reading') {
			if (this.#kind === 'fountain') return void this.script?.goTo(e.line);
			const s = this.#reading;
			const { els, entry } = this.#headings();
			const el = els[entry.indexOf(i)];
			if (!s || !el) return;
			const room = parseFloat(getComputedStyle(document.documentElement).fontSize);
			s.scrollTop += el.getBoundingClientRect().top - s.getBoundingClientRect().top - room;
			return;
		}
		const view = this.#view;
		if (!view) return;
		const line = view.state.doc.line(Math.min(e.line + 1, view.state.doc.lines));
		view.dispatch({ selection: { anchor: line.from }, effects: EditorView.scrollIntoView(line.from, { y: 'start', yMargin: 16 }) });
		view.focus();
	}
}
