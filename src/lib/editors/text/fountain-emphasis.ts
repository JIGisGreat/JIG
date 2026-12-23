/* A Fountain line's emphasis (docs/editors/text-editor/fountain.md), read as the engine's
   `documents/fountain_emphasis.py` reads it: `*italic*`, `**bold**`, `***both***` and
   `_underline_`, nested, a mark opening before text and closing after it, never across lines;
   `\` escapes a mark, and an underscore inside a word is text. Besides the runs of text and
   their styles that the engine gives, where each styled run and each mark is in the line, for
   highlighting. Where each mark could close is found once, so a line of marks that never close
   is read in one pass. */

/** A run of text and its styles: '' or some of 'b', 'i' and 'u', in that order. */
export type Span = [string, string];

export interface Emphasis {
	spans: Span[];
	/** Each styled run's start, end and styles, in the line. */
	styled: [number, number, string][];
	/** Each mark's start and end, the `\` of an escape too. */
	marks: [number, number][];
}

const STYLES: Record<string, string> = { '*1': 'i', '*2': 'b', '*3': 'bi', '_1': 'u' };
const SPACE = /\s/;
const WORD = /[\p{L}\p{N}]/u;

interface Marks {
	runs: Map<number, number>;
	escaped: Set<number>;
	closing: Map<string, number[]>;
}

export function emphasis(s: string): Emphasis {
	const m = marks(s);
	const styles: string[] = new Array(s.length).fill('');
	const marked: boolean[] = new Array(s.length).fill(false);
	read(s, 0, s.length, '', m, styles, marked);
	const spans: Span[] = [];
	const styled: [number, number, string][] = [];
	const found: [number, number][] = [];
	for (let i = 0; i < s.length; i++) {
		if (marked[i]) {
			const last = found.at(-1);
			if (last && last[1] === i) last[1] = i + 1;
			else found.push([i, i + 1]);
			continue;
		}
		const style = styles[i];
		const span = spans.at(-1);
		if (span && span[1] === style) span[0] += s[i];
		else spans.push([s[i], style]);
		if (!style) continue;
		const run = styled.at(-1);
		if (run && run[2] === style && run[1] === i) run[1] = i + 1;
		else styled.push([i, i + 1, style]);
	}
	return { spans, styled, marks: found };
}

function marks(s: string): Marks {
	const m: Marks = { runs: new Map(), escaped: new Set(), closing: new Map() };
	let i = 0;
	while (i < s.length) {
		const c = s[i];
		if (c === '\\' && i + 1 < s.length && '*_\\'.includes(s[i + 1])) {
			m.escaped.add(i);
			i += 2;
		} else if (c === '*' || c === '_') {
			let n = 1;
			while (i + n < s.length && s[i + n] === c) n++;
			m.runs.set(i, n);
			const word = c === '_' && i + n < s.length && WORD.test(s[i + n]);
			if (i > 0 && !SPACE.test(s[i - 1]) && !word) {
				const key = c + n;
				const places = m.closing.get(key);
				if (places) places.push(i);
				else m.closing.set(key, [i]);
			}
			i += n;
		} else i++;
	}
	return m;
}

/** `s[lo:hi]` in `style`; nested at most three deep, as a mark already open is text. */
function read(s: string, lo: number, hi: number, style: string, m: Marks, styles: string[], marked: boolean[]): void {
	let i = lo;
	while (i < hi) {
		if (m.escaped.has(i)) {
			marked[i] = true;
			styles[i + 1] = style;
			i += 2;
			continue;
		}
		const n = m.runs.get(i);
		if (n === undefined) {
			styles[i] = style;
			i++;
			continue;
		}
		const c = s[i];
		const adds = STYLES[c + n] ?? '';
		const opens =
			adds !== '' &&
			![...adds].every((x) => style.includes(x)) &&
			i + n < hi &&
			!SPACE.test(s[i + n]) &&
			!(c === '_' && i > 0 && WORD.test(s[i - 1]));
		const close = opens ? next(m.closing.get(c + n) ?? [], i + n, hi) : -1;
		if (close < 0) {
			for (let k = i; k < i + n; k++) styles[k] = style;
			i += n;
			continue;
		}
		for (let k = 0; k < n; k++) marked[i + k] = marked[close + k] = true;
		const inner = [...new Set([...style, ...adds])].sort().join('');
		read(s, i + n, close, inner, m, styles, marked);
		i = close + n;
	}
}

/** The first of `places` from `lo` and before `hi`, or -1. */
function next(places: number[], lo: number, hi: number): number {
	let a = 0;
	let b = places.length;
	while (a < b) {
		const mid = (a + b) >> 1;
		if (places[mid] < lo) a = mid + 1;
		else b = mid;
	}
	return a < places.length && places[a] < hi ? places[a] : -1;
}
