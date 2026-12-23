/* What the dashboard grid (DashboardGrid.svelte) shows of a placement, its title and icon, and what
   a drag dropped on it places: an editor (an area widget), a widget or a workflow. */

import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { EDITORS } from '#lib/app/editors.ts';
import { report } from '#lib/app/engine.svelte.ts';
import type { EditorType } from '#lib/app/layout.svelte.ts';
import { ASSET_DRAG_TYPE } from '#lib/editors/assets/library.svelte.ts';
import { findLayout, LAYOUT_PREFIX, layouts, placeableLayout } from '#lib/editors/layout/layouts.svelte.ts';
import { targetOf } from '#lib/editors/layout/source-targets.svelte.ts';
import { AREA_SOURCE, EDITOR_DRAG_TYPE } from './area-widgets.svelte.ts';
import { placeArea, placeWidget, placeWorkflow, type DashboardInfo, type Placement } from './dashboards.svelte.ts';

export const isArea = (p: Placement) => p.source === AREA_SOURCE;
export const isWidget = (p: Placement) => p.source.startsWith(LAYOUT_PREFIX);

export function placementTitle(p: Placement): string {
	if (isArea(p)) return p.title || EDITORS[p.area?.type ?? 'info']?.label || t('Editor');
	// A widget's name as the layouts say, or until they're read, as the dashboard was given it: a
	// deleted one is "Widget" in the window as on a wall, which reads the dashboard after the delete.
	if (isWidget(p)) return p.title || findLayout(p.source)?.name || (layouts.loaded ? '' : p.target?.name) || t('Widget');
	// The workflow's name as it is now, not as the dashboard was saved with it (a rename since).
	return p.title || targetOf(p.source, undefined, p.target)?.name || t('Workflow');
}

export function placementIcon(p: Placement): string {
	if (isWidget(p)) return findLayout(p.source)?.icon || 'lucide:app-window';
	return isArea(p) ? (EDITORS[p.area?.type ?? 'info']?.icon ?? 'lucide:app-window') : 'lucide:workflow';
}

/** A drag the grid takes: a resource or an editor. */
export function placeable(e: DragEvent): boolean {
	const types = e.dataTransfer?.types ?? [];
	return types.includes(ASSET_DRAG_TYPE) || types.includes(EDITOR_DRAG_TYPE);
}

/** Place what was dropped, at the cell given or where there's room. The placement's id, or null
    when nothing was placed. */
export async function placeDropped(d: DashboardInfo, e: DragEvent, at?: { x: number; y: number }): Promise<string | null> {
	const key = e.dataTransfer?.getData(ASSET_DRAG_TYPE);
	const type = e.dataTransfer?.getData(EDITOR_DRAG_TYPE) as EditorType | undefined;
	if (type && type in EDITORS) {
		e.preventDefault();
		return placeArea(d, type, at);
	}
	if (!key) return null;
	e.preventDefault();
	if (key.startsWith(LAYOUT_PREFIX)) {
		if (!placeableLayout(key)) return null;
		const w = findLayout(key);
		return placeWidget(d, key, { w: w?.w ?? 4, h: w?.h ?? 3, fit: w?.fit ?? true }, at);
	}
	if (!key.startsWith('lib:')) {
		report('warning', rpt('Only workflows, widgets and editors can be placed on a dashboard.'));
		return null;
	}
	return placeWorkflow(d, key, at);
}
