/** Edit as Markdown (docs/editors/document-viewer.md#edit-as-markdown): a DOCX or ODT converted
    beside itself by Convert Document and opened in the Text Editor, once what Markdown leaves
    out of it, read from it by the engine, has been said; a Markdown already there opened as it
    is. */

import { report } from '#lib/app/engine.svelte.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { api } from '#lib/graph/workflow.svelte.ts';
import { baseName, fileInfo, join, openInTextEditor, parent, q } from '../files/files.svelte.ts';

/** What Save as Document writes back, and so what's edited as Markdown. */
const EDITED = ['docx', 'odt'];

export interface LeftOut {
	what: 'formatting' | 'comments' | 'changes' | 'notes' | 'boxes';
	count: number;
}

export const canEditAsMarkdown = (path: string | null | undefined) => !!path && EDITED.includes(path.split('.').pop()?.toLowerCase() ?? '');

/** The Markdown a document is converted to, beside it. */
export function markdownOf(path: string): string {
	const name = baseName(path);
	const dot = name.lastIndexOf('.');
	return join(parent(path) ?? '', `${dot > 0 ? name.slice(0, dot) : name}.md`);
}

/** Starts editing `path` as Markdown: what Markdown leaves out of it, for the caller to ask
    about, or none, the Markdown opened already (made, or found there). */
export async function startEditing(path: string): Promise<LeftOut[] | null> {
	const markdown = markdownOf(path);
	if ((await fileInfo(markdown)).exists) {
		await openInTextEditor(markdown);
		report('info', rpt('{name} was already there, so it’s opened as it is.', { name: baseName(markdown) }), {}, 4000);
		return null;
	}
	const { left_out } = await api<{ left_out: LeftOut[] }>(`/api/documents/left-out?${q({ path })}`);
	if (left_out.length) return left_out;
	await convertToMarkdown(path);
	return null;
}

/** Converts `path` to Markdown beside it, as Convert Document does, and opens it. Only when
    there's no Markdown (`startEditing`), so its pictures' folder, left by one deleted to start
    again, is written over. */
export async function convertToMarkdown(path: string): Promise<void> {
	const made = await api<{ path: string }>('/api/documents/convert', { method: 'POST', body: JSON.stringify({ path, to: 'markdown', replace: true }) });
	await openInTextEditor(made.path);
}

/** What's left out, in words. */
export function leftOutLabel(l: LeftOut): string {
	const n = l.count;
	switch (l.what) {
		case 'formatting': return t(['Formatting set by hand, in {n} paragraph', 'Formatting set by hand, in {n} paragraphs'], { n });
		case 'comments': return t(['{n} comment', '{n} comments'], { n });
		case 'changes': return t(['{n} tracked change', '{n} tracked changes'], { n });
		case 'notes': return t(['{n} footnote or endnote', '{n} footnotes and endnotes'], { n });
		case 'boxes': return t(['{n} text box', '{n} text boxes'], { n });
	}
}
