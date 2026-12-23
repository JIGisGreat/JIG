/* The parts of a screenplay's line that Source and Live Preview draw apart
   (docs/editors/text-editor/fountain.md): the marks that force its element (`.`, `@`, `>`, `~`,
   `!`, `#`, `=`) and those at its end (`^`, `<`), a character's extension, a scene's number, a
   title page's key, and its emphasis, each as a stretch of what's seen of the line (`seen`, the
   line without its notes and boneyard). Emphasis's marks come in groups, each with what they
   style, so Live Preview shows a group's marks while the cursor is in it, as Markdown's. */

import { emphasis } from './fountain-emphasis.ts';
import { SCENE_NUMBER, type LineRead } from './fountain.ts';

/** A stretch of a line's `seen`: its start and end. */
export type Stretch = [number, number];

export interface Parts {
	/** The marks that force the element, at its start, and at its end. */
	lead: Stretch | null;
	tail: Stretch | null;
	extension: Stretch | null;
	number: Stretch | null;
	key: Stretch | null;
	styled: [number, number, string][];
	/** Each group of emphasis marks with what's between them, and the marks in it. */
	groups: { around: Stretch; marks: Stretch[] }[];
}

/** The marks that start each kind of element. */
const LEADS: Partial<Record<string, RegExp>> = {
	scene_heading: /^\s*\.(?!\.)/,
	action: /^\s*!/,
	character: /^\s*@/,
	transition: /^\s*>/,
	centred: /^\s*>/,
	lyrics: /^\s*~/,
	section: /^\s*#+/,
	synopsis: /^\s*=/
};
const TITLE_KEY = /^[^\s:][^:]*:/;
const UNDRAWN = new Set(['blank', 'boneyard', 'note', 'page_break']);

export function partsOf(line: LineRead): Parts {
	const parts: Parts = { lead: null, tail: null, extension: null, number: null, key: null, styled: [], groups: [] };
	const { kind, seen } = line;
	if (UNDRAWN.has(kind)) return parts;
	const lead = LEADS[kind]?.exec(seen);
	if (lead) parts.lead = [lead[0].search(/\S/), lead[0].length];
	const end = seen.trimEnd().length;
	if (kind === 'centred' && seen.trimEnd().endsWith('<') && end > (parts.lead?.[1] ?? 0)) parts.tail = [end - 1, end];
	if (kind === 'character') {
		const dual = seen.trimEnd().endsWith('^');
		if (dual) parts.tail = [end - 1, end];
		const open = seen.indexOf('(');
		if (open >= 0) parts.extension = [open, (dual ? seen.slice(0, end - 1) : seen).trimEnd().length];
	}
	if (kind === 'scene_heading') {
		const number = SCENE_NUMBER.exec(seen);
		if (number) parts.number = [seen.indexOf('#', number.index), seen.length];
	}
	if (kind === 'title_page' && !/^(?: {3,}|\t)/.test(seen)) {
		const key = TITLE_KEY.exec(seen);
		if (key) parts.key = [0, key[0].length];
	}
	const e = emphasis(seen);
	parts.styled = e.styled;
	// A group: marks and what they style, touching.
	const pieces = [...e.styled.map(([a, b]): [number, number, boolean] => [a, b, false]), ...e.marks.map(([a, b]): [number, number, boolean] => [a, b, true])];
	pieces.sort((x, y) => x[0] - y[0]);
	for (const [a, b, isMark] of pieces) {
		const group = parts.groups.at(-1);
		if (group && group.around[1] === a) group.around[1] = b;
		else parts.groups.push({ around: [a, b], marks: [] });
		if (isMark) parts.groups.at(-1)!.marks.push([a, b]);
	}
	parts.groups = parts.groups.filter((g) => g.marks.length);
	return parts;
}

/** A stretch of `line`'s `seen` as places in the document, `at` the line's start. */
export function placed(line: LineRead, at: number, [x, y]: Stretch): [number, number] {
	return [at + line.at[x], at + line.at[y - 1] + 1];
}
