/** A Word or LibreOffice document in a Document Viewer or its Full Screen
    (docs/editors/document-viewer.md#word-and-libreoffice-documents): the HTML the engine writes
    from it, cleaned (`doc-html.ts`), shown as one page in the theme; its text size, how far down
    it's read, and finding words, marked with the CSS Custom Highlight API so the page's nodes
    are never changed. */

import { api } from '#lib/graph/workflow.svelte.ts';
import { q } from '../files/files.svelte.ts';
import { cleanDocument } from './doc-html.ts';
import { findIn, query, type Item, type Match } from './pdf-find.ts';
import { ZOOMS } from './pdf-viewer.svelte.ts';

/** What the engine gives for a document. */
interface Shown {
	html:   string;
	title:  string;
	format: string;
}

/** Elements a line ends after, so words either side aren't run together in a search. */
const BLOCKS = new Set(['P', 'LI', 'TD', 'TH', 'TR', 'H1', 'H2', 'H3', 'H4', 'H5', 'H6', 'PRE', 'BLOCKQUOTE', 'BR', 'HR']);
const BLOCK = 'p, li, td, th, h1, h2, h3, h4, h5, h6, pre, blockquote';

// ── Marks ────────────────────────────────────────────────────────────────────

/** Every viewer's found words, and the one shown, as the window's two highlights. */
const marked = new Map<HtmlViewer, { all: Range[]; current: Range | null }>();

/** The highlights made again from `marked`: the found words only when they've changed, as a
    long document's thousands take a moment, and the one shown each time. Each is added in turn,
    never spread into a call: a common word in a long document is found more times than a call
    takes arguments. */
function mark(found: boolean): void {
	if (typeof CSS === 'undefined' || !('highlights' in CSS)) return;
	const current = new Highlight();
	for (const m of marked.values()) if (m.current) current.add(m.current);
	if (found) {
		const all = new Highlight();
		for (const m of marked.values()) for (const r of m.all) all.add(r);
		CSS.highlights.set('doc-found', all);
	}
	CSS.highlights.set('doc-current', current);
}

export class HtmlViewer {
	/** The document's nodes, once read. */
	doc = $state.raw<DocumentFragment | null>(null);
	title = $state('');
	error = $state<string | null>(null);
	/** The text's size, 1 the theme's. */
	zoom = $state(1);
	/** How far down the view's top is, 0 to 1, followed as it scrolls. */
	at = $state(0);

	query = $state('');
	hits = $state.raw<Range[]>([]);
	/** The hit shown, an index into `hits`, or -1. */
	current = $state(-1);
	searching = $state(false);

	/** The element the page scrolls in, the page itself, and the Find field's group, once drawn. */
	scroller = $state.raw<HTMLDivElement | undefined>();
	page = $state.raw<HTMLDivElement | undefined>();
	search = $state.raw<HTMLDivElement | undefined>();

	/** Where to go once the page is drawn, and what to find then. */
	#start = 0;
	#again = '';
	#run = 0;
	/** The page's text, an item a text node, read once it's drawn. */
	#items: { node: Text; item: Item }[] | null = null;

	/** Reads the document at `path`, to show it `at` that far down. */
	async open(path: string, at = 0): Promise<void> {
		this.#start = at;
		const run = ++this.#run;
		try {
			const shown = await api<Shown>(`/api/documents/html?${q({ path })}`);
			if (run !== this.#run) return;
			this.title = shown.title;
			this.doc = cleanDocument(shown.html);
		} catch (e) {
			if (run === this.#run) this.error = e instanceof Error ? e.message : String(e);
		}
	}

	/** Shows the document `other` has read, to show it `at` that far down. */
	show(other: HtmlViewer, at = 0): void {
		this.#start = at;
		this.#run++;
		this.title = other.title;
		this.doc = other.doc;
	}

	close(): void {
		this.#run++;
		marked.delete(this);
		mark(true);
	}

	/** What to find once the page is drawn. */
	findOnStart(q: string): void {
		this.#again = q;
	}

	/** The page drawn: it's scrolled to where it opens, and what was being found found again. */
	started(): void {
		this.#items = null;
		this.goTo(this.#start);
		const q = this.#again;
		this.#again = '';
		if (q.trim()) this.find(q);
	}

	/** Scrolls to `at`, 0 to 1 of the way down. */
	goTo(at: number): void {
		const s = this.scroller;
		if (!s) return;
		s.scrollTop = at * Math.max(0, s.scrollHeight - s.clientHeight);
		this.scrolled();
	}

	scrolled(): void {
		const s = this.scroller;
		if (!s) return;
		const room = s.scrollHeight - s.clientHeight;
		this.at = room > 0 ? s.scrollTop / room : 0;
	}

	/** The next zoom on from this one, up or down. */
	stepped(by: 1 | -1): number {
		const z = this.zoom;
		const next = by > 0 ? ZOOMS.find((s) => s > z + 0.001) : ZOOMS.findLast((s) => s < z - 0.001);
		return next ?? z;
	}

	/** A new text size, keeping the place being read. */
	zoomTo(z: number): void {
		const at = this.at;
		this.zoom = Math.min(4, Math.max(0.25, z));
		requestAnimationFrame(() => this.goTo(at));
	}

	// ── Find ─────────────────────────────────────────────────────────────────

	#read(): { node: Text; item: Item }[] {
		if (this.#items) return this.#items;
		const out: { node: Text; item: Item }[] = [];
		const root = this.page;
		if (!root) return out;
		const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
		let last: Element | null = null;
		// A line ends where its block does, or at a break, so the next word isn't run on.
		for (let n = walk.nextNode(); n; n = walk.nextNode()) {
			if (n instanceof Element) {
				if (BLOCKS.has(n.tagName) && out.length) out[out.length - 1].item.hasEOL = true;
				continue;
			}
			const text = n as Text;
			const block = text.parentElement?.closest(BLOCK) ?? null;
			if (out.length && block !== last) out[out.length - 1].item.hasEOL = true;
			last = block;
			out.push({ node: text, item: { str: text.data } });
		}
		return (this.#items = out);
	}

	/** Finds `q`, ignoring case and the spaces between words, and shows the first found below
	    the view's top. */
	find(q: string): void {
		this.query = q;
		const folded = query(q);
		const items = folded ? this.#read() : [];
		const found = findIn(items.map((i) => i.item), folded);
		this.hits = found.map((m) => this.#range(items, m));
		this.current = -1;
		marked.set(this, { all: this.hits, current: null });
		mark(true);
		if (this.hits.length) this.go(this.#below());
	}

	/** The first hit at or below the view's top, or the first: found by halves, as the hits are
	    in the page's order and each one's place makes the page lay out. */
	#below(): number {
		const top = this.scroller?.getBoundingClientRect().top ?? 0;
		let lo = 0, hi = this.hits.length;
		while (lo < hi) {
			const mid = (lo + hi) >> 1;
			if (this.hits[mid].getBoundingClientRect().top >= top) hi = mid;
			else lo = mid + 1;
		}
		return lo < this.hits.length ? lo : 0;
	}

	#range(items: { node: Text }[], m: Match): Range {
		const r = document.createRange();
		r.setStart(items[m.start[0]].node, Math.min(m.start[1], items[m.start[0]].node.length));
		r.setEnd(items[m.end[0]].node, Math.min(m.end[1], items[m.end[0]].node.length));
		return r;
	}

	/** Shows hit `i`, going round from the last to the first. */
	go(i: number): void {
		const count = this.hits.length;
		if (!count) return;
		this.current = ((i % count) + count) % count;
		const hit = this.hits[this.current];
		marked.set(this, { all: this.hits, current: hit });
		mark(false);
		this.#reveal(hit);
	}

	#reveal(hit: Range): void {
		const s = this.scroller;
		if (!s) return;
		const box = hit.getBoundingClientRect(), view = s.getBoundingClientRect();
		if (box.top < view.top || box.bottom > view.bottom) {
			s.scrollTop += box.top - view.top - s.clientHeight / 3;
			this.scrolled();
		}
	}
}
