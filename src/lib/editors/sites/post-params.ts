/* How the widget of a post's template parameter looks in the sidebar (./PostParameters.svelte),
   from what's bound to it. Kept without runes or the page, so it's tested beside it
   (post-params.test.ts). Which parameters have a field, and the record field each writes, are the
   engine's (`post_fields`). */

import type { LayoutInfo } from '../layout/layout-types.ts';
import type { WidgetHints } from '../../graph/types.ts';

/** How a parameter's widget looks: a date's for one of the type `datetime`; else from the first property bound to it that says: a picture's
    offers files and image resources, a date's a calendar, a long text's lines. `propOf` is a
    component type's property. */
export function paramHints(
	w: Pick<LayoutInfo, 'components' | 'surface'>,
	param: string,
	propOf: (type: string, prop: string) => WidgetHints | undefined,
	type?: string
): WidgetHints {
	if (type === 'datetime') return { subtype: 'date' };
	const bound = [
		...w.components.flatMap((c) => Object.entries(c.props).map(([id, b]) => ({ type: c.type, id, b }))),
		...Object.entries(w.surface ?? {}).map(([id, b]) => ({ type: '', id, b }))
	];
	for (const { type, id, b } of bound) {
		if (b.kind !== 'param' || b.param !== param) continue;
		const d = propOf(type, id);
		if (d?.picture || d?.subtype || d?.multiline) return { subtype: d.subtype, picture: d.picture, multiline: d.multiline };
	}
	return {};
}

/** What's typed for a JSON parameter, as the record holds it: parsed, `''` for nothing typed,
    or undefined while it isn't JSON, which isn't written. */
export function jsonValue(text: string): unknown {
	if (!text.trim()) return '';
	try {
		return JSON.parse(text);
	} catch {
		return undefined;
	}
}

/** A JSON parameter's value as its box shows it: what was `typed`, while that's still the value,
    so it isn't rewritten as it's typed; else its JSON, a text holding a list or an object (a
    parameter's default) as it is. */
export function jsonText(value: unknown, typed: string | undefined): string {
	if (typed !== undefined && JSON.stringify(jsonValue(typed)) === JSON.stringify(value)) return typed;
	if (value === undefined || value === null || value === '') return '';
	if (typeof value === 'string' && /^\s*[[{]/.test(value) && jsonValue(value) !== undefined) return value;
	return JSON.stringify(value);
}
