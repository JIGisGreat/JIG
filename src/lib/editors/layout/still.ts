/* A layout drawn still, for the print page and the publish page
   (docs/editors/layout-editor/running-and-rendering.md#rendering,
   docs/library/sites/publishing.md#publishing-a-page): an instance in a scope of its own that runs
   nothing, showing what its values and the engine's runs of its data sources, and its widgets',
   gave. */

import { results } from '#lib/editors/dashboard/dashboards.svelte.ts';
import { resultKeyOf } from './instance.svelte.ts';
import { findLayout, WidgetInstance } from './layouts.svelte.ts';
import { seeded } from './post-list.ts';

export type Values = Record<string, unknown>;

/** What a data source gave, by its id. */
export type Gave = Record<string, Values>;

/** An instance in a scope of its own, still, showing what its values and its sources' runs
    give, and those of the widgets inside its Widget and Repeat components (`inner`), by the path
    of components down to each (`c4`, `c7/2`), as their scopes are named inside its own; and what
    its Posts lists were given (`lists`), by theirs. */
export function still(key: string, values: Values, gave: Gave | undefined, scope: string, inner?: Record<string, Gave>, lists?: Record<string, unknown>): WidgetInstance {
	const at = Date.now();
	const fill = (where: string, from: Gave | undefined) => {
		for (const [source, outputs] of Object.entries(from ?? {})) {
			results[resultKeyOf(where, source)] = { run: null, status: 'succeeded', outputs, error: null, at };
		}
	};
	fill(scope, gave);
	for (const [path, from] of Object.entries(inner ?? {})) fill(`${scope}/${path}`, from);
	// Its Posts lists' items, by the components down to each
	// (docs/library/sites/building-a-site.md#posts-lists).
	for (const [path, items] of Object.entries(lists ?? {})) seeded[`${scope}/${path}`] = Array.isArray(items) ? items : [];
	return new WidgetInstance(() => findLayout(key), () => values, scope, () => () => ({ path: '', body: {} }), [], true);
}
