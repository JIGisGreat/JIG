/* Wires carried (docs/editors/dashboard/wiring.md#wires): while a dashboard is shown, what's wired
   between its placements happens. A value reaches the inputs bound to it as it changes,
   converted as bindings are: a form's fields and a widget's parameters show it over their own
   values (`wiredInputs`). What it runs waits for typing to settle: a widget's data sources that
   run by themselves, run again, and an area widget's editor given it as the editor would set it
   (`setInput`). An event does what its actions say, the values it sends first, and each thing
   it reaches runs once, the runs it starts carrying that on when they finish. Runs go through
   the placements' own (`runForm`, a widget's data sources), so the queue and the log name the
   dashboard and the placement.

   A value an event sends lasts the session, kept here by `<dashboard id>/<placement id>`, until
   the viewer types over it or the placement goes; a bound input takes its wire's. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { untrack } from 'svelte';
import { editorInputs, readOutput, runAreaAction, setInput } from '#lib/app/editor-sockets.ts';
import type { Binding } from '#lib/graph/bindings.ts';
import { dropScopes, findLayout, fired, WidgetInstance, type Starter } from '#lib/editors/layout/layouts.svelte.ts';
import { convert, empty } from '#lib/editors/layout/values.ts';
import { coerced } from '#lib/editors/layout/coerce.ts';
import { sourceKey } from '#lib/editors/layout/layout-types.ts';
import { shownEditor, widgetEditor } from './area-widgets.svelte.ts';
import { findDashboard, reshaped, results, runEnded, runForm, tagged, type Placement } from './dashboards.svelte.ts';
import { isArea, isWidget, placementTitle } from './grid-placing.ts';
import { paramValue } from './params.svelte.ts';
import { onEvent, type WireAction } from './wires.ts';
import { engineCall, onDataChange } from '#lib/app/engine.svelte.ts';
import { engineText, type EngineMessage } from '#lib/app/errors.ts';
import { LoopGuard } from './loop-guard.ts';
import { toast } from '#lib/state/toast.svelte.ts';
import { unowned } from '#lib/utils/unowned.svelte.ts';
import { socketType } from '#lib/graph/registry.svelte.ts';
import { logicSockets } from './placement-sockets.ts';
import { logicValues } from './wiring-logic.ts';
// The editors that show content say how, before a wire gives them any.
import './editor-content.ts';

/** How long a changed value waits for typing to settle before it runs anything (ms). */
const SETTLE_MS = 400;

/** Values sent by events, by placement. */
const sent = $state<Record<string, Record<string, unknown>>>({});

const keyOf = (d: string, p: string) => `${d}/${p}`;

/** Each dashboard's placements by id, made once per list. */
const indexed = new WeakMap<Placement[], Map<string, Placement>>();

function placementOf(d: string, pid: string): Placement | undefined {
	const list = findDashboard(d)?.placements;
	if (!list) return undefined;
	let by = indexed.get(list);
	if (!by) indexed.set(list, (by = new Map(list.map((p) => [p.id, p]))));
	return by.get(pid);
}

/** What a form has typed and not saved yet, by placement, so a run an event starts has it. */
export const typing = new Map<string, () => Record<string, unknown> | undefined>();

// ── Sockets ──────────────────────────────────────────────────────────────────

function inputType(d: string, p: Placement, input: string): string {
	if (isArea(p)) {
		const e = shownEditor(d, p);
		return (e && editorInputs(e.type, e.spaces[e.type]).find((x) => x.id === input)?.type) || 'any';
	}
	if (isWidget(p)) return findLayout(p.source)?.parameters.find((x) => x.id === input)?.type ?? 'any';
	return p.target?.inputs?.find((s) => s.id === input)?.type ?? 'any';
}

/** One of a placement's or a logic node's outputs now, or undefined when it gives nothing. */
export function outputOf(d: string, pid: string, output: string): unknown {
	const p = placementOf(d, pid);
	if (!p) return logicOf(d).get(pid)?.[output] ?? undefined;
	if (isArea(p)) {
		const e = shownEditor(d, p);
		return (e && readOutput(e.spaces, e.type, output)) ?? undefined;
	}
	if (isWidget(p)) {
		const inst = placementInstance(d, pid);
		const o = inst.def?.outputs.find((x) => x.id === output);
		return o?.value ? (convert(inst.value(o.value), o.type) ?? undefined) : undefined;
	}
	return results[keyOf(d, pid)]?.outputs?.[output] ?? undefined;
}

/** Whether a binding is a wire: to another placement's output or a parameter of the dashboard. */
const isWire = (b: Binding) => b.kind === 'placement' || b.kind === 'param';

/** A binding's or a sent value's value, converted to the input's type; undefined for nothing. */
function valueFor(d: string, p: Placement, input: string, b: Binding | undefined): unknown {
	const v =
		b?.kind === 'placement' ? outputOf(d, b.placement ?? '', b.output ?? '')
		: b?.kind === 'param' ? paramValue(d, b.param ?? '')
		: b?.kind === 'static' ? b.value
		: undefined;
	return v === undefined || v === null ? undefined : convert(v, inputType(d, p, input));
}

/** What wires give a form's or a widget's inputs, over its own values: an input bound to another
    placement's output that output now, or to a parameter its value, else what an event sent it. Worked out once per change,
    so a chain of placements is followed once, not again from each. */
export function wiredInputs(d: string, pid: string): Record<string, unknown> {
	const key = keyOf(d, pid);
	let w = wired.get(key);
	if (!w) wired.set(key, (w = unowned(() => new Wired(d, pid))));
	return w.inputs;
}

class Wired {
	readonly inputs = $derived.by(() => inputsNow(this.d, this.pid));
	constructor(
		private readonly d: string,
		private readonly pid: string
	) {}
}

const wired = new Map<string, Wired>();

function inputsNow(d: string, pid: string): Record<string, unknown> {
	const p = placementOf(d, pid);
	if (!p) return {};
	const key = keyOf(d, pid);
	const out: Record<string, unknown> = { ...sent[key] };
	for (const [i, b] of Object.entries(p.bindings ?? {})) {
		if (!isWire(b)) continue;
		const v = valueFor(d, p, i, b);
		out[i] = v === undefined ? empty(inputType(d, p, i)) : v;
	}
	return out;
}

/** The viewer typed in a form's field: what an event sent it is theirs now. */
export function typedOver(d: string, pid: string, input: string): void {
	const s = sent[keyOf(d, pid)];
	if (s && input in s) delete s[input];
}

// ── Logic nodes ──────────────────────────────────────────────────────────────

/** Each logic node's outputs on a dashboard, worked out once per change, in order. */
class Logic {
	readonly values = $derived.by(() => logicNow(this.d));
	constructor(private readonly d: string) {}
}

const logics = new Map<string, Logic>();

function logicOf(d: string): Map<string, Record<string, unknown>> {
	let l = logics.get(d);
	if (!l) logics.set(d, (l = unowned(() => new Logic(d))));
	return l.values;
}

function logicNow(d: string): Map<string, Record<string, unknown>> {
	const nodes = findDashboard(d)?.logic ?? [];
	if (!nodes.length) return new Map();
	const ids = new Set(nodes.map((n) => n.id));
	const sockets = new Map(nodes.map((n) => [n.id, logicSockets(n).inputs]));
	return logicValues(nodes, (n) => sockets.get(n.id)!.map((s) => s.id), (n, id, up) => {
		const s = sockets.get(n.id)!.find((x) => x.id === id)!;
		const b = n.bindings?.[id];
		const from = b?.placement ?? '';
		const v =
			// A placement that's gone gives nothing: `outputOf` would read the logic being worked out.
			b?.kind === 'placement' ? (ids.has(from) ? up.get(from)?.[b.output ?? ''] : placementOf(d, from) ? outputOf(d, from, b.output ?? '') : undefined)
			: b?.kind === 'param' ? paramValue(d, b.param ?? '')
			: (n.values?.[id] ?? s.default);
		// As the engine's node runs: what can't be a number stays as it was, and Compare gives nothing;
		// text is Python's (`True`, `['a']`), as a run's would be.
		const raw = v ?? socketType(s.type).default;
		return coerced(raw, s.type);
	});
}

// ── A widget placed ──────────────────────────────────────────────────────────

const instances = new Map<string, WidgetInstance>();

/** A placed widget's instance, shared by every area showing the placement and by its wires: its
    parameters its values with what wires give over them, its runs through the placement. */
export function placementInstance(d: string, pid: string): WidgetInstance {
	const key = keyOf(d, pid);
	let inst = instances.get(key);
	if (inst) return inst;
	const p = () => placementOf(d, pid);
	const starter: Starter = (source, inputs, manual, path) => ({
		path: `/api/dashboards/${d}/placements/${pid}/run`,
		body: { inputs, manual, source, ...(path?.length ? { path } : {}) },
		place: { key, name: ((q) => (q ? placementTitle(q) : t('Widget')))(p()) }
	});
	inst = new WidgetInstance(() => findLayout(p()?.source), () => ({ ...p()?.values, ...wiredInputs(d, pid) }), key, () => starter);
	instances.set(key, inst);
	return inst;
}

/** A widget's data sources that run by themselves, again: what they read changed. */
function rerun(d: string, pid: string, c: Cascade): void {
	const inst = placementInstance(d, pid);
	const sources = (inst.def?.sources ?? []).filter((s) => s.update !== 'manual' && sourceKey(s));
	tagged(c, () => sources.forEach((s) => void inst.run(s.id, c.manual, true)));
}

// What's kept for a placement goes with it, or with its dashboard.
reshaped.add((d) => {
	const has = new Set(findDashboard(d)?.placements.map((p) => p.id));
	// A placement's scope, or one inside it (a widget in a widget): `<dashboard>/<placement>[/…]`.
	const gone = (key: string) => key.startsWith(`${d}/`) && !has.has(key.slice(d.length + 1).split('/')[0]);
	for (const key of [...wired.keys()]) if (gone(key)) wired.delete(key);
	for (const key of [...instances.keys()]) if (gone(key)) instances.delete(key);
	for (const key of Object.keys(sent)) if (gone(key)) delete sent[key];
	dropScopes(gone);
});

// ── Values ───────────────────────────────────────────────────────────────────

/** Values reached a placement's inputs and settled: an area widget's editor is given them, and a
    widget runs what reads them. A form reads them when it runs. */
function reached(d: string, p: Placement, values: Record<string, unknown>, c: Cascade): void {
	if (isArea(p)) {
		const e = widgetEditor(d, p);
		for (const [i, v] of Object.entries(values)) if (v !== undefined) setInput(e.spaces, e.type, i, v);
	} else if (isWidget(p)) rerun(d, p.id, c);
}

/** Follow a shown dashboard's bindings into what they run: an area widget's editor is given
    each value's first at once, and a change once it has settled. */
function carry(d: string): () => void {
	const last = new Map<string, string>();
	const timers = new Map<string, ReturnType<typeof setTimeout>>();
	const waiting = new Map<string, Set<string>>();
	const guard = new LoopGuard();
	// The wire that makes the saved wiring loop, once an interface changed to make one: nothing
	// runs by a value until it's fixed.
	let looping = '';

	async function recheck() {
		const found = await engineCall<{ loop: string | null; loop_said: EngineMessage | null }>('GET', `/api/dashboards/${encodeURIComponent(d)}/wires`, undefined, {
			quiet: true
		}).catch(() => null);
		const was = looping;
		looping = found?.loop ? engineText(found.loop, found.loop_said) : '';
		if (looping && looping !== was) toast.error(t('This dashboard\'s wires loop, so values stop running anything: {wire}', { wire: looping }));
	}
	void recheck();
	const stopListening = onDataChange((c) => {
		if (['layouts', 'assets', 'workflow', 'dashboards', '*'].includes(c.what)) void recheck();
	});

	function settle(pid: string) {
		timers.delete(pid);
		const inputs = waiting.get(pid) ?? new Set();
		waiting.delete(pid);
		const p = placementOf(d, pid);
		const bindings = p?.bindings ?? {};
		if (!p) return;
		const now = Object.fromEntries([...inputs].filter((i) => bindings[i]).map((i) => [i, valueFor(d, p, i, bindings[i])]));
		// Wiring that reads its own result, made by an interface that changed, is cut at once; one
		// the engine can't see is stopped after a few runs.
		if (looping) return;
		const allowed = guard.allow(pid, Date.now());
		if (allowed !== true) {
			if (allowed === 'stopped') toast.error(t('A wire on this dashboard runs in a loop, so it was stopped. Open the dashboard again after fixing it.'));
			return;
		}
		reached(d, p, now, { seen: new Set(), manual: false });
	}

	$effect(() => {
		const changed = new Set<string>();
		for (const p of findDashboard(d)?.placements ?? []) {
			// A form reads its inputs when it runs.
			if (!isArea(p) && !isWidget(p)) continue;
			for (const [i, b] of Object.entries(p.bindings ?? {})) {
				if (!isWire(b)) continue;
				const v = valueFor(d, p, i, b);
				const k = `${p.id}\n${i}`;
				const now = JSON.stringify(v) ?? '';
				const was = last.get(k);
				last.set(k, now);
				if (was === now) continue;
				if (was !== undefined) {
					changed.add(p.id);
					if (!waiting.has(p.id)) waiting.set(p.id, new Set());
					waiting.get(p.id)?.add(i);
				} else if (isArea(p)) untrack(() => reached(d, p, { [i]: v }, { seen: new Set(), manual: false }));
			}
		}
		for (const pid of changed) {
			clearTimeout(timers.get(pid));
			timers.set(pid, setTimeout(() => settle(pid), SETTLE_MS));
		}
	});

	return () => {
		timers.forEach(clearTimeout);
		stopListening();
	};
}

const watching = new Map<string, { n: number; stop: () => void }>();

/** Carry a dashboard's wires while it's shown, once however many areas show it: call from an
    `$effect`, which the returned function ends. */
export function carryWires(d: string): () => void {
	const w = watching.get(d);
	if (w) w.n++;
	else watching.set(d, { n: 1, stop: $effect.root(() => carry(d)) });
	return () => {
		const x = watching.get(d);
		if (!x || --x.n > 0) return;
		x.stop();
		watching.delete(d);
	};
}

// ── Events ───────────────────────────────────────────────────────────────────

/** One event and what it led to: what's run so far (`<placement>\n<action>`), so each runs once,
    and whether the viewer started it (its runs are by hand). */
interface Cascade {
	seen: Set<string>;
	manual: boolean;
}

/** An event of a placement on a shown dashboard happened: do what its actions say. */
export function happened(d: string, pid: string, event: string, c: Cascade): void {
	const p = placementOf(d, pid);
	if (!p || !watching.has(d)) return;
	const { sends, runs } = onEvent(p.actions ?? [], event);
	const given = new Set<string>();
	for (const a of sends) if (send(d, a)) given.add(a.placement);
	for (const a of runs) {
		const k = `${a.placement}\n${a.do}`;
		if (c.seen.has(k)) continue;
		c.seen.add(k);
		given.delete(a.placement);
		act(d, a.placement, a.do ?? '', c);
	}
	// A widget sent a value, and not refreshed by it, runs what reads its parameters.
	for (const pid of given) {
		const k = `${pid}\nrefresh`;
		const q = placementOf(d, pid);
		if (!q || !isWidget(q) || c.seen.has(k)) continue;
		c.seen.add(k);
		rerun(d, pid, c);
	}
}

/** Send an action's value to its input, read now. */
function send(d: string, a: WireAction): boolean {
	const to = placementOf(d, a.placement);
	if (!to || !a.input) return false;
	const v = valueFor(d, to, a.input, a.value);
	if (isArea(to)) {
		if (v !== undefined) reached(d, to, { [a.input]: v }, { seen: new Set(), manual: false });
		return false;
	}
	const key = keyOf(d, to.id);
	sent[key] ??= {};
	sent[key][a.input] = v ?? empty(inputType(d, to, a.input));
	return true;
}

function act(d: string, pid: string, what: string, c: Cascade): void {
	const p = placementOf(d, pid);
	const shown = findDashboard(d);
	if (!p || !shown) return;
	if (isArea(p)) runAreaAction(`~${d}~${pid}`, what);
	else if (isWidget(p)) {
		const inst = placementInstance(d, pid);
		tagged(c, () => (inst.def?.sources ?? []).filter((s) => sourceKey(s)).forEach((s) => void inst.run(s.id, c.manual, true)));
	} else {
		const inputs = { ...typing.get(keyOf(d, pid))?.(), ...wiredInputs(d, pid) };
		tagged(c, () => void runForm(shown, p, { inputs, manual: c.manual, fresh: true }));
	}
}

// A run finishing is a form's Finished, or a widget's event for its data source.
runEnded.add((key, r, manual, tag) => {
	if (r.status !== 'succeeded') return;
	const [scope, source] = key.split('#');
	const [d, pid, ...deeper] = scope.split('/');
	if (!pid || deeper.length) return;
	const c = (tag as Cascade | undefined) ?? { seen: new Set<string>(), manual };
	if (source === undefined) return happened(d, pid, 'finished', c);
	const p = placementOf(d, pid);
	for (const e of (p && findLayout(p.source)?.events) || []) if (e.source === source) happened(d, pid, e.id, c);
});

// A control's event is the widget's that names it, started by the viewer.
fired.add((scope, component, event) => {
	const [d, pid, ...deeper] = scope.split('/');
	if (!pid || deeper.length) return;
	const p = placementOf(d, pid);
	for (const e of (p && findLayout(p.source)?.events) || []) {
		if (e.component === component && e.event === event) happened(d, pid, e.id, { seen: new Set(), manual: true });
	}
});
