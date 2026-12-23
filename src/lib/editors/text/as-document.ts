/** Save as Document (docs/editors/text-editor/files.md#save-as-document): a Markdown written as a
    DOCX or ODT by Convert Document. One made from a document by Edit as Markdown names it in its
    front matter and is written back with it as Template, so its styles, page, headers and footers
    stay, over it or as a copy; any other is written where the file dialog says, in a template's
    styles or JIG's own, and can be linked to what's written the same way. */

import { report } from '#lib/app/engine.svelte.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { api } from '#lib/graph/workflow.svelte.ts';
import { baseName, failed, fileInfo, parent } from '../files/files.svelte.ts';
import { extOf, namingDocument, relativeTo, WRITTEN } from './document-front.ts';
import type { Text } from './texts.svelte.ts';

/** Whether Save as Document is offered for a text: a Markdown file, or one naming a document. */
export const canSaveAsDocument = (text: Text | null | undefined, named: string | null) =>
	!!text?.path && (!!named || /\.(md|markdown)$/i.test(text.path));

/** What Save as Document asks about: the Markdown, the document it names (null for none), and
    whether that's still there (one that isn't is written in JIG's own styles). */
export interface Writing {
	text: Text;
	markdown: string;
	document: string | null;
	exists: boolean;
}

/** What to ask about for `text`, saved first, or null when it couldn't be. */
export async function writingFor(text: Text, document: string | null): Promise<Writing | null> {
	if (!text.path || (text.dirty && !(await text.save()))) return null;
	if (!document) return { text, markdown: text.path, document: null, exists: false };
	try {
		const info = await fileInfo(document);
		return { text, markdown: text.path, document: info.exists ? info.path : document, exists: info.exists };
	} catch (e) {
		failed(e, (error) => rpt("Couldn't save {name}: {error}", { name: baseName(document), error }));
		return null;
	}
}

/** The Markdown written to `to`, in `template`'s styles (none: JIG's), replacing what's there;
    with `link`, the text names it from then on, saved. */
export async function writeDocument(w: Writing, to: string, template: string, link: boolean): Promise<void> {
	const made = await api<{ path: string }>('/api/documents/convert', {
		method: 'POST',
		body: JSON.stringify({ path: w.markdown, to: WRITTEN.includes(extOf(to)) ? extOf(to) : 'docx', folder: parent(to) ?? '', name: baseName(to), template, replace: true })
	});
	report('info', rpt('Saved {name} from {markdown}.', { name: baseName(made.path), markdown: baseName(w.markdown) }), {}, 3000);
	const text = w.text;
	if (!link || text.path !== w.markdown) return;
	text.content = namingDocument(text.content, relativeTo(parent(w.markdown) ?? '', made.path));
	await text.save();
}
