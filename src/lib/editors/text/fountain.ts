/* A screenplay's lines read as the engine reads them (docs/editors/text-editor/fountain.md),
   `documents/fountain.py`, held to it by the cases both test suites read (`fountain-cases.json`,
   `fountain.test.ts`): each line's kind, and what of it is a note or the boneyard. The editor
   reads only a stretch around what's in view (`fountain-source.ts`), from an empty line to an
   empty line, since nothing but the boneyard reaches past one: the boneyard is found in the
   whole text (`boneyardOf`) and given. Offsets are the text's, so they're the editor's. */

import { emphasis } from './fountain-emphasis.ts';

export type Kind =
	| 'scene_heading' | 'action' | 'character' | 'dialogue' | 'parenthetical' | 'lyrics'
	| 'transition' | 'centred' | 'section' | 'synopsis' | 'page_break'
	| 'title_page' | 'blank' | 'boneyard' | 'note';

/** Where something is hidden in a line: its start and end, and whether it's the boneyard. */
export type Hidden = [number, number, 'boneyard' | 'note'];

export interface LineRead {
	kind: Kind;
	hidden: Hidden[];
	/** The line with what's hidden taken out, as the engine reads it, and where each of its
	    characters is in the line. */
	seen: string;
	at: number[];
}

export { emphasis };

const TITLE_KEY = /^([^\s:][^:]*):[ \t]*(.*)$/;
const TITLE_MORE = /^(?: {3,}|\t)/;
const KNOWN_KEYS = new Set([
	'title', 'credit', 'author', 'authors', 'source', 'draft date', 'date', 'contact',
	'contact info', 'copyright', 'notes', 'revision', 'watermark', 'font'
]);
const SCENE = /^(?:int\.?\/ext|i\/e|int|ext|est)[. ]/i;
const PAGE_BREAK = /^={3,}$/;
const LETTER = /\p{L}/u;
/** A scene number at a heading's end, between `#`s. */
export const SCENE_NUMBER = /\s*#([A-Za-z0-9.-]+)#$/;

/** Each scene's number when scenes are numbered
    (docs/editors/text-editor/fountain.md#scene-numbers), from the numbers written on their headings
    ("" for none): one written is kept, and one that isn't is the next after the last, counting on
    from a written one's leading digits (after 1A comes 2), as the engine numbers them
    (`fountain.py`'s `scene_numbers`). */
export function sceneNumbers(written: readonly string[]): string[] {
	let count = 0;
	return written.map((n) => {
		if (!n) return String(++count);
		const digits = /^\d+/.exec(n);
		if (digits) count = Number(digits[0]);
		return n;
	});
}

/** The boneyard's places in a text: each `/*` to the `*\/` after it; an unclosed one isn't, nor
    is any after it. */
export function boneyardOf(text: string): [number, number][] {
	const out: [number, number][] = [];
	let at = 0;
	for (let start = text.indexOf('/*'); start >= 0; start = text.indexOf('/*', at)) {
		const end = text.indexOf('*/', start + 2);
		if (end < 0) break;
		out.push([start, end + 2]);
		at = end + 2;
	}
	return out;
}

/** Each `[[` with a `]]` after it before an empty line outside the boneyard, read as the engine
    reads them, so a text of `[[`s never closed is read once. `masked` has the boneyard's
    characters as NUL. */
function notesOf(masked: string, empty: (at: number) => boolean): [number, number][] {
	const out: [number, number][] = [];
	let close = -1;
	let para = -1;
	let start = masked.indexOf('[[');
	while (start >= 0) {
		if (close < start + 2) {
			close = masked.indexOf(']]', start + 2);
			if (close < 0) break;
		}
		if (para < start + 2) {
			para = masked.indexOf('\n\n', start + 2);
			while (para >= 0 && !empty(para + 1)) para = masked.indexOf('\n\n', para + 1);
			if (para < 0) para = masked.length;
		}
		if (close < para) {
			out.push([start, close + 2]);
			start = masked.indexOf('[[', close + 2);
		} else start = masked.indexOf('[[', start + 1);
	}
	return out;
}

const isBlank = (line: string) => line.trim() === '' && line !== '  ';

/** Each line of `text` read. `top`: it starts the script, so it may open on a title page;
    `boneyard`: its places in `text`, found in it when not given. */
export function read(text: string, top = true, boneyard?: [number, number][]): LineRead[] {
	const bones = boneyard ?? boneyardOf(text);
	let masked = text;
	if (bones.length) {
		const parts: string[] = [];
		let at = 0;
		for (const [a, b] of bones) {
			parts.push(text.slice(at, a), text.slice(a, b).replace(/[^\n]/g, '\0'));
			at = b;
		}
		masked = parts.join('') + text.slice(at);
	}
	const covered = (at: number) => bones.some(([a, b]) => a < at && at < b);
	const notes = notesOf(masked, (at) => !covered(at));
	// Each line's place, then what's hidden in it.
	const lines: LineRead[] = [];
	const starts: number[] = [];
	for (let at = 0; ; ) {
		starts.push(at);
		const end = text.indexOf('\n', at);
		const line = (end < 0 ? text.slice(at) : text.slice(at, end)).replace(/\r$/, '');
		lines.push({ kind: 'blank', hidden: [], seen: line, at: [] });
		if (end < 0) break;
		at = end + 1;
	}
	const lengths = starts.map((s, j) => (j + 1 < starts.length ? starts[j + 1] - 1 : text.length) - s);
	/** Each range's part of each line it touches, an empty line inside it too. */
	const hide = (ranges: [number, number][], kind: 'boneyard' | 'note') => {
		let k = 0;
		for (const [a, b] of ranges) {
			while (k + 1 < starts.length && starts[k + 1] <= a) k++;
			for (let j = k; j < starts.length && starts[j] < b; j++) {
				const from = Math.max(a, starts[j]) - starts[j];
				const to = Math.min(b, starts[j] + lengths[j]) - starts[j];
				lines[j].hidden.push([Math.min(from, lines[j].seen.length), Math.min(to, lines[j].seen.length), kind]);
			}
		}
	};
	hide(bones, 'boneyard');
	hide(notes, 'note');
	// Rows: the lines left once what's hidden is taken out, one left with nothing dropped.
	const rows: number[] = [];
	lines.forEach((l, i) => {
		const raw = l.seen;
		l.hidden.sort((x, y) => x[0] - y[0]);
		let seen = '';
		const at: number[] = [];
		let k = 0;
		for (const [a, b] of l.hidden) {
			for (; k < a; k++) {
				seen += raw[k];
				at.push(k);
			}
			k = Math.max(k, b);
		}
		for (; k < raw.length; k++) {
			seen += raw[k];
			at.push(k);
		}
		l.seen = seen;
		l.at = at;
		if (l.hidden.length && seen.trim() === '') l.kind = l.hidden.some((h) => h[2] === 'boneyard') ? 'boneyard' : 'note';
		else rows.push(i);
	});
	const start = top ? titlePage(rows, lines) : 0;
	body(rows.slice(start), lines);
	return lines;
}

function titlePage(rows: number[], lines: LineRead[]): number {
	if (!rows.length || rows[0] !== 0) return 0;
	const first = TITLE_KEY.exec(lines[0].seen);
	if (!first) return 0;
	const key = first[1].trim();
	if (!KNOWN_KEYS.has(key.toLowerCase()) && key === key.toUpperCase() && !first[2].trim()) return 0;
	let n = 0;
	for (const i of rows) {
		if (isBlank(lines[i].seen)) break;
		n++;
		lines[i].kind = 'title_page';
	}
	return n;
}

/** A line in capitals with a letter, before any bracket: a character's name. */
function named(s: string): boolean {
	const name = s.split('(')[0].trim();
	return name !== '' && name === name.toUpperCase() && LETTER.test(name);
}

function speaker(s: string, before: boolean, after: boolean): boolean {
	const forced = s.startsWith('@');
	if (!forced && (!before || after)) return false;
	let line = forced ? s.slice(1) : s;
	if (line.trimEnd().endsWith('^')) line = line.trimEnd().slice(0, -1);
	return forced ? line.split('(')[0].trim() !== '' : named(line);
}

function body(rows: number[], lines: LineRead[]): void {
	let talking = false;
	rows.forEach((i, j) => {
		const raw = lines[i].seen;
		if (isBlank(raw)) {
			talking = false;
			return;
		}
		const s = raw.trim();
		const before = j === 0 || isBlank(lines[rows[j - 1]].seen);
		const after = j === rows.length - 1 || isBlank(lines[rows[j + 1]].seen);
		let kind: Kind;
		if (s.startsWith('~')) kind = 'lyrics';
		else if (talking) kind = s.startsWith('(') && s.endsWith(')') ? 'parenthetical' : 'dialogue';
		else if (PAGE_BREAK.test(s)) kind = 'page_break';
		else if (s.startsWith('#')) kind = 'section';
		else if (s.startsWith('=')) kind = 'synopsis';
		else if (s.startsWith('>') && s.endsWith('<') && s.length > 1) kind = 'centred';
		else if (s.startsWith('>')) kind = 'transition';
		else if (s.startsWith('!')) kind = 'action';
		else if (s.startsWith('.') && !s.startsWith('..')) kind = 'scene_heading';
		else if (before && SCENE.test(s)) kind = 'scene_heading';
		else if (before && after && s === s.toUpperCase() && raw.endsWith('TO:')) kind = 'transition';
		else kind = speaker(s, before, after) ? 'character' : 'action';
		if (kind === 'character') talking = true;
		lines[i].kind = kind;
	});
}

/** The stretch of lines to read for lines `first` to `last` (0-based, both in) to be read as
    the whole text reads them: back to an empty line outside the boneyard, or the text's start,
    and on to the next. `line(n)` is a line's text, `buried(n)` whether it's in the boneyard. */
export function stretch(line: (n: number) => string, count: number, first: number, last: number, buried: (n: number) => boolean): [number, number] {
	const parts = (n: number) => line(n) === '' && !buried(n);
	let a = first;
	while (a > 0 && !parts(a)) a--;
	let b = Math.min(last, count - 1);
	while (b < count - 1 && !parts(b)) b++;
	return [a, b];
}
