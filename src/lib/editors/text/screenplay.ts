/* A Fountain script's pages as the engine prints them (docs/editors/text-editor/fountain.md#pages),
   for Reading's sheets and the sidebar's page count. The last text asked for is kept with its
   pages, so Reading and the sidebar showing the same text ask the engine once. */

import { clientHeaders } from '#lib/app/engine.svelte.ts';
import { failure } from '#lib/app/errors.ts';

/** A run of text and its styles: "" or some of "b", "i" and "u". */
export type Span = [string, string];
export type Line = Span[];

/** What's printed at a column of a line: `at` characters from the left margin. */
export interface Piece {
	at: number;
	kind: string;
	spans: Line;
	source: number;
}

export interface Page {
	number: number;
	/** Each printed line's pieces, none on a blank one. */
	lines: Piece[][];
}

export interface TitlePage {
	centre: Line[];
	left: Line[];
	right: Line[];
}

export interface Screenplay {
	title: TitlePage | null;
	pages: Page[];
	count: number;
}

let last: { text: string; numbered: boolean; paged: Promise<Screenplay> } | null = null;

/** The pages of `text`, a script, each scene `numbered` as View's Number Scenes asks
    (docs/editors/text-editor/fountain.md#scene-numbers); left out, either, as numbers don't change
    how many there are. */
export function paged(text: string, numbered?: boolean): Promise<Screenplay> {
	if (last?.text === text && (numbered === undefined || last.numbered === numbered)) return last.paged;
	const asking = !!numbered;
	const asked = fetch('/api/documents/screenplay', {
		method: 'POST',
		headers: { 'content-type': 'application/json', ...clientHeaders },
		body: JSON.stringify({ text, numbered: asking })
	}).then(async (res) => {
		if (!res.ok) throw await failure(res);
		return (await res.json()) as Screenplay;
	});
	last = { text, numbered: asking, paged: asked };
	// A failure isn't kept, so the next ask tries again.
	asked.catch(() => last?.paged === asked && (last = null));
	return asked;
}
