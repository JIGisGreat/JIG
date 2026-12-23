/** Finding words in a PDF's pages (docs/editors/document-viewer.md#pdfs): a page's text is the
    strings pdf.js reads from it, one an item, which its text layer draws one a span, so a match
    is a place in those strings, from an item and offset to another, and is marked in the spans
    it covers. A Word or LibreOffice document's text nodes are items too
    (`html-viewer.svelte.ts`). Case is ignored and any run of spaces matches any other, line ends
    included. */

/** A place in a page's items: which item, and how far into its string. */
export type Place = [item: number, offset: number];

/** A match on a page: where it starts, and where it ends (that character not included). */
export interface Match {
	start: Place;
	end:   Place;
}

/** A match in the PDF: its page, from 1, and where on it. */
export interface Hit extends Match {
	page: number;
}

/** A page's text item as pdf.js reads it: its string, and whether a line ends after it. */
export interface Item {
	str:     string;
	hasEOL?: boolean;
}

const SPACE = /\s/;

/** One character as searched: lower case when that keeps it one character, so each still maps
    to its place. */
const fold = (c: string) => {
	const lower = c.toLowerCase();
	return lower.length === 1 ? lower : c;
};

/** What's searched for, folded, its spaces one each and none at the ends. */
export const query = (q: string) => [...q.trim().replace(/\s+/g, ' ')].map(fold).join('');

/** Every match of `q` (as `query` gives it) in a page's items, in order, none overlapping. */
export function findIn(items: Item[], q: string): Match[] {
	if (!q) return [];
	// Each character, and its place, kept in typed arrays and made a string at the end: a place a
	// pair each, and a string built a character at a time, made a long document's search seconds.
	// A character folds to one code unit (`fold`), so each keeps its place.
	let size = 0;
	for (const it of items) size += it.str.length + 1;
	const item = new Int32Array(size), offset = new Int32Array(size), codes = new Uint16Array(size);
	let n = 0, space = false;
	const add = (code: number, i: number, o: number) => {
		codes[n] = code;
		item[n] = i;
		offset[n++] = o;
	};
	items.forEach((it, i) => {
		const str = it.str;
		for (let o = 0; o < str.length; o++) {
			const code = str.charCodeAt(o);
			// Printable ASCII, most of any text, without a regular expression or toLowerCase.
			if (code > 32 && code < 127) {
				space = false;
				add(code >= 65 && code <= 90 ? code + 32 : code, i, o);
			} else if (SPACE.test(str[o])) {
				if (!space) add(32, i, o);
				space = true;
			} else {
				space = false;
				add(fold(str[o]).charCodeAt(0), i, o);
			}
		}
		// A line's end is a space between its words and the next line's, though no item has one.
		if (it.hasEOL && !space) {
			add(32, i, str.length);
			space = true;
		}
	});
	const parts: string[] = [];
	for (let at = 0; at < n; at += 8192) parts.push(String.fromCharCode(...codes.subarray(at, Math.min(n, at + 8192))));
	const text = parts.join('');
	const found: Match[] = [];
	for (let at = text.indexOf(q); at !== -1; at = text.indexOf(q, at + q.length)) {
		const last = at + q.length - 1;
		found.push({ start: [item[at], offset[at]], end: [item[last], offset[last] + 1] });
	}
	return found;
}

/** A piece of one item's string to mark: from, to, and which of the page's matches it's from. */
export type Piece = [from: number, to: number, match: number];

/** Each item a page's matches cover, with the pieces of it to mark, in order. */
export function pieces(matches: Match[], items: Item[]): Map<number, Piece[]> {
	const out = new Map<number, Piece[]>();
	matches.forEach((m, n) => {
		for (let i = m.start[0]; i <= m.end[0]; i++) {
			const from = i === m.start[0] ? m.start[1] : 0;
			const to = Math.min(i === m.end[0] ? m.end[1] : Infinity, items[i]?.str.length ?? 0);
			if (to <= from) continue;
			const list = out.get(i) ?? [];
			list.push([from, to, n]);
			out.set(i, list);
		}
	});
	return out;
}
