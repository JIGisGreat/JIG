/* Automations (docs/automation/automations.md), as the engine has them: shared by every Automations
   editor, and followed through `changed` announcements, so a workflow or another tab changing one
   shows at once. Changes made here are undo steps (docs/editors/window/saving-and-undo.md#undo). */

import { clientHeaders, engineCall, onDataChange, report } from '#lib/app/engine.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { engineText, errorText, message, type EngineList, type EngineMessage, type KeptError, type Missing } from '#lib/app/errors.ts';
import { locale, newName, rpt, t } from '#lib/i18n/i18n.svelte.ts';
import type { InterfaceSocket } from '#lib/graph/types.ts';

export type Repeat = 'once' | 'interval' | 'days' | 'cron';
export type FileChange = 'created' | 'changed' | 'deleted';

/** A trigger as stored (docs/automation/triggers.md#kinds). */
export interface Trigger {
	id: string;
	kind: 'schedule' | 'startup' | 'calendar_event' | 'mail_received' | 'file_changed' | 'form_submitted';
	repeat?: Repeat;
	/** once: a local date and time, "2026-10-06T08:00"; a calendar event: "start" or "end". */
	at?: string | null;
	/** interval: every `every` `unit`s from `start`. */
	every?: number;
	unit?: 'minutes' | 'hours' | 'days';
	start?: string | null;
	/** days: Monday is 0. */
	days?: number[];
	times?: string[];
	cron?: string;
	/** "" is the system's. */
	timezone?: string;
	/** A missed time is skipped or run once; missed mail or files skipped or run for each. */
	missed?: 'skip' | 'run_once' | 'run_each';
	/** calendar_event: the calendars it takes by id (any when empty), text its events' titles
	    hold (any when empty), and minutes from their start or end, before when negative. */
	calendars?: string[];
	match?: string;
	offset?: number;
	/** mail_received: the accounts it takes by id (any when empty), the folder (a path, name or
	    role), senders' addresses or domains (any when empty), and text the subject has, or is
	    with `subject_is` (any when empty). */
	accounts?: string[];
	folder?: string;
	from?: string[];
	subject?: string;
	subject_is?: boolean;
	/** file_changed: `folder` too (a path, "" until chosen), how deep into its subfolders (0
	    the folder alone, -1 all), globs separated by commas (any when empty), and which changes. */
	pattern?: string;
	depth?: number;
	changes?: FileChange[];
	/** form_submitted: the sites it takes by id (any when empty), and `match`, text the form's
	    name holds (any when empty). */
	sites?: string[];
}

/** A trigger in words, in the language shown: "weekdays at 08:00". */
export const triggerText = (tr: TriggerInfo) => engineText(tr.text, tr.said, t.engine);

/** An automation's triggers in words, as a sentence starts: "Weekdays at 08:00 and at start-up",
    from its `summary` and `summary_said`. */
export function summaryText(english: string, said?: EngineMessage | EngineList | null): string {
	const text = engineText(english, said, t.engine);
	return text.charAt(0).toLocaleUpperCase(locale()) + text.slice(1);
}

/** A trigger as listed: with its description and when it's due. Times are seconds since 1970. */
export interface TriggerInfo extends Trigger {
	text: string;
	/** `text` as its message (docs/architecture/i18n/engine.md#the-engines-messages). */
	said?: EngineMessage;
	next?: number | null;
	upcoming?: number[];
}

import type { Binding } from '#lib/graph/bindings.ts';
import { newTrigger } from './trigger-choices.ts';

export type { Binding };

export interface HistoryEntry {
	run?: string;
	at?: number;
	status: 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled' | 'skipped' | 'missed';
	trigger?: string;
	duration_ms?: number | null;
	error?: string;
	error_said?: EngineMessage | null;
}

/** How a run's status is shown: its icon, its words, and its tone (`ae-tone-*`). */
export const RUN_STATUS: Record<HistoryEntry['status'], { icon: string; label: string; tone: string }> = {
	queued: { icon: 'lucide:clock', get label() { return t('Waiting'); }, tone: 'muted' },
	running: { icon: 'lucide:loader', get label() { return t('Running'); }, tone: 'primary' },
	succeeded: { icon: 'lucide:check', get label() { return t('Succeeded'); }, tone: 'success' },
	failed: { icon: 'lucide:circle-alert', get label() { return t('Failed'); }, tone: 'error' },
	cancelled: { icon: 'lucide:circle-slash', get label() { return t('Cancelled'); }, tone: 'muted' },
	skipped: { icon: 'lucide:skip-forward', get label() { return t("Skipped: the last run hadn't finished"); }, tone: 'muted' },
	missed: { icon: 'lucide:moon', get label() { return t("Missed: JIG wasn't running"); }, tone: 'muted' }
};

export interface Automation {
	id: string;
	name: string;
	description: string;
	enabled: boolean;
	/** Made off for having nothing to run, and never switched since: given something to run, it
	    turns itself on (docs/automation/automations.md#runs). */
	awaiting_run?: boolean;
	/** A workflow asset, or an agent with a message (docs/automation/automations.md#shape). */
	run: { workflow?: string; agent?: string; message?: string; chat?: boolean };
	inputs: Record<string, Binding>;
	triggers: TriggerInfo[];
	overlap: 'skip' | 'queue';
	notify: 'never' | 'failures' | 'always';
	/** The project its runs run in, a key; null for none (docs/library/projects.md#runs-carry-their-project). */
	project: string | null;
	/** The triggers in words: "Weekdays at 08:00 and at start-up", and as their messages. */
	summary: string;
	summary_said?: EngineMessage | EngineList;
	/** What it runs, or why it can't. */
	target: ({ key: string; name?: string; workflow?: { id: string; name: string }; inputs?: InterfaceSocket[] } & Missing) | null;
	next: number | null;
	last: HistoryEntry | null;
	history: HistoryEntry[];
}

/** The fields an automation is saved with. */
export type AutomationDoc = Pick<Automation, 'id' | 'name' | 'description' | 'enabled' | 'awaiting_run' | 'run' | 'inputs' | 'overlap' | 'notify' | 'project'> & {
	triggers: Trigger[];
};

export interface EventField {
	id: string;
	name: string;
	description: string;
}

export const automations = $state<{
	list: Automation[];
	broken: ({ id: string } & KeptError)[];
	/** The system's time zone, which triggers use unless they name one. */
	timezone: string;
	/** Event data each trigger kind carries, for From trigger inputs. */
	events: Record<string, EventField[]>;
	loaded: boolean;
}>({ list: [], broken: [], timezone: '', events: {}, loaded: false });

export const findAutomation = (id: string | null | undefined) => automations.list.find((a) => a.id === id);

/** The saved fields of an automation as listed. */
export function docOf(a: Automation): AutomationDoc {
	const { id, name, description, enabled, awaiting_run, run, inputs, overlap, notify, project } = $state.snapshot(a) as Automation;
	const triggers = ($state.snapshot(a.triggers) as TriggerInfo[]).map(({ text: _t, said: _s, next: _n, upcoming: _u, ...rest }) => rest);
	return { id, name, description, enabled, awaiting_run: awaiting_run ?? false, run, inputs, triggers, overlap, notify, project: project ?? null };
}

let loading: Promise<void> | null = null;

export function loadAutomations(): Promise<void> {
	loading ??= (async () => {
		try {
			const res = await fetch('/api/automations');
			if (!res.ok) throw new Error(`engine responded ${res.status}`);
			const body = await res.json();
			automations.list = body.automations;
			// Writes still under way are shown over what's read.
			for (const [id, w] of writing) {
				const a = findAutomation(id);
				if (a) show(a, w.shown);
			}
			automations.broken = body.broken;
			automations.timezone = body.timezone;
			automations.events = body.events;
		} catch (e) {
			report('error', rpt("Couldn't load the automations: {error}", { error: message(e) }));
		} finally {
			automations.loaded = true;
			loading = null;
		}
	})();
	return loading;
}

async function call(method: string, path: string, body?: unknown, quiet = false): Promise<Automation | null> {
	return engineCall<Automation>(method, path, body, { quiet, record: 'automations' });
}

function put(a: Automation): void {
	const i = automations.list.findIndex((x) => x.id === a.id);
	if (i >= 0) automations.list[i] = a;
	else automations.list = [...automations.list, a].sort((x, y) => x.name.localeCompare(y.name));
}

const url = (id: string) => `/api/automations/${encodeURIComponent(id)}`;

/** What a new automation is made from: triggers get their ids from the engine. */
export type NewAutomation = Partial<Omit<AutomationDoc, 'triggers'>> & { triggers?: Omit<Trigger, 'id'>[] };

/** A new automation; undoing deletes it. */
export async function createAutomation(doc: NewAutomation): Promise<Automation | null> {
	const made = await call('POST', '/api/automations', doc);
	if (!made) return null;
	put(made);
	const saved = docOf(made);
	history.push({
		name: t('New Automation'),
		undo: async () => void (await removeQuietly(saved.id)),
		redo: async () => void (await recreate(saved))
	});
	return made;
}

/** A new automation, every day, to be given its workflow: the Automations editor's New and the
    File › Add › Automation. */
export const newAutomation = (): Promise<Automation | null> =>
	createAutomation({ name: newName('Automation'), triggers: [newTrigger('schedule', 'days')] });

async function recreate(doc: AutomationDoc): Promise<void> {
	const made = await call('POST', '/api/automations', doc);
	if (!made) throw new Error(rpt("couldn't bring back “{name}”", { name: doc.name }));
	put(made);
}

async function removeQuietly(id: string): Promise<void> {
	const res = await fetch(url(id), { method: 'DELETE', headers: clientHeaders });
	if (!res.ok && res.status !== 404) throw new Error(`engine responded ${res.status}`);
	automations.list = automations.list.filter((a) => a.id !== id);
}

/** Change an automation's fields; one undo step named `name` ("Change Triggers"). When the
    engine's answer turned it on as well (given something to run), the step puts Enabled back
    too, so undo and redo leave it exactly as it was. */
export async function updateAutomation(id: string, changes: Partial<AutomationDoc>, name = t('Change Automation')): Promise<boolean> {
	const a = findAutomation(id);
	if (!a) return false;
	const before = docOf(a);
	const keys = Object.keys(changes) as (keyof AutomationDoc)[];
	const into = history.into;
	const after = await write(id, changes);
	if (!after) return false;
	// What the engine changed besides: Enabled, and whether it was still waiting to be given something.
	const also: Partial<AutomationDoc> = {};
	if (after.enabled !== before.enabled && !('enabled' in changes)) also.enabled = after.enabled;
	if ((after.awaiting_run ?? false) !== before.awaiting_run && !('awaiting_run' in changes)) also.awaiting_run = after.awaiting_run ?? false;
	keys.push(...(Object.keys(also) as (keyof AutomationDoc)[]));
	const done = { ...changes, ...also };
	const was = Object.fromEntries(keys.map((k) => [k, before[k]])) as Partial<AutomationDoc>;
	history.push({
		name,
		undo: async () => void (await apply(id, was)),
		redo: async () => void (await apply(id, done))
	}, into);
	return true;
}

async function apply(id: string, changes: Partial<AutomationDoc>): Promise<void> {
	if (!(await write(id, changes))) throw new Error(rpt("the engine didn't take the change"));
}

// Each automation's writes, sent one at a time in the order they're made, and what they change,
// shown at once: the sidebar builds a change from what's shown, so one made before the last has
// landed (a field typed after another) keeps it rather than sending it back as it was (H78).
const writing = new Map<string, { sent: Promise<unknown>; count: number; shown: Partial<AutomationDoc>; failed: boolean }>();

function show(a: Automation, changes: Partial<AutomationDoc>): void {
	const { triggers, ...rest } = changes;
	Object.assign(a, rest);
	// A trigger keeps its words until the engine's answer brings them again.
	if (triggers) a.triggers = triggers.map((tr) => ({ ...(a.triggers.find((o) => o.id && o.id === tr.id) ?? { text: '' }), ...tr }) as TriggerInfo);
}

/** The engine's answer to the change, or null when it was refused. */
async function write(id: string, changes: Partial<AutomationDoc>): Promise<Automation | null> {
	let w = writing.get(id);
	if (!w) writing.set(id, (w = { sent: Promise.resolve(), count: 0, shown: {}, failed: false }));
	const a = findAutomation(id);
	if (a) show(a, changes);
	Object.assign(w.shown, changes);
	w.count++;
	const sent = w.sent.then(() => call('PATCH', url(id), changes));
	w.sent = sent;
	const changed = await sent;
	if (!changed) w.failed = true;
	// The last answer is the automation as every write left it; one that failed, read again.
	if (--w.count === 0) {
		writing.delete(id);
		if (w.failed) void loadAutomations();
		else if (changed) put(changed);
	}
	return changed;
}

/** Delete an automation; undoing brings it back, with the same id. */
export async function deleteAutomation(id: string): Promise<void> {
	const a = findAutomation(id);
	if (!a) return;
	const saved = docOf(a);
	const into = history.into;
	try {
		await removeQuietly(id);
	} catch (e) {
		report('error', rpt("Couldn't delete “{name}”: {error}", { name: a.name, error: message(e) }));
		return;
	}
	history.push({
		name: t('Delete Automation'),
		deletes: true,
		undo: async () => void (await recreate(saved)),
		redo: async () => void (await removeQuietly(saved.id))
	}, into);
}

/** Enable or disable several, one undo step. */
export const enableAutomations = (ids: string[], enabled: boolean) =>
	history.together(enabled ? t('Enable Automations') : t('Disable Automations'), () =>
		Promise.all(ids.filter((id) => findAutomation(id)?.enabled !== enabled).map((id) => updateAutomation(id, { enabled })))
	);

/** Delete several, one undo step. */
export const deleteAutomations = (ids: string[]) => history.together(t('Delete Automations'), () => Promise.all(ids.map(deleteAutomation)));

/** A copy, disabled so it doesn't fire twice until it's changed. */
export async function duplicateAutomation(id: string): Promise<Automation | null> {
	const a = findAutomation(id);
	if (!a) return null;
	const { id: _, ...doc } = docOf(a);
	return createAutomation({
		...doc,
		name: newName('{name} copy', { name: a.name }),
		enabled: false,
		awaiting_run: false,
		triggers: doc.triggers.map(({ id: _t, ...rest }) => rest)
	});
}

/** Run Now: an interactive run, enabled or not. A run isn't an undo step. */
export async function runAutomation(id: string): Promise<void> {
	const a = findAutomation(id);
	const res = (await engineCall('POST', `${url(id)}/run`)) as unknown as ({ run: string | null; skipped?: string; skipped_said?: EngineMessage } & KeptError) | null;
	const why = res?.skipped ? engineText(res.skipped, res.skipped_said) : errorText(res, rpt.engine);
	if (res && !res.run) report('error', rpt("“{name}” couldn't run: {error}", { name: a?.name ?? id, error: why }));
}

let pending: ReturnType<typeof setTimeout> | undefined;

onDataChange((c) => {
	if (!automations.loaded || (c.what !== 'automations' && c.what !== '*' && c.what !== 'workflow')) return;
	// Runs report often; a workflow saved or deleted changes what an automation runs.
	clearTimeout(pending);
	pending = setTimeout(() => void loadAutomations(), 150);
});
