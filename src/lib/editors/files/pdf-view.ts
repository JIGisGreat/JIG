/** PDFs: pdf.js, loaded with the first one a Document Viewer shows
    (docs/editors/document-viewer.md#pdfs), and the engine's small pictures of a PDF's pages, for
    the File Browser's thumbnails and sidebar (docs/editors/file-browser/previews.md#pdfs). */

import type { PDFDocumentLoadingTask } from 'pdfjs-dist';
import { api } from '#lib/graph/workflow.svelte.ts';
import { q, rawUrl, type FileEntry } from './files.svelte.ts';

export const isPdf = (e: Pick<FileEntry, 'kind' | 'extension' | 'mime'>) =>
	e.kind === 'file' && (e.extension.toLowerCase() === 'pdf' || e.mime === 'application/pdf');

/** A page drawn by the engine, `size` pixels on its longer side; the file's time and size in
    the address, so the copy the browser keeps for good is the file's as it is. */
export const pdfPageUrl = (e: Pick<FileEntry, 'path' | 'modified' | 'size'>, size: number, page = 1) =>
	`/api/files/pdf/page?${q({ path: e.path, page: String(page), size: String(size), v: `${e.modified} ${e.size ?? ''}` })}`;

/** What a PDF is, as PDF Info reads it: its pages and the first's size in points, its title and
    author, and whether it's encrypted. */
export interface PdfInfo {
	pages:     number;
	width:     number;
	height:    number;
	title:     string;
	author:    string;
	encrypted: boolean;
}

export const pdfInfo = (path: string): Promise<PdfInfo> => api(`/api/files/pdf?${q({ path })}`);

let lib: Promise<typeof import('pdfjs-dist')> | null = null;

/** pdf.js, with its worker: loaded once, the first time a PDF is shown. */
function pdfjs() {
	lib ??= Promise.all([import('pdfjs-dist'), import('pdfjs-dist/build/pdf.worker.min.mjs?url')]).then(([m, worker]) => {
		m.GlobalWorkerOptions.workerSrc = worker.default;
		return m;
	});
	return lib;
}

/** A PDF's file opened by pdf.js, read in pieces as pages are shown. What some PDFs need besides
    (character maps, the standard fonts, image decoders) is at /pdfjs/ (`vite.config.ts`). */
export async function openPdf(path: string): Promise<{ task: PDFDocumentLoadingTask; lib: typeof import('pdfjs-dist') }> {
	const m = await pdfjs();
	const task = m.getDocument({
		url: rawUrl(path),
		cMapUrl: '/pdfjs/cmaps/',
		standardFontDataUrl: '/pdfjs/standard_fonts/',
		wasmUrl: '/pdfjs/wasm/',
		iccUrl: '/pdfjs/iccs/',
		// A PDF's XFA form isn't drawn, and its scripts never run: nothing here runs them.
		enableXfa: false
	});
	return { task, lib: m };
}
