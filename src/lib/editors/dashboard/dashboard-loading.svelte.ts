/* Dashboards read and followed (./dashboards.svelte.ts): the list, each one in full as it's
   shown, read again as the engine announces changes, in turn with this window's own writes
   (./dashboard-revisions.ts) and never over a revision they left. */

import { mine as ownChange, onDataChange } from '#lib/app/engine.svelte.ts';
import { inTurn, mine } from './dashboard-revisions.ts';
import { keptInto } from './runs.svelte.ts';
import { dashboardId, dashboards, type DashboardInfo } from './dashboards.svelte.ts';

let listing: Promise<void> | null = null;

export function loadDashboards(): Promise<void> {
	listing ??= (async () => {
		try {
			const res = await fetch('/api/dashboards');
			if (!res.ok) throw new Error(`engine responded ${res.status}`);
			dashboards.list = ((await res.json()) as { dashboards: DashboardInfo[] }).dashboards;
			dashboards.loaded = true;
		} catch {
			/* the engine is away: keep what we have */
		} finally {
			listing = null;
		}
	})();
	return listing;
}

const fetching = new Map<string, Promise<void>>();

/** This window's writes to each dashboard, counted: a read that began before one answered is
    older than what it left, and isn't shown over it. */
const written = new Map<string, number>();

/** Fetch a dashboard in full, with its forms' targets, in turn with this window's writes to it
    (./dashboard-revisions.ts), so it's never read in the middle of one. */
export function loadDashboard(key: string): Promise<void> {
	const id = dashboardId(key);
	let got = fetching.get(id);
	if (!got) {
		got = inTurn(id, async () => {
			const before = written.get(id) ?? 0;
			try {
				const res = await fetch(`/api/dashboards/${encodeURIComponent(id)}`);
				if ((written.get(id) ?? 0) !== before) return;
				if (res.status === 404) forget(id);
				else if (res.ok) put((await res.json()) as DashboardInfo);
			} catch {
				/* the engine is away */
			} finally {
				fetching.delete(id);
			}
		});
		fetching.set(id, got);
	}
	return got;
}

/** Told a dashboard changed or went, by id, so what's kept for its placements this session is
    dropped with those it no longer has (`findDashboard` gives it as it is now, or nothing). */
export const reshaped = new Set<(id: string) => void>();

/** Remember what this window's own write left (`mine`), and show it. */
export function wrote(id: string, revision: string): void {
	written.set(id, (written.get(id) ?? 0) + 1);
	mine.set(id, revision);
	const shown = dashboards.full[id];
	if (shown) shown.revision = revision;
}

export function own(d: DashboardInfo): void {
	written.set(d.id, (written.get(d.id) ?? 0) + 1);
	put(d);
	if (d.revision) mine.set(d.id, d.revision);
}

export function put(d: DashboardInfo): void {
	dashboards.full[d.id] = d;
	const { placements: _p, ...rest } = d;
	const listed = { ...rest, placements: d.placements.map(({ target: _t, kept: _k, ...p }) => p) } as DashboardInfo;
	keptInto(d);
	dashboards.list = [...dashboards.list.filter((x) => x.id !== d.id), listed].sort((a, b) => a.name.localeCompare(b.name));
	reshaped.forEach((f) => f(d.id));
}

export function forget(id: string): void {
	delete dashboards.full[id];
	dashboards.list = dashboards.list.filter((x) => x.id !== id);
	reshaped.forEach((f) => f(id));
}

// Changed anywhere (another area, a node, an undo): the list and what's shown follow.
onDataChange((c) => {
	if (c.what !== 'dashboards' && c.what !== '*') return;
	const id = dashboardId(c.key as string | undefined);
	const shown = id ? dashboards.full[id] : undefined;
	// This window's own write, whose answer it has already: nothing to read again.
	if (ownChange(c) && c.revision && shown?.revision === c.revision) return;
	// An area widget's editor saved: view state, which each window keeps for the session. Only
	// its revision is taken, when it's the one after what's shown, so the next change isn't
	// refused for it; one that's behind is read again.
	if (c.view && shown && c.revision) {
		if (shown.revision === c.revision) return;
		if (shown.revision === c.was) {
			shown.revision = c.revision;
			if (mine.get(id) === c.was) mine.set(id, c.revision);
			return;
		}
		return void loadDashboard(id);
	}
	if (c.view) return;
	void loadDashboards();
	if (c.what === '*' || !id) for (const d of Object.keys(dashboards.full)) void loadDashboard(d);
	else if (c.action === 'deleted') forget(id);
	else if (dashboards.full[id] || c.action === 'created') void loadDashboard(id);
});
