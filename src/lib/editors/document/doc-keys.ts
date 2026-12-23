/** A document's keys, the same in a Document Viewer and its Full Screen
    (docs/editors/document-viewer.md): Find, zoom, the next and last hit, and the first and last
    page, or the start and end of a Word or LibreOffice document. The arrows and Page Down scroll
    as the browser scrolls them. */

import { HtmlViewer } from './html-viewer.svelte.ts';
import type { PdfViewer } from './pdf-viewer.svelte.ts';

export const typing = (e: KeyboardEvent) => !!(e.target as HTMLElement | null)?.closest?.('input, textarea, [contenteditable]');

/** Whether what's in the Find field has been searched for, and found: Enter then goes to the
    next found, and otherwise is the field's own, searching for what was just typed. */
const searched = (v: { query: string; hits: readonly unknown[] }, e: KeyboardEvent) =>
	e.target instanceof HTMLInputElement && e.target.value === v.query && v.hits.length > 0;

/** Whether `e` was one of the PDF's keys, done. `f3` takes F3 for the next hit, which elsewhere
    is the command palette's. */
export function pdfKey(v: PdfViewer, e: KeyboardEvent, f3 = false): boolean {
	const ctrl = e.ctrlKey || e.metaKey;
	const key = e.key.toLowerCase();
	const finding = !!v.search?.contains(e.target as Node);
	if (ctrl && !e.altKey && key === 'f') v.search?.querySelector('input')?.select();
	else if (!v.doc) return false;
	else if (ctrl && (key === '=' || key === '+')) void v.zoomTo(v.stepped(1));
	else if (ctrl && key === '-') void v.zoomTo(v.stepped(-1));
	else if (ctrl && key === '0') v.fitTo('auto');
	else if ((f3 && e.key === 'F3') || (e.key === 'Enter' && finding && searched(v, e))) v.go(v.current + (e.shiftKey ? -1 : 1));
	else if (!typing(e) && !ctrl && e.key === 'Home') v.goToPage(1);
	else if (!typing(e) && !ctrl && e.key === 'End') v.goToPage(v.sizes.length);
	else return false;
	e.preventDefault();
	e.stopPropagation();
	return true;
}

/** Whether `e` was one of a Word or LibreOffice document's keys, done. */
export function htmlKey(v: HtmlViewer, e: KeyboardEvent, f3 = false): boolean {
	const ctrl = e.ctrlKey || e.metaKey;
	const key = e.key.toLowerCase();
	const finding = !!v.search?.contains(e.target as Node);
	if (ctrl && !e.altKey && key === 'f') v.search?.querySelector('input')?.select();
	else if (!v.doc) return false;
	else if (ctrl && (key === '=' || key === '+')) v.zoomTo(v.stepped(1));
	else if (ctrl && key === '-') v.zoomTo(v.stepped(-1));
	else if (ctrl && key === '0') v.zoomTo(1);
	else if ((f3 && e.key === 'F3') || (e.key === 'Enter' && finding && searched(v, e))) v.go(v.current + (e.shiftKey ? -1 : 1));
	else if (!typing(e) && !ctrl && e.key === 'Home') v.goTo(0);
	else if (!typing(e) && !ctrl && e.key === 'End') v.goTo(1);
	else return false;
	e.preventDefault();
	e.stopPropagation();
	return true;
}

/** Whether `e` was one of the document's keys, done, whichever it is. */
export const docKey = (v: PdfViewer | HtmlViewer, e: KeyboardEvent, f3 = false): boolean =>
	v instanceof HtmlViewer ? htmlKey(v, e, f3) : pdfKey(v, e, f3);
