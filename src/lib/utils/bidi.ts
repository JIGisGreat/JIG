/* Bidirectional controls shown, not obeyed (docs/ai/tools/approving.md): text a
   model, a file or a web page wrote can carry them to make `invoice<U+202E>gnp.exe` read as
   `invoice…exe.png`, on an approval's arguments or in a chat. Each one is drawn as the Text
   Editor's CodeMirror marks a control character, a mark in the error colour naming its code, in
   its place, so the text reads in the order it's stored. */

/** The controls that reorder text: the Arabic letter mark, the left-to-right and right-to-left
 *  marks, the embeddings and overrides, and the isolates. */
export const BIDI = /[\u061C\u200E\u200F\u202A-\u202E\u2066-\u2069]/;
const ALL = new RegExp(BIDI.source, 'g');

/** A control's code as Unicode writes it: `U+202E`. */
export const codeOf = (c: string): string => `U+${c.codePointAt(0)!.toString(16).toUpperCase().padStart(4, '0')}`;

/** Text in pieces: plain runs, and each control as its code. */
export type BidiPart = string | { code: string };

export function bidiParts(text: string): BidiPart[] {
	if (!BIDI.test(text)) return [text];
	const parts: BidiPart[] = [];
	let at = 0;
	for (const m of text.matchAll(ALL)) {
		if (m.index > at) parts.push(text.slice(at, m.index));
		parts.push({ code: codeOf(m[0]) });
		at = m.index + m[0].length;
	}
	if (at < text.length) parts.push(text.slice(at));
	return parts;
}

/** HTML with each control in its text (never inside a tag) drawn as a mark, `label` naming it
 *  for the tooltip and assistive technology; the HTML as it was when it has none. */
export function markBidiHtml(html: string, label: (code: string) => string): string {
	if (!BIDI.test(html)) return html;
	return html.split(/(<[^>]*>)/).map((piece) => piece.startsWith('<') ? piece : piece.replace(ALL, (c) => {
		const name = label(codeOf(c)).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');
		return `<span class="bidi-mark" role="img" aria-label="${name}" data-tooltip="${name}">•</span>`;
	})).join('');
}
