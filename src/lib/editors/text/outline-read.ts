/* A text's outline (docs/editors/text-editor/editing.md#outline): a Markdown text's headings,
   nested by level, or a Fountain script's sections and scenes, each with the line it's on (from 0),
   read a line at a time without parsing the whole Markdown, so a text of thousands of headings is
   read in a few milliseconds. Headings in code fences and the front matter aren't headings. */

import type { OutlineEntry } from '#lib/components/outline.ts';
import { read, SCENE_NUMBER, sceneNumbers } from './fountain.ts';

export interface TextHeading extends OutlineEntry {
	/** The line it's on, from 0. */
	line: number;
}

const ATX = /^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$/;
const SETEXT = /^ {0,3}(=+|-+)[ \t]*$/;
const FENCE = /^ {0,3}(`{3,}|~{3,})/;
/** What starts a block that isn't a paragraph, so a `---` under it is a rule, not a heading. */
const NOT_PARAGRAPH = /^(?: {4}|\t| {0,3}(?:[-*+][ \t]|\d{1,9}[.)][ \t]|>|#|\||<|`{3}|~{3}))/;

/** A heading's words as Reading shows them: links as their words, emphasis and code marks gone. */
export function plainHeading(s: string): string {
	return s
		.replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1')
		.replace(/\*\*|__|~~|`/g, '')
		.replace(/(?<![\p{L}\p{N}\\])[*_]|[*_](?![\p{L}\p{N}])/gu, '')
		.replace(/\\([\\`*_{}[\]()#+\-.!|~>])/g, '$1')
		.trim();
}

/** A Markdown text's headings. */
export function markdownOutline(text: string): TextHeading[] {
	const lines = text.split('\n');
	const out: TextHeading[] = [];
	let i = 0;
	// Front matter: `---` on the first line, to the next `---` or `...`.
	if (/^---[ \t]*\r?$/.test(lines[0] ?? '')) {
		const end = lines.findIndex((l, n) => n > 0 && /^(---|\.\.\.)[ \t]*\r?$/.test(l));
		if (end > 0) i = end + 1;
	}
	let fence: string | null = null;
	/** The paragraph being read: its first line, or -1 for none. */
	let para = -1;
	for (; i < lines.length; i++) {
		const line = lines[i].replace(/\r$/, '');
		if (fence) {
			const close = FENCE.exec(line);
			if (close && close[1][0] === fence[0] && close[1].length >= fence.length && !line.slice(line.indexOf(close[1]) + close[1].length).trim()) fence = null;
			continue;
		}
		const open = FENCE.exec(line);
		if (open) {
			fence = open[1];
			para = -1;
			continue;
		}
		if (!line.trim()) {
			para = -1;
			continue;
		}
		const atx = ATX.exec(line);
		if (atx) {
			const label = plainHeading(atx[2] ?? '');
			if (label) out.push({ label, depth: atx[1].length, line: i });
			para = -1;
			continue;
		}
		const setext = para >= 0 ? SETEXT.exec(line) : null;
		if (setext) {
			const label = plainHeading(lines.slice(para, i).map((l) => l.trim()).join(' '));
			if (label) out.push({ label, depth: setext[1][0] === '=' ? 1 : 2, line: para });
			para = -1;
			continue;
		}
		if (para < 0) para = NOT_PARAGRAPH.test(line) ? -1 : i;
	}
	return out;
}

/** A Fountain script's sections, at their depth, and scenes, under the section before them, as
    the engine reads the script. A scene's number is put before its heading, and every scene's
    when they're `numbered` (View's Number Scenes), as Reading numbers them. */
export function fountainOutline(text: string, numbered = false): TextHeading[] {
	const out: TextHeading[] = [];
	const scenes: { at: number; heading: string; number: string }[] = [];
	let section = 0;
	read(text).forEach((l, line) => {
		if (l.kind === 'section') {
			const marks = /^\s*(#+)/.exec(l.seen)?.[1].length ?? 1;
			const label = l.seen.trim().replace(/^#+/, '').trim();
			section = marks;
			if (label) out.push({ label, depth: marks, line });
		} else if (l.kind === 'scene_heading') {
			let heading = l.seen.trim();
			if (heading.startsWith('.')) heading = heading.slice(1);
			const number = SCENE_NUMBER.exec(heading)?.[1];
			heading = heading.replace(SCENE_NUMBER, '').trim();
			if (heading) {
				scenes.push({ at: out.length, heading, number: number ?? '' });
				out.push({ label: number ? `${number} ${heading}` : heading, depth: section + 1, line });
			}
		}
	});
	if (numbered) sceneNumbers(scenes.map((s) => s.number)).forEach((n, i) => (out[scenes[i].at].label = `${n} ${scenes[i].heading}`));
	return out;
}

/** A heading's words for matching it with one drawn: letters and digits, in lower case. */
export const headingKey = (s: string) => s.toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');

/** Each heading's element among those drawn, matched by their words in order, as a drawn page
    can have one the outline hasn't (front matter read as a heading) or lack one; null where
    none matches. */
export function matchDrawn(headings: readonly OutlineEntry[], drawn: readonly string[]): number[] {
	const keys = drawn.map(headingKey);
	const out: number[] = [];
	let j = 0;
	for (const h of headings) {
		const key = headingKey(h.label);
		let found = -1;
		for (let k = j; k < Math.min(keys.length, j + 8); k++) {
			if (keys[k] === key) {
				found = k;
				break;
			}
		}
		out.push(found);
		if (found >= 0) j = found + 1;
	}
	return out;
}
