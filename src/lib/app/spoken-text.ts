/* What's read aloud of a reply (docs/editors/chat/composer.md#reading-aloud), without the page: its
   Markdown as words said, without the marks, code, pictures or addresses, and those words cut
   into pieces spoken one after another, the first short so the voice starts soon. Tested beside
   it (`npm run test:editor`). */

// A line's end that's already a pause; a heading or a list item without one is given a full stop.
const PAUSED = /[.!?…:;,]$/;

/** Markdown as it's said: a paragraph each, its lines joined, headings and list items ended as
    sentences, links as their text, and code blocks, pictures, addresses, HTML and rules left
    out. */
export function spokenText(markdown: string): string {
	const paragraphs: string[] = [];
	let lines: string[] = [];
	const close = () => {
		if (lines.length) paragraphs.push(lines.join(' '));
		lines = [];
	};
	let fence: string | null = null;
	for (const raw of markdown.replace(/\r\n?/g, '\n').split('\n')) {
		const fenced = /^\s*(`{3,}|~{3,})/.exec(raw);
		if (fence) {
			if (fenced && fenced[1][0] === fence[0] && fenced[1].length >= fence.length) fence = null;
			continue;
		}
		if (fenced) {
			close();
			fence = fenced[1];
			continue;
		}
		let line = raw.trim();
		// A table's line between its heading and its rows, and a rule.
		if (!line || /^\|?[\s:|-]+\|[\s:|-]*$/.test(line) || /^([-*_])(\s*\1){2,}$/.test(line)) {
			close();
			continue;
		}
		let ends = false;
		const heading = /^#{1,6}\s+(.*?)\s*#*$/.exec(line);
		if (heading) (line = heading[1]), (ends = true);
		line = line.replace(/^(>\s*)+/, '');
		const item = /^([-*+]|\d+[.)])\s+(\[[ xX]\]\s+)?(.*)$/.exec(line);
		if (item) (line = item[3]), (ends = true);
		if (line.startsWith('|')) (line = line.replace(/^\||\|$/g, '').split('|').map((c) => c.trim()).filter(Boolean).join(', ')), (ends = true);
		line = inline(line);
		if (!line) continue;
		if (ends) {
			close();
			paragraphs.push(PAUSED.test(line) ? line : `${line}.`);
		} else lines.push(line);
	}
	close();
	return paragraphs.join('\n\n');
}

/** A line's inline Markdown as words: links as their text, code as its text, emphasis and HTML
    gone, pictures and addresses left out. */
function inline(line: string): string {
	return line
		.replace(/!\[[^\]]*\]\([^)]*\)/g, '')
		.replace(/\[([^\]]*)\]\([^)]*\)/g, '$1')
		.replace(/\[([^\]]*)\]\[[^\]]*\]/g, '$1')
		.replace(/<https?:[^>]*>/g, '')
		.replace(/<\/?[a-z][^>]*>/gi, '')
		.replace(/\bhttps?:\/\/\S+/g, '')
		.replace(/`+([^`]*)`+/g, '$1')
		.replace(/(\*\*|__|~~)(.+?)\1/g, '$2')
		.replace(/(^|[^\w*])\*(?!\s)([^*]+?)\*(?!\w)/g, '$1$2')
		.replace(/(^|\W)_(?!\s)([^_]+?)_(?!\w)/g, '$1$2')
		.replace(/\s+/g, ' ')
		.trim();
}

/** Text cut at its sentences' ends into pieces to be spoken in turn: the first at most `first`
    characters (a longer first sentence alone), the rest at most `most`, a paragraph's end always
    ending one. */
export function spokenPieces(text: string, first = 160, most = 600): string[] {
	const pieces: string[] = [];
	for (const paragraph of text.split(/\n{2,}/)) {
		let piece = '';
		for (const sentence of paragraph.split(/(?<=[.!?…])\s+/)) {
			const s = sentence.trim();
			if (!s) continue;
			const room = pieces.length ? most : first;
			if (piece && piece.length + 1 + s.length > room) pieces.push(piece), (piece = '');
			piece = piece ? `${piece} ${s}` : s;
		}
		if (piece) pieces.push(piece);
	}
	return pieces;
}
