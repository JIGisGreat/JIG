// The design system's development page (docs/graph/charts.md#the-gallery): only while
// developing, so a build has none.
import { error } from '@sveltejs/kit';

export function load(): void {
	if (!import.meta.env.DEV) error(404, 'Not Found');
}
