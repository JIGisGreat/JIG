/* What Tab completes in a Fountain script (docs/editors/text-editor/fountain.md#completion): the
   characters' names and the scene headings' parts the script already has, each ranked by how
   often it's used, then by how late it last was, and what's being typed at the cursor. Read as
   the engine reads the script (`fountain.ts`), and kept apart from CodeMirror
   (`fountain-complete.ts`) so it's tested without a page (`fountain-words.test.ts`). */

import { read, SCENE_NUMBER } from './fountain.ts';

/** Each kind's words, most used first, then the one used last. */
export interface ScriptWords {
	names: string[];
	prefixes: string[];
	locations: string[];
	times: string[];
}

/** What a heading starts with, offered as written in the script and these besides. */
export const PREFIXES = ['INT.', 'EXT.', 'INT./EXT.', 'I/E.'];
/** The times of day offered besides the script's. */
export const TIMES = ['DAY', 'NIGHT', 'CONTINUOUS', 'LATER', 'MORNING', 'EVENING', 'MOMENTS LATER'];

const PREFIX = /^(int\.?\/ext|i\/e|int|ext|est)\.?(?=\s)/i;

/** A heading's prefix, as INT., EXT., INT./EXT., I/E. or EST., and the rest. */
function splitHeading(heading: string): { prefix: string; rest: string } {
	const m = PREFIX.exec(heading);
	if (!m) return { prefix: '', rest: heading };
	return { prefix: `${m[1].toUpperCase()}.`, rest: heading.slice(m[0].length).trim() };
}

/** A heading's location and time: the time after its last " - ", the location before. */
function placeAndTime(rest: string): { location: string; time: string } {
	const dash = rest.lastIndexOf(' - ');
	if (dash < 0) return { location: rest.trim(), time: '' };
	return { location: rest.slice(0, dash).trim(), time: rest.slice(dash + 3).trim() };
}

/** A character's name in a cue: without `@`, `^` or an extension in brackets. */
export function nameOf(cue: string): string {
	let s = cue.trim();
	if (s.startsWith('@')) s = s.slice(1);
	if (s.endsWith('^')) s = s.slice(0, -1);
	const bracket = s.indexOf('(');
	return (bracket >= 0 ? s.slice(0, bracket) : s).trim();
}

class Tally {
	#seen = new Map<string, { count: number; last: number }>();
	add(word: string, at: number): void {
		if (!word) return;
		const s = this.#seen.get(word);
		if (s) {
			s.count++;
			s.last = at;
		} else this.#seen.set(word, { count: 1, last: at });
	}
	ranked(): string[] {
		return [...this.#seen].sort((a, b) => b[1].count - a[1].count || b[1].last - a[1].last).map(([w]) => w);
	}
}

/** The words of `text`, a script. */
export function scriptWords(text: string): ScriptWords {
	const names = new Tally();
	const prefixes = new Tally();
	const locations = new Tally();
	const times = new Tally();
	read(text).forEach((l, i) => {
		if (l.kind === 'character') names.add(nameOf(l.seen), i);
		else if (l.kind === 'scene_heading') {
			let heading = l.seen.trim();
			if (heading.startsWith('.')) heading = heading.slice(1);
			const { prefix, rest } = splitHeading(heading.replace(SCENE_NUMBER, '').trim());
			const { location, time } = placeAndTime(rest);
			prefixes.add(prefix, i);
			locations.add(location, i);
			times.add(time, i);
		}
	});
	const plus = (found: string[], more: string[]) => [...found, ...more.filter((m) => !found.includes(m))];
	return { names: names.ranked(), prefixes: plus(prefixes.ranked(), PREFIXES), locations: locations.ranked(), times: plus(times.ranked(), TIMES) };
}

/** What's offered at the cursor: from where in the line (`from`, from its start) the words
    replace what's typed, and which. */
export interface Offer {
	from: number;
	words: string[];
	/** What's put after the word taken: a space after a heading's prefix. */
	then?: string;
}

const LOWER = /\p{Ll}/u;
const LETTER = /\p{L}/u;

/** What to offer on a line whose text before the cursor is `before`, after it `after`, and
    whether the line before it is blank (or there's none): a character's name on a cue, an
    uppercase line after a blank one (or one forced with `@`); a heading's part on a line
    starting INT, EXT, I/E or `.`. Null for nothing. Only words that start with what's typed,
    in any case, and aren't it already. */
export function offerAt(words: ScriptWords, before: string, after: string, blankBefore: boolean): Offer | null {
	if (after.trim()) return null;
	const pick = (from: number, list: string[], then?: string): Offer | null => {
		const typed = before.slice(from).toLowerCase();
		const found = list.filter((w) => w.toLowerCase().startsWith(typed) && w.toLowerCase() !== typed);
		if (!found.length) return null;
		return then ? { from, words: found, then } : { from, words: found };
	};
	// A heading's prefix, then its location, then after " - " its time; a word that only
	// starts like a prefix (INTERN) may be a character's name.
	const prefixed = /^(int\.?\/ext|i\/e|int|ext|est)\.?\s+/i.exec(before);
	const forced = /^\.(?!\.)/.test(before);
	if (prefixed || forced) {
		const from = forced ? 1 : prefixed![0].length;
		const dash = before.lastIndexOf(' - ');
		if (dash >= from) return pick(dash + 3, words.times);
		if (/\s-\s*$/.test(before)) return null;
		return pick(from, words.locations);
	}
	if (/^(int|ext|est|i\/e)/i.test(before) && !/\s/.test(before)) {
		const offer = pick(0, words.prefixes, ' ');
		if (offer) return offer;
	}
	if (!blankBefore) return null;
	if (before.startsWith('@')) return before.includes('(') ? null : pick(1, words.names);
	if (!LETTER.test(before) || LOWER.test(before) || before.includes('(')) return null;
	return pick(0, words.names);
}
