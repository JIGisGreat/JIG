/* Markdown's `chart` fences (docs/graph/charts.md#in-markdown): the text split into the parts
   rendered as HTML and the charts between them, each a fence whose text is an object of ECharts
   options in JSON. A fence that isn't one yet (still being written, as a reply streams, or wrong)
   is shown as code. Only a fence at the top level is drawn: one in a list or a quote stays code. */

import type { Marked, Token, Tokens, TokensList } from 'marked';
import { isObj } from '#lib/utils/objects.ts';

export type MarkdownPart = { html: string } | { chart: Record<string, unknown>; text: string };

/** A fence's chart: its text parsed, when its language is `chart` and that's an object, else null. */
export function chartOf(token: Token): Record<string, unknown> | null {
	return token.type === 'code' ? chartFrom((token as Tokens.Code).lang ?? '', (token as Tokens.Code).text) : null;
}

/** A fence's chart from its info string and its text (Live Preview's, `markdown-live-blocks.ts`). */
export function chartFrom(info: string, text: string): Record<string, unknown> | null {
	if (!/^chart(\s|$)/i.test(info.trim())) return null;
	try {
		const parsed: unknown = JSON.parse(text);
		return isObj(parsed) ? parsed : null;
	} catch {
		return null;
	}
}

/** The text's parts in order: the runs between charts rendered by `md`, and the charts. A chart
    whose text `kept` holds is that one, so one already drawn isn't drawn again as text after it
    grows; `kept` is left holding this text's charts. */
export function markdownParts(md: Marked, source: string, kept = new Map<string, Record<string, unknown>>()): MarkdownPart[] {
	const tokens = md.lexer(source);
	const parts: MarkdownPart[] = [];
	const charts = new Map<string, Record<string, unknown>>();
	let run: Token[] = [];
	const flush = () => {
		if (!run.length) return;
		// Reference links are defined anywhere in the text, so every run has them all.
		const list = Object.assign(run, { links: tokens.links }) as TokensList;
		parts.push({ html: md.parser(list) as string });
		run = [];
	};
	for (const token of tokens) {
		const parsed = chartOf(token);
		if (!parsed) {
			run.push(token);
			continue;
		}
		const text = (token as Tokens.Code).text;
		const chart = kept.get(text) ?? parsed;
		charts.set(text, chart);
		flush();
		parts.push({ chart, text });
	}
	flush();
	kept.clear();
	for (const [text, chart] of charts) kept.set(text, chart);
	return parts;
}
