/* A Document Viewer's outline (docs/editors/document-viewer.md#outline), shown in its toolbar:
   a PDF's bookmarks, where it has them, each found on its page as the viewer reads the PDF; or a
   Word, LibreOffice or EPUB document's headings, from the HTML the engine wrote. The entry being
   read follows the view, and going to one scrolls there. Made once a viewer has its document. */

import type { PDFDocumentProxy } from 'pdfjs-dist';
import type { OutlineEntry } from '#lib/components/outline.ts';
import { HtmlViewer } from './html-viewer.svelte.ts';
import { placeOf, type Place, type PdfViewer } from './pdf-viewer.svelte.ts';

const HEADINGS = 'h1, h2, h3, h4, h5, h6';

/** How many bookmarks are found on their pages at a time, while the PDF is read. */
const BATCH = 100;

type Bookmark = Awaited<ReturnType<PDFDocumentProxy['getOutline']>>[number];

/** A PDF's bookmarks in reading order, each with its depth, walked with a stack. */
function flatten(tree: Bookmark[]): { entries: OutlineEntry[]; dests: unknown[] } {
	const entries: OutlineEntry[] = [];
	const dests: unknown[] = [];
	const stack: [Bookmark, number][] = tree.map((b): [Bookmark, number] => [b, 1]).reverse();
	while (stack.length) {
		const [b, depth] = stack.pop()!;
		entries.push({ label: b.title.trim() || '…', depth });
		dests.push(b.dest);
		for (let i = (b.items?.length ?? 0) - 1; i >= 0; i--) stack.push([b.items[i] as Bookmark, depth + 1]);
	}
	return { entries, dests };
}

export class DocOutline {
	entries = $state.raw<OutlineEntry[]>([]);
	/** Whether the PDF's bookmarks are still being read. */
	loading = $state(true);
	/** Each bookmark's place once found, counted by `found` so the entry being read follows. */
	#places: (Place | null | undefined)[] = [];
	found = $state(0);
	#headings: HTMLElement[] = [];
	#gone = false;

	constructor(readonly v: PdfViewer | HtmlViewer) {}

	async load(): Promise<void> {
		const v = this.v;
		if (v instanceof HtmlViewer) {
			const doc = v.doc;
			this.entries = doc ? [...doc.querySelectorAll(HEADINGS)].map((h) => ({ label: h.textContent?.trim() || '…', depth: Number(h.tagName[1]) })) : [];
			this.loading = false;
			return;
		}
		const doc = v.doc;
		if (!doc) return;
		const { entries, dests } = flatten((await doc.getOutline().catch(() => null)) ?? []);
		if (this.#gone) return;
		this.entries = entries;
		this.#places = new Array(dests.length);
		this.loading = false;
		for (let i = 0; i < dests.length; i += BATCH) {
			const batch = await Promise.all(dests.slice(i, i + BATCH).map((d) => placeOf(doc, d).catch(() => null)));
			if (this.#gone) return;
			batch.forEach((p, k) => (this.#places[i + k] = p));
			this.found++;
		}
	}

	close(): void {
		this.#gone = true;
	}

	/** The entry being read, or -1: in a PDF the bookmark furthest down at or above a third of
	    the view, as its page being read is; in a document the last heading above a quarter. */
	at(): number {
		const v = this.v;
		if (v instanceof HtmlViewer) {
			void v.at;
			return this.#headingAt(v);
		}
		void this.found;
		const line = v.top + v.view.height / 3;
		let best = -1;
		let most = -Infinity;
		this.#places.forEach((p, i) => {
			if (!p) return;
			const y = v.yOf(p);
			if (y <= line + 1 && y >= most) {
				most = y;
				best = i;
			}
		});
		return best;
	}

	/** The document's headings as drawn, read again once the page is drawn again. */
	#drawn(v: HtmlViewer): HTMLElement[] {
		if (!this.#headings.length || !this.#headings[0].isConnected) this.#headings = [...(v.page?.querySelectorAll<HTMLElement>(HEADINGS) ?? [])];
		return this.#headings;
	}

	#headingAt(v: HtmlViewer): number {
		const s = v.scroller;
		if (!s) return -1;
		const box = s.getBoundingClientRect();
		const line = box.top + box.height / 4;
		const els = this.#drawn(v);
		let lo = 0;
		let hi = els.length;
		while (lo < hi) {
			const mid = (lo + hi) >> 1;
			if (els[mid].getBoundingClientRect().top <= line) lo = mid + 1;
			else hi = mid;
		}
		return lo - 1;
	}

	/** Scrolls entry `i` to the top of the view. */
	go(i: number): void {
		const v = this.v;
		const s = v.scroller;
		if (!s) return;
		if (v instanceof HtmlViewer) {
			const el = this.#drawn(v)[i];
			if (!el) return;
			const room = parseFloat(getComputedStyle(document.documentElement).fontSize);
			s.scrollTop += el.getBoundingClientRect().top - s.getBoundingClientRect().top - room;
			v.scrolled();
			return;
		}
		const p = this.#places[i];
		if (p) v.goToPlace(p);
	}
}
