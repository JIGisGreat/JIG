/* A dashboard's logic nodes changed (docs/editors/dashboard/wiring.md#logic-in-the-wiring), each an
   undo step through Update Dashboard: added in the Wiring view where it's asked for, its inputs'
   own values and Switch's Type set, and removed with the wires that name it. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { strip, updateDashboard, type DashboardInfo } from './dashboards.svelte.ts';
import { without } from './wire-links.ts';
import type { LogicNode } from './wiring-logic.ts';

const copied = (d: DashboardInfo): LogicNode[] => JSON.parse(JSON.stringify(d.logic ?? []));

/** A new id, unique among the placements' and the logic nodes'. */
function freshId(d: DashboardInfo): string {
	const taken = new Set([...d.placements.map((p) => p.id), ...(d.logic ?? []).map((n) => n.id)]);
	let id = '';
	do id = Math.random().toString(16).slice(2, 10).padEnd(8, '0');
	while (taken.has(id));
	return id;
}

/** Add a logic node of `type`; its id, to place it in the view. */
export async function addLogic(d: DashboardInfo, type: string): Promise<string | null> {
	const id = freshId(d);
	const done = await updateDashboard(d, { logic: [...copied(d), { id, type, properties: {}, values: {}, bindings: {} }] }, t('Add Logic Node'));
	return done ? id : null;
}

/** Change a logic node: an input's own value, or its properties (which may retype its sockets). */
export function changeLogic(d: DashboardInfo, id: string, change: Partial<LogicNode>, name: string): Promise<DashboardInfo | null> {
	return updateDashboard(d, { logic: copied(d).map((n) => (n.id === id ? { ...n, ...change } : n)) }, name);
}

/** Remove a logic node, and the wires that read it, as one step. */
export function removeLogic(d: DashboardInfo, id: string): Promise<DashboardInfo | null> {
	return updateDashboard(d, { ...without({ placements: d.placements.map(strip), logic: copied(d) }, id) }, t('Remove Logic Node'), true);
}
