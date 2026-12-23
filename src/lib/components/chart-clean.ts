/* A chart's option made safe to draw (docs/graph/charts.md#safe): charts come from agents, files
   and hand-written JSON, so what could run, load or fetch something is taken out before ECharts
   sees it. ECharts draws text on its canvas, where HTML is only text, except in a tooltip, the
   one part it writes as HTML: there a template's own marks are shown as text (its values ECharts
   escapes already) and nothing can reach the tooltip's CSS. A title's link opens in a new tab, as
   a link in Markdown does, never in JIG's own. A picture from the web waits as an
   Image's does (`web-pictures.svelte.ts`), and one from anywhere else is dropped. */

import { escapeHtml } from '#lib/utils/escape_html.ts';

/** The option, a copy of what's safe in it, and the pictures from the web held back. */
export interface CleanChart {
	option: Record<string, unknown>;
	/** The addresses of pictures from the web left out, each once, for *Show pictures*. */
	held: string[];
}

/** Deeper than any chart's option: what's below is dropped. */
const DEEPEST = 64;

/** Keys that would reach an object's prototype, or a tooltip's markup or CSS as it is. */
const DROPPED = new Set(['__proto__', 'constructor', 'prototype', 'extraCssText', 'className']);

/** Keys whose text becomes CSS in a tooltip, wherever they are (a tooltip falls back to the
    option's own text style). */
const STYLE = new Set([
	'color', 'backgroundColor', 'borderColor', 'shadowColor', 'textShadowColor', 'textBorderColor', 'fontFamily',
	'fontSize', 'fontWeight', 'fontStyle', 'lineHeight', 'width', 'height', 'padding', 'borderRadius', 'borderWidth'
]);

/** What can't be in CSS that only sets a value: a second declaration, a block, an address. */
const UNSAFE_CSS = /[;{}<>\\]|url\s*\(|expression\s*\(|@import/i;

/** A picture's address, as ECharts takes one: a symbol `image://…`, or an `image` key's value. */
const IMAGE_SCHEME = 'image://';

/** A tooltip template's text, its own marks shown as text: line breaks, `<br>` or `\n`, kept. */
export function escapeTemplate(template: string): string {
	return escapeHtml(template)
		.replace(/&lt;br\s*\/?&gt;/gi, '<br/>')
		.replace(/\n/g, '<br/>');
}

type Picture = 'keep' | 'hold' | 'drop';

/** Whether a picture is drawn: one in the page (`data:image/…`) is, one from the web as
    `allowed` says, anything else (a file, the engine's own address, script) never. */
function picture(src: string, allowed: (href: string) => boolean): Picture {
	const s = src.trim();
	if (/^data:image\//i.test(s)) return 'keep';
	if (/^(https?:)?\/\//i.test(s)) return allowed(web(s)) ? 'keep' : 'hold';
	return 'drop';
}

/** An address from the web as a whole URL, `//host/x` as https. */
const web = (s: string) => (s.startsWith('//') ? 'https:' + s : s);

/** Where a title's link opens (`target`, `subtarget`): ECharts opens `_` and it, so `self`, `top`
    or `parent` would replace JIG's own page. */
const LINK_TARGETS = new Set(['target', 'subtarget']);

/** A title's link: only to the web. */
const isWebLink = (s: string) => /^https?:\/\//i.test(s.trim());

interface Walk {
	allowed: (href: string) => boolean;
	held: Set<string>;
}

/** A dropped value, told apart from null, which ECharts reads. */
const GONE = Symbol('gone');

function clean(value: unknown, key: string, depth: number, tooltip: boolean, w: Walk): unknown {
	if (value === null || typeof value === 'number' || typeof value === 'boolean') return value;
	if (typeof value === 'string') return text(value, key, tooltip, w);
	if (depth > DEEPEST || typeof value !== 'object') return GONE;
	if (Array.isArray(value)) {
		const out: unknown[] = new Array(value.length);
		for (let i = 0; i < value.length; i++) {
			const v = value[i];
			// Numbers are most of a big chart: no call for each.
			if (typeof v === 'number' || v === null) out[i] = v;
			else {
				const c = clean(v, key, depth + 1, tooltip, w);
				out[i] = c === GONE ? null : c;
			}
		}
		return out;
	}
	const out: Record<string, unknown> = {};
	for (const [k, v] of Object.entries(value)) {
		if (DROPPED.has(k)) continue;
		if (key === 'title' && LINK_TARGETS.has(k)) {
			out[k] = 'blank';
			continue;
		}
		// A tooltip's pointer's label is drawn on the canvas, where HTML is only text.
		const c = clean(v, k, depth + 1, k === 'tooltip' || (tooltip && k !== 'axisPointer'), w);
		// A fill or background whose picture isn't drawn goes whole, leaving the theme's colour.
		if (k === 'image' && c === GONE) return GONE;
		if (c !== GONE) out[k] = c;
	}
	return out;
}

function text(value: string, key: string, tooltip: boolean, w: Walk): unknown {
	if (key === 'formatter' && tooltip) return escapeTemplate(value);
	if ((tooltip || STYLE.has(key)) && UNSAFE_CSS.test(value)) return GONE;
	if ((key === 'link' || key === 'sublink') && !isWebLink(value)) return GONE;
	const symbol = value.startsWith(IMAGE_SCHEME);
	if (!symbol && key !== 'image') return value;
	const src = symbol ? value.slice(IMAGE_SCHEME.length) : value;
	const shown = picture(src, w.allowed);
	if (shown === 'keep') return value;
	if (shown === 'hold') w.held.add(web(src.trim()));
	// A symbol drawn as a picture keeps its place as a plain shape.
	return symbol ? 'roundRect' : GONE;
}

/** `option` made safe to draw, with the pictures from the web `allowed` didn't let through; null
    when it isn't an object, so isn't a chart. */
export function cleanChart(option: unknown, allowed: (href: string) => boolean): CleanChart | null {
	if (!option || typeof option !== 'object' || Array.isArray(option)) return null;
	const w: Walk = { allowed, held: new Set() };
	const out = clean(option, '', 0, false, w);
	return out === GONE ? null : { option: out as Record<string, unknown>, held: [...w.held] };
}
