/* How the widget of a post's template parameter looks in the sidebar (./PostParameters.svelte),
   from what's bound to it. Kept without runes or the page, so it's tested beside it
   (post-params.test.ts). Which parameters have a field, and the record field each writes, are the
   engine's (`post_fields`). */

import type { LayoutInfo } from '../layout/layout-types.ts';
import type { WidgetHints } from '../../graph/types.ts';

/** How a parameter's widget looks, from the first property bound to it that says: a picture's
    offers files and image resources, a date's a calendar, a long text's lines. `propOf` is a
    component type's property. */
export function paramHints(
	w: Pick<LayoutInfo, 'components' | 'surface'>,
	param: string,
	propOf: (type: string, prop: string) => WidgetHints | undefined
): WidgetHints {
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
