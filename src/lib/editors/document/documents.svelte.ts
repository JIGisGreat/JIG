/* Documents for the Document Viewer (docs/editors/document-viewer.md): what it shows, the area's
   state (the file and where it's read), the documents opened this session, opening one in a
   Document Viewer as Preferences › Open Editors says, and Full Screen, one shown over the
   window. A PDF is drawn by pdf.js (`PdfViewer`), a Word or LibreOffice document as the HTML
   the engine writes from it (`HtmlViewer`). */

import { onDataChange } from '#lib/app/engine.svelte.ts';
import { enterBrowserFullScreen, fullArea } from '#lib/app/full-screen.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';
import { opensContent } from '#lib/app/editor-sockets.ts';
import { space as areaSpace, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import type { FileEntry } from '../files/files.svelte.ts';
import { isPdf } from '../files/pdf-view.ts';
import { HtmlViewer } from './html-viewer.svelte.ts';
import { PdfViewer } from './pdf-viewer.svelte.ts';

/** What the Document Viewer shows: PDFs, and Word and LibreOffice documents, RTF and EPUB as
    the engine reads them. */
export const DOCUMENT_TYPES = ['pdf', 'docx', 'odt', 'rtf', 'epub'];

export const isDocument = (e: Pick<FileEntry, 'kind' | 'extension' | 'mime'>): boolean =>
	isPdf(e) || (e.kind === 'file' && DOCUMENT_TYPES.includes(e.extension.toLowerCase()));

const pdfPath = (path: string) => path.toLowerCase().endsWith('.pdf');

/** What a viewer is to show: the file, whether it's a PDF (one can be known by its type alone,
    without `.pdf`), and where it's read. */
export interface Showing {
	path:  string;
	pdf:   boolean;
	place: Place;
	/** A viewer that has already read it, so it isn't read again (Full Screen's, which took as
	    long as the area's for a long one). */
	from?: PdfViewer | HtmlViewer | null;
	/** What was being found, found again once it's shown (it was read again as it changed). */
	query?: string;
}

/** A viewer for a document, opened where it's read: a PDF at a page, another `at` that far
    down, 0 to 1. */
export function viewerFor(s: Showing): PdfViewer | HtmlViewer {
	if (s.pdf) {
		const v = new PdfViewer();
		v.findOnStart(s.query ?? '');
		void v.open(s.path, s.place.page);
		return v;
	}
	const v = new HtmlViewer();
	v.findOnStart(s.query ?? '');
	if (s.from instanceof HtmlViewer && s.from.doc) v.show(s.from, s.place.at);
	else void v.open(s.path, s.place.at);
	return v;
}

/** Where a viewer is read, for the area to keep. */
export const placeOf = (v: PdfViewer | HtmlViewer): Place =>
	v instanceof HtmlViewer ? { page: 1, at: Math.round(v.at * 1000) / 1000 } : { page: v.page, at: 0 };

/** Whether the viewer has its document to show. */
export const ready = (v: PdfViewer | HtmlViewer | null): boolean =>
	!!v?.doc && (v instanceof HtmlViewer || !!v.view.height);

export interface DocSpace extends Record<string, unknown> {
	/** The file shown, the engine's full path. */
	path: string | null;
	/** The page being read, from 1, so a PDF opens there again. */
	page: number;
	/** How far down a Word or LibreOffice document is read, 0 to 1. */
	at: number;
	/** Whether it's a PDF, as the File Browser knew it, by its type too; one kept before this was
	    known by its name. */
	pdf?: boolean;
	/** The toolbar (T), the document's outline, and the sidebar (N), its details. */
	outline?: boolean;
	sidebar?: boolean;
}

/** Whether the area's document is a PDF. */
export const isPdfIn = (s: DocSpace): boolean => s.pdf ?? (!!s.path && pdfPath(s.path));

export function docSpace(area: AreaLeaf): DocSpace {
	return areaSpace<DocSpace>(area, 'document', () => ({ path: null, page: 1, at: 0 }));
}

// ── Opening ──────────────────────────────────────────────────────────────────

/** The documents opened this session, newest first: the header's browser. */
export const opened = $state<{ paths: string[] }>({ paths: [] });

/** Show a document in an area, from its first page; `pdf` when it's known to be one by its type,
    whatever it's named. */
export function showIn(area: AreaLeaf, path: string, pdf = pdfPath(path)): void {
	documentIn(docSpace(area), path, pdf);
}

function documentIn(s: DocSpace, path: string, pdf: boolean): void {
	if (s.path !== path) {
		s.path = path;
		s.page = 1;
		s.at = 0;
	}
	s.pdf = pdf;
	opened.paths = [path, ...opened.paths.filter((p) => p !== path)].slice(0, 20);
}

// What a dashboard's wire gives a Document Viewer
// (docs/editors/dashboard/placements.md#area-widgets).
opensContent('document', 'file', (s, v) => documentIn(s as DocSpace, String(v), pdfPath(String(v))));

/** A document an area shows as the window opens, in the header's browser with those opened. */
export function remember(path: string): void {
	if (!opened.paths.includes(path)) opened.paths = [path, ...opened.paths].slice(0, 20);
}

/** Open a document in a Document Viewer of this workspace, or one opened as Preferences says
    (docs/editors/window/editor-types.md#opening-editors). */
export async function openDocument(path: string, pdf = pdfPath(path)): Promise<void> {
	const target = await editorArea('document');
	if (target) showIn(target, path, pdf);
}

/** How often each document shown has changed since, as the engine announces it (Save as
    Document writing it back, or another program), so a viewer showing it reads it again. */
export const changes = $state<Record<string, number>>({});

/** The documents viewers show, by how many: only their changes are counted. Kept apart from
    `changes`, as a viewer that put its document in there as it read it was set up twice, and
    read a long document twice. */
const shown = new Map<string, number>();

/** Counts `path`'s changes while it's shown; the function returned stops. */
export function showing(path: string): () => void {
	shown.set(path, (shown.get(path) ?? 0) + 1);
	return () => {
		const n = (shown.get(path) ?? 1) - 1;
		if (n) shown.set(path, n);
		else shown.delete(path);
	};
}

onDataChange((c) => {
	// Back from a restart, any file shown may have changed meanwhile.
	const paths = c.what === '*' ? [...shown.keys()] : c.what === 'files' ? (c.paths ?? []) : [];
	for (const p of paths) if (shown.has(p)) changes[p] = (changes[p] ?? 0) + 1;
});

// ── Full Screen ──────────────────────────────────────────────────────────────

export interface Place {
	page: number;
	at:   number;
}

/** The document shown over the window, where it's read, and the viewer it's shown from; `back`
    is given where it's read as it closes, so the area it came from goes on there. */
export const fullScreen = $state<{ path: string | null; pdf: boolean; place: Place; from: PdfViewer | HtmlViewer | null; back: ((place: Place) => void) | null }>({
	path: null,
	pdf: false,
	place: { page: 1, at: 0 },
	from: null,
	back: null
});

export function showFullScreen(path: string, place: Place, from: PdfViewer | HtmlViewer, back: (place: Place) => void): void {
	fullScreen.path = path;
	fullScreen.pdf = from instanceof PdfViewer;
	fullScreen.place = place;
	fullScreen.from = from;
	fullScreen.back = back;
	// As an area shown full screen is, the browser's too, where it's allowed.
	enterBrowserFullScreen();
}

export function closeFullScreen(place: Place): void {
	const back = fullScreen.back;
	fullScreen.path = null;
	fullScreen.from = null;
	fullScreen.back = null;
	if (document.fullscreenElement && !fullArea.id) void document.exitFullscreen().catch(() => undefined);
	back?.(place);
}

/** Takes a viewer back to a place. */
export function goBackTo(v: PdfViewer | HtmlViewer | null, place: Place): void {
	if (v instanceof HtmlViewer) v.goTo(place.at);
	else v?.goToPage(place.page);
}
