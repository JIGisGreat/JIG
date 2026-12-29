/* The runs of a dashboard's workflow forms and widgets' data sources (./dashboards.svelte.ts). A
   form's last run is kept per placement for the session, so every area showing the dashboard
   shows the same results, and a dashboard shown twice runs its forms once. A form with Keep
   Results on has the engine keep them past it too, read back with the dashboard (`keptInto`). */

import { socketProtocols } from '#lib/app/account/session-key.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { engineText } from '#lib/app/errors.ts';
import { clientHeaders, engine, engineCall } from '#lib/app/engine.svelte.ts';
import { toast } from '#lib/state/toast.svelte.ts';
import type { DashboardInfo, Placement } from './dashboards.svelte.ts';

export interface FormResult {
	run: string | null;
	/** `waiting`: a chat's widget's run the engine kept for the user's Run, `waits` the
	    workflow it would run (docs/editors/chat/widgets.md#what-a-widget-runs). */
	status: 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled' | 'waiting';
	waits?: string;
	outputs: Record<string, unknown> | null;
	error: string | null;
	/** When it was asked for (ms), so a dashboard shown twice runs once. */
	at: number;
	/** What Keep Results kept, not run this session: `at` is when it was kept. */
	kept?: boolean;
}

/** Each form's last run, by `<dashboard id>/<placement id>`. */
export const results = $state<Record<string, FormResult>>({});

const resultKey = (d: string, p: string) => `${d}/${p}`;

export function resultOf(d: DashboardInfo, p: Placement): FormResult | undefined {
	return results[resultKey(d.id, p.id)];
}

/** A dashboard read: what its forms with Keep Results kept, shown for those this session hasn't
    run (docs/editors/dashboard/placements.md#results). */
export function keptInto(d: DashboardInfo): void {
	for (const p of d.placements) {
		const key = resultKey(d.id, p.id);
		if (p.kept && !results[key]) results[key] = { run: null, status: 'succeeded', outputs: p.kept.outputs, error: null, at: p.kept.at * 1000, kept: true };
	}
}

const going = (r: FormResult | undefined) => !!r && (r.status === 'queued' || r.status === 'running');

/** Run a form's workflow. By hand it's an interactive run; by its update mode, a background
    one (docs/graph/execution/run-queue.md#run-priority), skipped while the last is still going or
    when it ran a moment ago. `inputs` go over the saved values (a form being typed in). */
export function runForm(d: DashboardInfo, p: Placement, opts: { inputs?: Record<string, unknown>; manual?: boolean; fresh?: boolean } = {}): Promise<void> {
	const manual = opts.manual ?? true;
	const key = resultKey(d.id, p.id);
	const place = { key, name: p.title || p.target?.name || t('Workflow') };
	return runInto(key, `/api/dashboards/${d.id}/placements/${p.id}/run`, { inputs: opts.inputs ?? {}, manual }, manual, p.every, place, opts.fresh);
}

/** A placement on a dashboard, for the end of its runs by hand: `<dashboard id>/<placement id>`
    and what it's called. */
export interface Place {
	key: string;
	name: string;
}

// ── Runs ending ──────────────────────────────────────────────────────────────

/** Told when a run followed into `results` ends: its key, how, whether it was by hand, and the
    tag it was started under (`tagged`). Wires carry a placement's events from here
    (./carrying.svelte.ts). */
export const runEnded = new Set<(key: string, r: FormResult, manual: boolean, tag: unknown) => void>();

let tagging: unknown = undefined;

/** Start runs under a tag, given back when each ends: the wires' cascade that started them. */
export function tagged(tag: unknown, start: () => void): void {
	const was = tagging;
	tagging = tag;
	try {
		start();
	} finally {
		tagging = was;
	}
}

/** Start a run through `path` (a form's or a widget's data source) and follow it into
    `results[key]`. A run by itself (`manual` false) is skipped while the last is still going, or
    when it ran a moment ago (`every`: its timer, in seconds), so something shown twice runs
    once, unless it's `fresh` (asked for by a wire, with values that changed). A run by hand of a
    `place` says when it ends (Runs by hand, below). */
export async function runInto(key: string, path: string, body: Record<string, unknown>, manual: boolean, every = 300, place?: Place, fresh = false): Promise<void> {
	const last = results[key];
	if (!manual && !fresh && (going(last) || last?.status === 'waiting' || (last && Date.now() - last.at < Math.min(10_000, (every * 1000) / 2)))) return;
	const tag = tagging;
	const told = (r: FormResult) => runEnded.forEach((f) => f(key, r, manual, tag));
	const byHandEnded = manual && place ? byHand(place) : undefined;
	const ended = (r: FormResult) => {
		byHandEnded?.(r);
		told(r);
	};
	const kept = last?.outputs ?? null;
	results[key] = { run: null, status: 'queued', outputs: kept, error: null, at: Date.now() };
	const res = await engineCall<{ run: string | null; waits?: string }>('POST', path, body);
	if (!res) {
		results[key] = { ...results[key], status: 'failed', outputs: null, error: rpt('It couldn’t start: see Info') };
		ended(results[key]);
		return;
	}
	if (res.run === null) {
		results[key] = { ...results[key], status: 'waiting', waits: res.waits ?? '' };
		// A press it held ends saying nothing; the widget says what waits.
		byHandEnded?.(results[key]);
		return;
	}
	results[key] = { ...results[key], run: res.run };
	follow(key, res.run, ended);
}

function follow(key: string, run: string, ended?: (r: FormResult) => void): void {
	const proto = location.protocol === 'https:' ? 'wss' : 'ws';
	const ws = new WebSocket(`${proto}://${location.host}/api/runs/${run}`, socketProtocols());
	const mine = () => results[key]?.run === run;
	// A run that fails without results shows none, not the last run's under its error, and what's
	// wired to them takes nothing (docs/editors/dashboard/dashboards.md#runs-by-hand).
	let gave = false;
	const failed = (r: FormResult) => {
		if (!gave) r.outputs = null;
	};
	ws.onmessage = (m) => {
		if (!mine()) return ws.close();
		const e = JSON.parse(m.data) as Record<string, any>;
		const r = results[key];
		if (e.type === 'run_started') r.status = 'running';
		else if (e.type === 'result') {
			r.outputs = e.outputs ?? {};
			gave = true;
		}
		else if (e.type === 'node_error') r.error = engineText(String(e.message ?? rpt('failed')), e.said);
		else if (e.type === 'done') {
			r.status = e.status;
			if (e.error && !r.error) r.error = engineText(String(e.error.message ?? rpt('failed')), e.error.said);
			if (e.status === 'failed' && !r.error) r.error = rpt('It failed: see Info');
			if (e.status === 'failed') failed(r);
			ended?.(r);
			ended = undefined;
		}
	};
	ws.onclose = () => {
		const r = results[key];
		if (!mine()) {
			// Run again meanwhile: this one ends as if stopped, saying nothing.
			ended?.({ run, status: 'cancelled', outputs: null, error: null, at: 0 });
			return;
		}
		if (going(r)) {
			r.status = 'failed';
			r.error = rpt('Lost connection to the engine during the run');
			failed(r);
		}
		ended?.(r);
	};
}

// ── Runs by hand ─────────────────────────────────────────────────────────────

/* When a placement's runs started by hand (Run, Refresh, a widget's Button) have all ended, a
   toast says how and the placement's outline shows it for a moment
   (docs/editors/dashboard/dashboards.md#runs-by-hand). Runs started together by Refresh All end in
   one toast. Runs a placement starts by itself say nothing. */

/** How a placement's runs by hand just ended, by `<dashboard id>/<placement id>`, while its
    outline shows it. */
export const outcomes = $state<Record<string, { status: 'succeeded' | 'failed'; at: number }>>({});

const OUTLINE_MS = 2500;

interface Together {
	left: number;
	done: number;
	failed: number;
}

interface HandRuns {
	name: string;
	left: number;
	failed: string | null;
	succeeded: boolean;
	together: Together | null;
}

const handRuns = new Map<string, HandRuns>();
let starting: Together | null = null;

/** Start runs by hand that end in one toast for them all: Refresh All. */
export function together(start: () => void): void {
	const tally: Together = { left: 0, done: 0, failed: 0 };
	starting = tally;
	try {
		start();
	} finally {
		starting = null;
	}
}

/** A run by hand of a placement has started: what to call when it ends. */
function byHand(place: Place): (r: FormResult) => void {
	let g = handRuns.get(place.key);
	if (!g) {
		g = { name: place.name, left: 0, failed: null, succeeded: false, together: starting };
		if (starting) starting.left++;
		handRuns.set(place.key, g);
	}
	g.left++;
	const runs = g;
	return (r) => {
		if (r.status === 'failed') runs.failed ??= r.error ?? rpt('It failed');
		else if (r.status === 'succeeded') runs.succeeded = true;
		if (--runs.left === 0) allEnded(place.key, runs);
	};
}

function allEnded(key: string, g: HandRuns): void {
	handRuns.delete(key);
	// Stopped by the user, every one: they know.
	const status = g.failed !== null ? 'failed' : g.succeeded ? 'succeeded' : null;
	if (status) {
		const at = Date.now();
		outcomes[key] = { status, at };
		setTimeout(() => {
			if (outcomes[key]?.at === at) delete outcomes[key];
		}, OUTLINE_MS);
	}
	const tally = g.together;
	if (tally) {
		if (status) tally.done++;
		if (status === 'failed') tally.failed++;
		if (--tally.left > 0 || !tally.done) return;
		if (tally.failed) toast.error(rpt('Refresh All: {failed} of {n} failed', { failed: tally.failed, n: tally.done }));
		else toast.success(rpt('Refresh All finished'));
	} else if (status === 'failed') toast.error(rpt('“{name}” failed: {error}', { name: g.name, error: g.failed ?? '' }));
	else if (status) toast.success(rpt('“{name}” finished', { name: g.name }));
}

/** Stop a form's run, or take it off the queue. */
export function cancelForm(d: DashboardInfo, p: Placement): Promise<void> {
	return cancelResult(resultOf(d, p));
}

/** Stop the run a result follows, or take it off the queue. */
export async function cancelResult(r: FormResult | undefined): Promise<void> {
	if (r?.run && going(r)) await fetch(`/api/runs/${r.run}/cancel`, { method: 'POST', headers: clientHeaders }).catch(() => undefined);
}

export const isGoing = going;

/** Whether a form's run is waiting in the queue behind others. */
export function queuedBehind(r: FormResult | undefined): number {
	if (!r?.run || r.status !== 'queued') return 0;
	return engine.queue.filter((q) => q.id !== r.run && (q.status === 'running' || q.status === 'queued')).length;
}
