/**
 * One search for every list (docs/editors/window/area-header.md#search-and-filter): each word of
  * the query, ignoring case and in any order, is found in one of the fields, closely or fuzzily, as
 * Blender's menu search finds it: a whole word, the start of one, anywhere in one, the starts of
 * several ("ctc", Clear Temporary Chats), a word with a typo, or its letters in order from a
 * word's start ("svtxt", Save Text). `score` says how closely, `ranked` puts the closest first.
 * The engine's `matching.py` is its twin, tested against it. An empty query matches everything.
 */

// How closely a query word is found, best first.
const WHOLE = 100;
const START = 90;
const INSIDE = 70;
const INITIALS = 60;
const TYPO = 50;
const LETTERS = 30;
// A field after the first (a description, tags) counts for less.
const LATER = 0.6;

const WORD = /[\p{L}\p{N}]+/gu;

/** The query's words, as matched. */
export const queryWords = (query: string): string[] => query.toLowerCase().split(/\s+/).filter(Boolean);

/** How closely the query matches the fields, 0 when it doesn't; an empty query scores 1. */
export function score(query: string, ...fields: (string | null | undefined)[]): number {
    const { found, tight } = closeness(query, ...fields);
    return found + tight;
}

/** `score` in its two parts: `found`, how closely the words were found (a whole word, the start
    of one…, averaged over the query's words, a later field's counting for less), and `tight`, up
    to 10 more the shorter the first field is, when every word was found in it. */
export function closeness(query: string, ...fields: (string | null | undefined)[]): { found: number; tight: number } {
    const none = { found: 0, tight: 0 };
    const words = queryWords(query);
    if (!words.length) return { found: 1, tight: 0 };
    const texts = fields.filter((f): f is string => !!f).map((f) => f.toLowerCase());
    if (!texts.length) return none;
    // Split into words only if a fuzzy step needs them: most words are found without.
    const split: (string[] | undefined)[] = [];
    const wordsOf = (i: number) => (split[i] ??= [...texts[i].matchAll(WORD)].map((m) => m[0]));
    let total = 0;
    let first = true;
    for (const w of words) {
        let best = wordScore(w, texts[0], () => wordsOf(0));
        if (!best) first = false;
        for (let i = 1; i < texts.length && best < WHOLE; i++) best = Math.max(best, wordScore(w, texts[i], () => wordsOf(i)) * LATER);
        if (!best) return none;
        total += best;
    }
    // Of those found in the first field alike, the shorter field is the closer: "Text" before
    // "Save Text File".
    const tight = first ? (10 * words.join(' ').length) / Math.max(texts[0].length, 1) : 0;
    return { found: total / words.length, tight };
}

/**
 * Whether the query matches the fields at all, as `score` > 0 would say but cheaper: each word
 * is looked for in every field as it's typed before any field is searched fuzzily.
 */
export function matches(query: string, ...fields: (string | null | undefined)[]): boolean {
    const words = queryWords(query);
    if (!words.length) return true;
    const texts = fields.filter((f): f is string => !!f).map((f) => f.toLowerCase());
    const split: (string[] | undefined)[] = [];
    const wordsOf = (i: number) => (split[i] ??= [...texts[i].matchAll(WORD)].map((m) => m[0]));
    return words.every((w) => texts.some((t) => t.includes(w)) || texts.some((t, i) => fuzzy(w, t, () => wordsOf(i)) > 0));
}

/** The items the query matches, closest first; those as close keep their order. */
export function ranked<T>(items: readonly T[], query: string, fields: (item: T) => (string | null | undefined)[]): T[] {
    if (!queryWords(query).length) return [...items];
    return items
        .map((item, i) => ({ item, i, s: score(query, ...fields(item)) }))
        .filter((r) => r.s > 0)
        .sort((a, b) => b.s - a.s || a.i - b.i)
        .map((r) => r.item);
}

const LETTER = /[\p{L}\p{N}]/u;
const inWord = (c: string | undefined) => c !== undefined && LETTER.test(c);

function wordScore(w: string, text: string, wordsOf: () => string[]): number {
    let found = false;
    let start = false;
    for (let at = text.indexOf(w); at >= 0; at = text.indexOf(w, at + 1)) {
        found = true;
        if (inWord(text[at - 1])) continue;
        if (!inWord(text[at + w.length])) return WHOLE;
        start = true;
    }
    if (start) return START;
    if (found) return INSIDE;
    return fuzzy(w, text, wordsOf);
}

/** How closely a word not found as it's typed is found fuzzily. */
function fuzzy(w: string, text: string, wordsOf: () => string[]): number {
    if (w.length < 2) return 0;
    // A quick no: each letter the text lacks is a typo, and the starts of words and the
    // letters in order want none.
    let missing = 0;
    for (const c of w) if (!text.includes(c)) missing++;
    if (missing > typosAllowed(w)) return 0;
    const words = wordsOf();
    if (!missing && initials(w, words)) return INITIALS;
    const typo = typos(w, words);
    if (typo || missing) return typo;
    return letters(w, text);
}

/** The query word is the starts of several words in order: "ctc", "cltemp". */
function initials(w: string, words: string[]): boolean {
    const from = (qi: number, wi: number, ci: number): boolean => {
        if (qi === w.length) return true;
        const c = w[qi];
        if (ci < words[wi].length && words[wi][ci] === c && from(qi + 1, wi, ci + 1)) return true;
        // The next word or one shortly after, so a long text doesn't match by chance.
        for (let j = wi + 1; j < Math.min(words.length, wi + 4); j++) if (words[j][0] === c && from(qi + 1, j, 1)) return true;
        return false;
    };
    for (let i = 0; i < words.length; i++) if (words[i][0] === w[0] && from(1, i, 1)) return true;
    return false;
}

const typosAllowed = (w: string) => (w.length >= 9 ? 2 : w.length >= 5 ? 1 : 0);

/** A word, or its start, as the query word with a typo or two: one from five letters, two from nine. */
function typos(w: string, words: string[]): number {
    const allowed = typosAllowed(w);
    if (!allowed) return 0;
    let best = allowed + 1;
    for (const x of words) {
        // One typo leaves the first letter, or moves the second there: the rest can't be near.
        if (allowed === 1 && x[0] !== w[0] && x[0] !== w[1] && x[1] !== w[1] && x[1] !== w[0]) continue;
        // The word, or as much of it as was typed, give or take a letter.
        for (const n of [w.length - 1, w.length, w.length + 1]) {
            if (n < w.length - allowed || n > x.length) continue;
            best = Math.min(best, distance(w, x.slice(0, n), allowed));
        }
        if (best === 1) break;
    }
    return best <= allowed ? TYPO - 10 * best : 0;
}

/** Edits from one to the other (Damerau's: a swap of two letters is one), stopping past `most`. */
function distance(a: string, b: string, most: number): number {
    const rows: number[][] = [Array.from({ length: b.length + 1 }, (_, j) => j)];
    for (let i = 1; i <= a.length; i++) {
        const row = [i];
        let low = i;
        for (let j = 1; j <= b.length; j++) {
            const cost = a[i - 1] === b[j - 1] ? 0 : 1;
            let d = Math.min(rows[i - 1][j] + 1, row[j - 1] + 1, rows[i - 1][j - 1] + cost);
            if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d = Math.min(d, rows[i - 2][j - 2] + 1);
            row.push(d);
            if (d < low) low = d;
        }
        if (low > most) return most + 1;
        rows.push(row);
    }
    return rows[a.length][b.length];
}

/** The query word's letters in order from a word's start, close together: "svtxt" in "save text". */
function letters(w: string, text: string): number {
    const most = w.length * 2;
    let best = 0;
    for (let s = text.indexOf(w[0]); s >= 0; s = text.indexOf(w[0], s + 1)) {
        if (inWord(text[s - 1])) continue;
        const end = Math.min(text.length, s + most);
        let at = s;
        let i = 1;
        while (i < w.length) {
            at++;
            while (at < end && text[at] !== w[i]) at++;
            if (at >= end) break;
            i++;
        }
        if (i === w.length) best = Math.max(best, (LETTERS * w.length) / (at - s + 1));
    }
    return best;
}
