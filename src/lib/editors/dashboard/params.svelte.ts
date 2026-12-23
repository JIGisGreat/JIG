/* A dashboard's parameters (docs/editors/dashboard/apps.md#a-dashboards-parameters): its interface,
   as a widget's, that its placements' inputs are bound to. Their values are the area's that shows
   it (`DashboardSpace.params`), set in the sidebar or, for a nested dashboard, given by wires to
   its area widget as a group instance is given its inputs (`inputsShown`, the Dashboard's editor
   descriptor). A dashboard's session is shared by every area showing it, so the values are too:
   the last given win (`giveParams`). Defining them is an undo step, as any change to the
   dashboard; their values are view state. */

import { newName, t } from '#lib/i18n/i18n.svelte.ts';
import { inputsShown } from '#lib/app/editor-sockets.ts';
import { canConvert } from '#lib/graph/registry.svelte.ts';
import type { LayoutParameter } from '#lib/editors/layout/layouts.svelte.ts';
import { newId } from '#lib/editors/layout/tree.ts';
import { findDashboard, updateDashboard, type DashboardInfo } from './dashboards.svelte.ts';

/** Each dashboard's parameter values for the session, by dashboard id, as last given. */
const given = $state<Record<string, Record<string, unknown>>>({});

/** An area showing dashboard `d` gives its parameter values. */
export function giveParams(d: string, values: Record<string, unknown>): void {
	const now = JSON.stringify(values);
	if (JSON.stringify(given[d] ?? {}) !== now) given[d] = JSON.parse(now);
}

/** A parameter's value now: as given, else its default. */
export function paramValue(d: string, id: string): unknown {
	const v = given[d]?.[id];
	return v !== undefined ? v : findDashboard(d)?.parameters?.find((p) => p.id === id)?.default;
}

/** A parameter an input can be bound to, as `WireValue` offers it. */
export interface ParamChoice {
	value: string;
	label: string;
}

/** The dashboard's parameters whose type converts to `type`. */
export function paramChoices(d: DashboardInfo, type: string): ParamChoice[] {
	return (d.parameters ?? []).filter((p) => canConvert(p.type, type)).map((p) => ({ value: p.id, label: p.name }));
}

// A nested dashboard takes its parameters: written into the area's state for the Dashboard editor.
inputsShown('dashboard', (space) =>
	(findDashboard(space.dashboard as string | null)?.parameters ?? []).map((p) => ({
		id: p.id,
		type: p.type,
		name: p.name,
		description: p.description,
		default: p.default,
		write: (s, v) => {
			s.params = { ...(s.params as Record<string, unknown> | undefined), [p.id]: v };
		}
	}))
);

// ── Defining them (each an undo step) ────────────────────────────────────────

const plain = (d: DashboardInfo): LayoutParameter[] => JSON.parse(JSON.stringify(d.parameters ?? []));

export function addParameter(d: DashboardInfo): Promise<DashboardInfo | null> {
	const n = (d.parameters ?? []).length + 1;
	const p: LayoutParameter = { id: newId(), name: n === 1 ? newName('Parameter') : newName('Parameter {n}', { n }), type: 'string', default: '', description: '' };
	return updateDashboard(d, { parameters: [...plain(d), p] }, t('Add Parameter'));
}

export function updateParameter(d: DashboardInfo, id: string, change: Partial<LayoutParameter>, name = t('Change Parameter')): Promise<DashboardInfo | null> {
	return updateDashboard(d, { parameters: plain(d).map((p) => (p.id === id ? { ...p, ...change } : p)) }, name);
}

/** Remove a parameter: the engine takes the wires that named it too. */
export function removeParameter(d: DashboardInfo, id: string): Promise<DashboardInfo | null> {
	return updateDashboard(d, { parameters: plain(d).filter((p) => p.id !== id) }, t('Remove Parameter'));
}
