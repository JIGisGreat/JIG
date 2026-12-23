/** Edit as Markdown asked from anywhere (docs/editors/document-viewer.md#edit-as-markdown): a
    Document Viewer's menus and header, its browser's right-click, and a File Browser's. What
    Markdown would leave out of a document is asked about in `EditAsMarkdown.svelte`, mounted
    once in the window. */

import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { baseName, failed } from '../files/files.svelte.ts';
import { canEditAsMarkdown, convertToMarkdown, startEditing, type LeftOut } from './as-markdown.ts';

/** A document whose Markdown would leave something out, asked about. */
export const markdownAsk = $state<{ path: string | null; left: LeftOut[] }>({ path: null, left: [] });

const notEdited = (path: string) => (error: string) => rpt("Couldn't edit {name} as Markdown: {error}", { name: baseName(path), error });

/** Edits `path` as Markdown: what it would leave out asked about first, if anything. */
export async function editAsMarkdown(path: string | null | undefined): Promise<void> {
	if (!path || !canEditAsMarkdown(path)) return;
	try {
		const left = await startEditing(path);
		if (left) Object.assign(markdownAsk, { path, left });
	} catch (e) {
		failed(e, notEdited(path));
	}
}

/** The question answered: converted, or not. */
export function answerMarkdown(convert: boolean): void {
	const path = markdownAsk.path;
	Object.assign(markdownAsk, { path: null, left: [] });
	if (convert && path) convertToMarkdown(path).catch((e) => failed(e, notEdited(path)));
}
