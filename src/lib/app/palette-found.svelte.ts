/* What's been made, in the command palette (docs/editors/window/commands.md#command-palette): Find
   Anything's results (`GET /api/search`, docs/architecture/operations/window.md#find-anything),
   files and folders by name too, after the menus' commands, asked once typing settles, grouped by
   kind, each opened where its list's Open opens it (`openers.ts`), with how many more of each
   there are and which kinds couldn't be searched. A word and a colon narrows to
   one kind or to the commands (`palette-narrow.ts`). */

import type { CommandItem } from '#lib/components/CommandPalette.svelte';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { listOf } from '#lib/utils/list.ts';
import { engineCall } from './engine.svelte.ts';
import { KINDS, type Found } from './openers.ts';
import { COMMANDS, narrowed, type Narrowed } from './palette-narrow.ts';

/** How long typing rests before the engine is asked. */
const SETTLE = 150;
/** Of each kind; more of the one narrowed to. */
const EACH = 5;
const ONE_KIND = 50;

/** The words that narrow: each kind's names, singular and plural, shown and in English, and
    the commands'. */
function words(): Map<string, string> {
	const out = new Map<string, string>();
	const add = (word: string, kind: string) => out.set(word.toLocaleLowerCase(), kind);
	for (const [kind, k] of Object.entries(KINDS)) {
		for (const w of [k.one(), k.many(), kind.replace('_', ' '), `${kind.replace('_', ' ')}s`]) add(w, kind);
	}
	for (const w of [t('command'), t('commands'), 'command', 'commands']) add(w, COMMANDS);
	return out;
}

/** What the field asks for: the words read as it's typed. */
export const narrow = (query: string): Narrowed => narrowed(query, words());

/** What was found, and the palette's lines for what it left out: under a kind's heading, how
    many more and how to see them; under them all, the kinds that couldn't be searched. */
export const found = $state<{ items: CommandItem[]; pending: boolean; notes: Record<string, string>; note: string }>({
	items: [], pending: false, notes: {}, note: ''
});

/** Find Anything's answer (docs/architecture/operations/window.md#find-anything). */
interface Answer {
	results: Found[];
	found: Record<string, number>;
	unsearched: string[];
}

const heading = (kind: string) => KINDS[kind]?.many() ?? kind;

/** How many more of each kind than are listed, as a line under its heading: narrowed to the
    kind, to type more; otherwise, the word that lists more of it. */
function notes(by: Map<string, Found[]>, all: Record<string, number>, narrowed: boolean): Record<string, string> {
	const out: Record<string, string> = {};
	for (const [kind, listed] of by) {
		const n = (all[kind] ?? 0) - listed.length;
		if (n <= 0) continue;
		out[heading(kind)] = narrowed
			? t('{n} more: type to narrow the list', { n })
			: t('{n} more: type {word} to list them', { n, word: `${KINDS[kind]?.one() ?? kind}:` });
	}
	return out;
}

let timer: ReturnType<typeof setTimeout> | undefined;
let asked = 0;

function item(r: Found): CommandItem {
	const k = KINDS[r.kind];
	return {
		id: `found:${r.key}`,
		label: r.name,
		subtitle: r.description || undefined,
		icon: r.icon || k?.icon(),
		group: heading(r.kind),
		mine: true,
		action: () => void k?.open(r)
	};
}

/** Ask the engine for what `query` finds once typing settles; an answer to an older query is
    dropped. Nothing is asked while the field is empty or narrowed to the commands. */
export function findMade(query: string): void {
	clearTimeout(timer);
	const n = narrow(query);
	asked++;
	if (!n.made || (!n.kind && !n.query)) {
		Object.assign(found, { items: [], pending: false, notes: {}, note: '' });
		return;
	}
	found.pending = true;
	const me = asked;
	timer = setTimeout(async () => {
		const q = new URLSearchParams({ q: n.query, limit: String(n.kind ? ONE_KIND : EACH) });
		if (n.kind) q.set('kinds', n.kind);
		const res = await engineCall<Answer>('GET', `/api/search?${q}`, undefined, { quiet: true });
		if (me !== asked) return;
		// Grouped by kind, the kinds in the order of their closest.
		const by = new Map<string, Found[]>();
		for (const r of res?.results ?? []) by.set(r.kind, [...(by.get(r.kind) ?? []), r]);
		const gone = res?.unsearched ?? [];
		Object.assign(found, {
			items: [...by.values()].flat().map(item),
			pending: false,
			notes: notes(by, res?.found ?? {}, !!n.kind),
			note: gone.length ? t('{kinds} couldn’t be searched: the database can’t be reached.', { kinds: listOf(gone.map(heading)) }) : ''
		});
	}, SETTLE);
}
