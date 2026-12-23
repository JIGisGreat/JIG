/* The author's state and the viewer's (docs/editors/dashboard/apps.md#the-authors-state). With Keep
   Author's State on, what a viewer changes lasts their session and isn't saved: an area widget's
   editor is kept in `area-widgets.svelte.ts` as always, and a form's typed values here, shared by
   every area showing the dashboard. Edit mode's changes are saved as always, and Save as
   Author's State saves what's shown now, as one undo step. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { keptEditor, stable } from './area-widgets.svelte.ts';
import { strip, updateDashboard, type DashboardInfo } from './dashboards.svelte.ts';

/** Forms' values typed this session, by `<dashboard id>/<placement id>`, while not saved. */
export const typedValues = $state<Record<string, Record<string, unknown>>>({});

/** A form's values typed this session, if any. */
export function viewerValues(dashboard: string, placement: string): Record<string, unknown> | undefined {
	return typedValues[`${dashboard}/${placement}`];
}

/** Keep a form's typed values for the session only. */
export function typeValues(dashboard: string, placement: string, values: Record<string, unknown>): void {
	typedValues[`${dashboard}/${placement}`] = values;
}

/** Whether anything shown differs from what's saved. */
export function viewerChanged(d: DashboardInfo): boolean {
	return d.placements.some((p) => {
		if (viewerValues(d.id, p.id)) return true;
		const kept = p.area ? keptEditor(d.id, p.id) : undefined;
		return !!kept && stable(kept) !== stable(p.area);
	});
}

/** Save what's shown now, the area widgets' editors and the forms' typed values, as the author's. */
export async function saveAuthorState(d: DashboardInfo): Promise<void> {
	const placements = d.placements.map((p) => {
		const s = strip(p);
		const values = viewerValues(d.id, p.id);
		const area = p.area ? keptEditor(d.id, p.id) : undefined;
		return { ...s, ...(values ? { values } : {}), ...(area ? { area } : {}) };
	});
	const done = await updateDashboard(d, { placements }, t('Save as Author’s State'));
	if (!done) return;
	for (const p of d.placements) delete typedValues[`${d.id}/${p.id}`];
}
