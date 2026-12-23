/* Placing on a dashboard (./dashboards.svelte.ts): where a placement goes (`settle` moves what it
   lands on down, `freeSpot` finds room, both from ./grid-spots.ts), adding and removing one as undo
   steps, fitting a widget's height to it, and keeping an area widget's editor as view state. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { SvelteMap } from 'svelte/reactivity';

import { engineCall } from '#lib/app/engine.svelte.ts';
import type { EditorType } from '#lib/app/layout.svelte.ts';
import { AREA_SOURCE, stable, type PlacementArea } from './area-widgets.svelte.ts';
import { amendDashboard, dashboards, strip, updateDashboard, wrote, type DashboardInfo, type Placement } from './dashboards.svelte.ts';
import { inTurn } from './dashboard-revisions.ts';
import { without } from './wire-links.ts';
import { freeSpot, rowsIn, settle } from './grid-spots.ts';

export { freeSpot, settle };

const call = <T>(method: string, path: string, body?: unknown) => engineCall<T>(method, path, body, { record: 'dashboards' });

const newId = () => Math.random().toString(36).slice(2, 10);

/** Place a workflow as a workflow form, at `at` or where there's room. */
export async function placeWorkflow(d: DashboardInfo, key: string, at?: { x: number; y: number }): Promise<string | null> {
	// Tall enough for a few fields and their results; three rows cut the results off.
	const w = Math.min(4, d.columns);
	const h = 5;
	const spot = at ?? freeSpot(d, w, h);
	const p: Placement = { id: newId(), source: key, x: Math.min(spot.x, d.columns - w), y: spot.y, w, h, title: '', values: {}, inputs: true, update: 'manual', every: 300 };
	const list = settle([...d.placements.map(strip), p], p);
	const done = await updateDashboard(d, { placements: list }, t('Add Workflow Form'));
	return done ? p.id : null;
}

/** Place an area widget showing an editor, at `at` or where there's room. */
export async function placeArea(d: DashboardInfo, type: EditorType, at?: { x: number; y: number }): Promise<string | null> {
	const w = Math.min(6, d.columns);
	const h = 6;
	const spot = at ?? freeSpot(d, w, h);
	const p: Placement = {
		id: newId(), source: AREA_SOURCE, x: Math.min(spot.x, d.columns - w), y: spot.y, w, h, title: '', values: {}, inputs: true,
		update: 'manual', every: 300, area: { type, spaces: {}, settings: {} }
	};
	const list = settle([...d.placements.map(strip), p], p);
	const done = await updateDashboard(d, { placements: list }, t('Add Area Widget'));
	return done ? p.id : null;
}

/** Place a widget, at `at` or where there's room, at the size it says: a widget whose height fits
    it is placed at `h` rows and then fitted, in the same step, once it's drawn. */
export async function placeWidget(
	d: DashboardInfo, key: string, size: { w: number; h: number; fit?: boolean }, at?: { x: number; y: number }
): Promise<string | null> {
	const w = Math.min(size.w, d.columns);
	const h = size.h;
	const spot = at ?? freeSpot(d, w, h);
	const p: Placement = { id: newId(), source: key, x: Math.min(spot.x, d.columns - w), y: spot.y, w, h, title: '', values: {}, inputs: true, update: 'manual', every: 300 };
	const changes = { placements: settle([...d.placements.map(strip), p], p) };
	const done = await updateDashboard(d, changes, t('Add Widget'));
	if (done && size.fit) fitting.set(`${d.id}/${p.id}`, (rows) => void fit(done, p.id, rows, changes));
	return done ? p.id : null;
}

// ── Fitting a widget's height (docs/editors/dashboard/placements.md#fitting-a-widget) ──

/** Placements waiting to be fitted to their widget, by `dashboard/placement`: each is given the
    rows its widget measured once it's drawn (WidgetPlacement.svelte). */
export const fitting = new SvelteMap<string, (rows: number) => void>();

/** Fit Height: the placement is given the rows its widget needs at its width. */
export function fitHeight(d: DashboardInfo, id: string): void {
	fitting.set(`${d.id}/${id}`, (rows) => void fit(d, id, rows));
}

/** The placement takes `rows`, as many as a placement may (`rowsIn`), what it lands on moving
    down. With `into`, the changes of the step that placed it, those take the height too rather
    than a step of its own, so undoing the placing undoes both. */
async function fit(d: DashboardInfo, id: string, rows: number, into?: { placements: Placement[] }): Promise<void> {
	rows = rowsIn(rows);
	const now = dashboards.full[d.id] ?? d;
	const p = now.placements.find((x) => x.id === id);
	if (!p || p.h === rows) return;
	const list = settle(now.placements.map(strip), { ...strip(p), h: rows });
	if (!into) return void (await updateDashboard(now, { placements: list }, t('Fit Height')));
	into.placements = list;
	await amendDashboard(now, { placements: list });
}

/** Keep an area widget's editor as it is now. View state, as the layout is: not an undo step,
    and not in the log. */
export function saveWidgetArea(d: DashboardInfo, placement: string, area: PlacementArea): Promise<void> {
	// Every area showing the widget saves it: send each state once, one at a time.
	const key = `${d.id}/${placement}`;
	const text = stable(area);
	if (sentAreas.get(key) === text) return Promise.resolve();
	sentAreas.set(key, text);
	// In turn with the dashboard's other writes (./dashboard-revisions.ts), so the revision it
	// leaves is never shown over a later one's.
	return inTurn(d.id, async () => {
		const done = await call<{ area: PlacementArea; revision: string }>('PUT', `/api/dashboards/${d.id}/placements/${placement}/area`, area);
		const p = dashboards.full[d.id]?.placements.find((x) => x.id === placement);
		if (done) wrote(d.id, done.revision);
		if (done && p) p.area = done.area;
		if (!done) sentAreas.delete(key);
	});
}

const sentAreas = new Map<string, string>();

/** Remove a placement; Update Dashboard takes the wires that named it. */
export function removePlacement(d: DashboardInfo, id: string): Promise<DashboardInfo | null> {
	const placements = d.placements.filter((p) => p.id !== id).map(strip);
	// Its logic nodes' wires from it go with it, so undoing puts them back too.
	if (!d.logic?.length) return updateDashboard(d, { placements }, t('Remove Widget'), true);
	return updateDashboard(d, { ...without({ placements, logic: JSON.parse(JSON.stringify(d.logic)) }, id) }, t('Remove Widget'), true);
}
