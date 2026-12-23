/** A PDF in a Document Viewer or its Full Screen (docs/editors/document-viewer.md): the document
    pdf.js read, its pages' sizes and where each is, the zoom, the page being read, going to a
    page, and finding words. The pages are drawn only near the view (`PdfPage.svelte`), so a long
    PDF opens as fast as a short one. */

import type { PDFDocumentLoadingTask, PDFDocumentProxy, PDFPageProxy } from 'pdfjs-dist';
import { tick } from 'svelte';
import { openPdf } from '../files/pdf-view.ts';
import { findIn, query, type Hit, type Item } from './pdf-find.ts';

export type TextContent = Awaited<ReturnType<PDFPageProxy['getTextContent']>>;

/** A PDF's point as CSS pixels: at 100% a page is its printed size, as pdf.js's viewer has it. */
export const PDF_TO_CSS = 96 / 72;
/** The space between pages, and around them, in CSS pixels. */
export const GAP = 12;
export const ZOOMS = [0.25, 0.5, 0.67, 0.75, 0.9, 1, 1.1, 1.25, 1.5, 1.75, 2, 2.5, 3, 4];
const MIN_ZOOM = 0.1;
const MAX_ZOOM = 8;

/** The texts a search reads before showing what it's found so far. */
const BATCH = 25;

/** Automatic fits the width, but no larger than this, as a browser's PDF viewer does. */
const MAX_AUTO = 1.25;

export type Fit = 'auto' | 'width' | 'page' | null;

/** Where a bookmark or a link goes: its page, from 1, and how far up the page, in points, if it
    says. */
export interface Place {
	page: number;
	top: number | null;
}

/** Where a destination goes, or null for one that goes nowhere in the PDF (a link to the web). */
export async function placeOf(doc: PDFDocumentProxy, dest: unknown): Promise<Place | null> {
	const explicit = typeof dest === 'string' ? await doc.getDestination(dest) : dest;
	if (!Array.isArray(explicit) || explicit[0] === null || explicit[0] === undefined) return null;
	const ref = explicit[0];
	const index = typeof ref === 'number' ? ref : await doc.getPageIndex(ref);
	const kind = (explicit[1] as { name?: string } | undefined)?.name;
	const top = kind === 'XYZ' ? explicit[3] : kind === 'FitH' || kind === 'FitBH' ? explicit[2] : null;
	return { page: index + 1, top: typeof top === 'number' ? top : null };
}

/** A link on a page to a place in the PDF: where it's drawn, in the page's points, and where it goes. */
export interface PageLink {
	rect: [number, number, number, number];
	place: Place;
}

/** A page's links to places in the PDF. A link to the web, a file or a script isn't one. */
async function pageLinks(doc: PDFDocumentProxy, n: number): Promise<PageLink[]> {
	const page = await doc.getPage(n);
	const notes = (await page.getAnnotations({ intent: 'display' }).catch(() => [])) as { subtype?: string; url?: string; unsafeUrl?: string; dest?: unknown; rect?: number[] }[];
	const out: PageLink[] = [];
	for (const a of notes) {
		if (a.subtype !== 'Link' || a.url || a.unsafeUrl || !a.dest || !a.rect) continue;
		const place = await placeOf(doc, a.dest).catch(() => null);
		if (place) out.push({ rect: [a.rect[0], a.rect[1], a.rect[2], a.rect[3]], place });
	}
	return out;
}

export class PdfViewer {
	doc = $state.raw<PDFDocumentProxy | null>(null);
	/** Each page's size in points, its first's until it's drawn. */
	sizes = $state.raw<[number, number][]>([]);
	zoom = $state(1);
	/** What the zoom follows as the view's size changes: its width up to 125%, its width, the
	    whole page, or nothing. */
	fit = $state<Fit>('auto');
	/** How far down the view is, and how big it is, in CSS pixels. */
	top = $state(0);
	view = $state({ width: 0, height: 0 });
	/** Asking for a password: whether the last one was wrong. */
	asking = $state<{ wrong: boolean } | null>(null);
	error = $state<string | null>(null);

	query = $state('');
	hits = $state.raw<Hit[]>([]);
	/** The hit shown, an index into `hits`, or -1. */
	current = $state(-1);
	searching = $state(false);
	/** Counts each move to a hit, so the page it's on scrolls it into view once. */
	reveal = $state(0);

	/** The element the pages scroll in, and the Find field's group, once drawn. */
	scroller = $state.raw<HTMLDivElement | undefined>();
	search = $state.raw<HTMLDivElement | undefined>();
	/** The page to go to once the PDF is open. */
	#start = 1;
	#again = '';

	/** pdf.js, once the PDF is open: its text layer draws the pages' text. */
	lib: typeof import('pdfjs-dist') | null = null;
	#task: PDFDocumentLoadingTask | null = null;
	#answer: ((password: string) => void) | null = null;
	#texts = new Map<number, Promise<TextContent>>();
	#links = new Map<number, Promise<PageLink[]>>();
	#search = 0;

	/** Each page's top, in CSS pixels at the zoom, and the whole height after the last. */
	offsets = $derived.by(() => {
		const out: number[] = [];
		let y = GAP;
		for (const [, h] of this.sizes) {
			out.push(y);
			y += h * PDF_TO_CSS * this.zoom + GAP;
		}
		out.push(y);
		return out;
	});

	/** The widest page's width at the zoom, with the gap each side. */
	width = $derived(Math.max(0, ...this.sizes.map(([w]) => w)) * PDF_TO_CSS * this.zoom + 2 * GAP);

	/** The page being read: the last whose top is above a third of the view. */
	page = $derived.by(() => {
		const line = this.top + this.view.height / 3;
		let lo = 0, hi = this.sizes.length - 1;
		while (lo < hi) {
			const mid = (lo + hi + 1) >> 1;
			if (this.offsets[mid] <= line) lo = mid;
			else hi = mid - 1;
		}
		return lo + 1;
	});

	/** The pages to draw: those in view, and a screen's worth either side. */
	near = $derived.by(() => {
		const from = this.top - this.view.height, to = this.top + 2 * this.view.height;
		const out: number[] = [];
		for (let i = 0; i < this.sizes.length; i++)
			if (this.offsets[i + 1] > from && this.offsets[i] < to) out.push(i + 1);
		return out;
	});

	/** Opens the PDF at `path` at a page, asking for its password if it needs one. */
	async open(path: string, page = 1): Promise<void> {
		this.#start = page;
		const { task, lib } = await openPdf(path);
		this.lib = lib;
		this.#task = task;
		task.onPassword = (answer: (password: string) => void, reason: number) => {
			this.#answer = answer;
			this.asking = { wrong: reason === lib.PasswordResponses.INCORRECT_PASSWORD };
		};
		try {
			const doc = await task.promise;
			if (this.#task !== task) return;
			const first = (await doc.getPage(1)).getViewport({ scale: 1 });
			this.asking = null;
			this.sizes = Array.from({ length: doc.numPages }, () => [first.width, first.height]);
			this.doc = doc;
		} catch (e) {
			if (this.#task === task) this.error = e instanceof Error ? e.message : String(e);
		}
	}

	answer(password: string): void {
		this.#answer?.(password);
	}

	close(): void {
		this.#links.clear();
		this.#search++;
		void this.#task?.destroy();
		this.#task = null;
		this.doc = null;
	}

	/** A page's text, read once. */
	text(n: number): Promise<TextContent> {
		const doc = this.doc;
		if (!doc) return Promise.reject(new Error('No PDF'));
		let found = this.#texts.get(n);
		if (!found) {
			found = doc.getPage(n).then((p) => p.getTextContent());
			this.#texts.set(n, found);
		}
		return found;
	}

	/** A page's links to places in the PDF, where each is and goes, worked out once however often the
	    page is drawn again (every zoom and redraw asked `getAnnotations` and `placeOf` anew). */
	links(n: number): Promise<PageLink[]> {
		const doc = this.doc;
		if (!doc) return Promise.resolve([]);
		let found = this.#links.get(n);
		if (!found) {
			found = pageLinks(doc, n);
			this.#links.set(n, found);
		}
		return found;
	}

	/** A page's size in points, as it's drawn, when it isn't its first's. */
	sized(n: number, w: number, h: number): void {
		const [ow, oh] = this.sizes[n - 1] ?? [0, 0];
		if (Math.abs(ow - w) < 0.5 && Math.abs(oh - h) < 0.5) return;
		const next = this.sizes.slice();
		next[n - 1] = [w, h];
		this.sizes = next;
	}

	/** The zoom that fits the page being read to the view's width (no more than 125% for
	    Automatic), or whole into it. */
	fitted(fit: Exclude<Fit, null>): number {
		const [w, h] = this.sizes[this.page - 1] ?? [612, 792];
		const across = (this.view.width - 2 * GAP) / (w * PDF_TO_CSS);
		const down = (this.view.height - 2 * GAP) / (h * PDF_TO_CSS);
		const zoom = fit === 'width' ? across : fit === 'page' ? Math.min(across, down) : Math.min(across, MAX_AUTO);
		return Math.min(Math.max(zoom, MIN_ZOOM), MAX_ZOOM);
	}

	// ── Moving and zooming the view ──────────────────────────────────────────

	/** Shows page `n` at the top of the view; before the pages are drawn, once they are. */
	goToPage(n: number): void {
		const page = Math.min(Math.max(Math.round(n), 1), this.sizes.length || 1);
		if (!this.scroller || !this.sizes.length) return void (this.#start = page);
		this.scroller.scrollTop = this.offsets[page - 1] - GAP;
		this.top = this.scroller.scrollTop;
	}

	/** A place's distance down the pages, in CSS pixels at the zoom. */
	yOf(p: Place): number {
		const height = this.sizes[p.page - 1]?.[1] ?? 0;
		return (this.offsets[p.page - 1] ?? 0) + (p.top === null ? 0 : Math.max(0, height - p.top) * PDF_TO_CSS * this.zoom);
	}

	/** Scrolls a place (a bookmark's, an internal link's) to the top of the view. */
	goToPlace(p: Place): void {
		const s = this.scroller;
		if (!s) return;
		s.scrollTop = Math.max(0, this.yOf(p) - (p.top === null ? GAP : 0));
		this.top = s.scrollTop;
	}

	/** What to find once the pages are drawn. */
	findOnStart(q: string): void {
		this.#again = q;
	}

	/** Once the pages are drawn: the page it opened at, and what was being found found again. */
	started(): void {
		if (this.#start > 1) this.goToPage(this.#start);
		this.#start = 1;
		const q = this.#again;
		this.#again = '';
		if (q.trim()) void this.find(q);
	}

	/** Zooms to `zoom`, keeping the page being read where it was in the view. */
	async zoomTo(zoom: number, fit: Fit = null): Promise<void> {
		const el = this.scroller;
		if (!el) return;
		const page = this.page;
		const into = (el.scrollTop - this.offsets[page - 1]) / (this.offsets[page] - this.offsets[page - 1]);
		this.fit = fit;
		this.zoom = zoom;
		await tick();
		el.scrollTop = this.offsets[page - 1] + into * (this.offsets[page] - this.offsets[page - 1]);
	}

	fitTo(fit: Exclude<Fit, null>): void {
		void this.zoomTo(this.fitted(fit), fit);
	}

	/** The next zoom step in or out from the zoom. */
	stepped(by: 1 | -1): number {
		const z = this.zoom;
		const next = by > 0 ? ZOOMS.find((s) => s > z + 0.001) : ZOOMS.findLast((s) => s < z - 0.001);
		return next ?? (by > 0 ? Math.min(z * 1.25, MAX_ZOOM) : Math.max(z / 1.25, MIN_ZOOM));
	}

	/** Finds `q` in every page, in order, showing what's found as it goes, and moves to the first
	    on or after the page being read. A new search stops the last. */
	async find(q: string): Promise<void> {
		const run = ++this.#search;
		const doc = this.doc;
		this.query = q;
		this.hits = [];
		this.current = -1;
		const folded = query(q);
		if (!doc || !folded) return void (this.searching = false);
		this.searching = true;
		const from = this.page;
		let found: Hit[] = [];
		for (let n = 1; n <= doc.numPages; n++) {
			const content = await this.text(n);
			if (run !== this.#search) return;
			const items = content.items.filter((i) => 'str' in i) as Item[];
			for (const m of findIn(items, folded)) found.push({ page: n, ...m });
			if (n % BATCH === 0 || n === doc.numPages) {
				this.hits = found;
				found = found.slice();
				if (this.current < 0 && this.hits.some((h) => h.page >= from)) this.go(this.hits.findIndex((h) => h.page >= from));
			}
		}
		if (this.current < 0 && this.hits.length) this.go(0);
		this.searching = false;
	}

	/** Shows hit `i`, wrapping round at either end. */
	go(i: number): void {
		const count = this.hits.length;
		if (!count) return;
		this.current = ((i % count) + count) % count;
		this.reveal++;
	}
}
