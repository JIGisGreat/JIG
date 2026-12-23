/* The Docs editor's search (docs/editors/docs.md#search-in-the-window): Search Docs' sections,
   by words and then by meaning (`GET /api/docs/search`), as the Chats editor lists chats, and
   the few words of each shown under its heading. */

import { NEAR } from '#lib/app/meaning.ts';

/** A section found, as Search Docs gives it. */
export interface DocFound {
	/** Its page and anchor, `docs/graph/groups.md#linked-workflows`; the page alone before
	    its first heading. */
	id: string;
	page: string;
	title: string;
	heading: string;
	name: string;
	text: string;
	distance: number | null;
}

/** How many are listed by words, and by meaning after them. */
const WORDS = 50;
const MEANT = 10;

async function ask(params: Record<string, string>): Promise<DocFound[] | null> {
	try {
		const res = await fetch(`/api/docs/search?${new URLSearchParams(params)}`);
		return res.ok ? ((await res.json()) as { found: DocFound[] }).found : null;
	} catch {
		return null;
	}
}

/** The sections with every word of `query`, best first; null when the engine couldn't say. */
export const docsByWords = (query: string) => ask({ query, by: 'words', limit: String(WORDS) });

/** The sections nearest `query`'s meaning, none while the embedding model can't answer: JIG's
    own isn't downloaded for this, as the Chats editor's search doesn't. */
export const docsByMeaning = async (query: string) =>
	(await ask({ query, by: 'meaning', limit: String(MEANT), within: String(NEAR), download: 'false' })) ?? [];

/** Markdown as the words a reader sees: links their words, code its text, no marks. */
export function plainWords(markdown: string): string {
	return markdown
		.replace(/^```.*$/gm, '')
		.replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1')
		.replace(/`([^`]*)`/g, '$1')
		.replace(/(\*\*|\*)(\S(?:.*?\S)?)\1/g, '$2')
		// Underscores only around words, so `doc_page` keeps its own.
		.replace(/(?<![\p{L}\p{N}_])(__|_)(\S(?:.*?\S)?)\1(?![\p{L}\p{N}_])/gu, '$2')
		.replace(/^\s*(#+|>|[-*+]|\d+\.)\s+/gm, '')
		.replace(/^\|?[\s:|-]+\|?$/gm, '')
		.replace(/\|/g, ' ')
		.replace(/\s+/g, ' ')
		.trim();
}

/** The words a search by words leaves out, the engine's `STOP_WORDS` (`operations/doc_search.py`):
    a snippet centres on a word that says something, not on "the". `doc-search.test.ts` holds the two to
    the engine's list, kept here by hand. */
export const STOP_WORDS = new Set(
	'a about an and are as at be by can do does for from has have how i in is it its my of on or so than that the their them then there these this to was what when where which who why will with you your'.split(' ')
);

/** Up to `most` characters of a section's text, from a little before the first word of the
    query found in it that isn't a stop word, so a reader sees why it was found; from its start
    when none is. */
export function snippet(markdown: string, query: string, most = 200): string {
	const text = plainWords(markdown);
	const lower = text.toLowerCase();
	const words = query.toLowerCase().split(/\s+/).filter(Boolean);
	const said = words.filter((w) => !STOP_WORDS.has(w));
	const at = Math.min(...(said.length ? said : words).map((w) => lower.indexOf(w)).filter((i) => i >= 0), Infinity);
	let from = at === Infinity || at < most / 3 ? 0 : text.lastIndexOf(' ', at - most / 4) + 1;
	if (from > 0 && text.length - from < most) from = text.indexOf(' ', text.length - most) + 1;
	let out = text.slice(from, from + most);
	if (from + most < text.length) out = out.slice(0, out.lastIndexOf(' ') > 0 ? out.lastIndexOf(' ') : out.length) + '…';
	return (from > 0 ? '…' : '') + out;
}
