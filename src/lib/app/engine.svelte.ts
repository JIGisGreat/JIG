/* The engine's live state for the whole window: its activity log (shown by the Info
   editor) and the run queue (the queue pop-over and the status bar), followed over the
   `/api/events` WebSocket and reconnected if it drops (docs/editors/window/README.md).

   Changes to the user's data are announced there too, whoever made them (this tab, another one,
   or a workflow), and modules refresh from them through `onDataChange`
   (docs/architecture/operations/how-it-works.md#keeping-views-current).

   `report()` adds the editor's own messages to the log and toasts them, like Blender's operator reports. */

import { untrack } from 'svelte';
import { uuid } from '#lib/utils/uuid.ts';
import { toast } from '#lib/state/toast.svelte.ts';
import { ApiError, failure } from './errors.ts';
import { follow, followFetch, writesLanded } from './writes-under-way.ts';
import { writes, wrote } from './writes.svelte.ts';
import { loadAccount, signedOut } from './account/account.svelte.ts';
import { sendSessionKey, socketProtocols } from './account/session-key.ts';

export type { Cause, LogEntry, LogLevel, LogOutput, Reminder } from './log-entry.ts';
import type { LogEntry, LogLevel, Reminder } from './log-entry.ts';

export { sourceText, type RunSource } from './run-source.ts';
export type { CacheMode, QueueRun, QueueStatus } from './queue-run.ts';
import type { QueueRun, QueueStatus } from './queue-run.ts';
import type { DataChange } from './data-change.ts';
import type { WindowEvent } from './openers.ts';
export type { DataChange } from './data-change.ts';

/** This tab, as the engine knows it, and its window's project (`project.svelte.ts` sets those
    headers): sent with requests that change data, so this tab can tell its own changes apart. */
export const CLIENT_ID = uuid();
export const clientHeaders: Record<string, string> = { 'x-jig-client': CLIENT_ID };

/** The change was made here, by this tab. */
export const mine = (c: DataChange) => c.by?.kind === 'user' && c.by.client === CLIENT_ID;

const changeListeners = new Set<(c: DataChange) => void>();

/** Call `fn` for every change to the user's data. Returns a function that stops it. */
export function onDataChange(fn: (c: DataChange) => void): () => void {
	changeListeners.add(fn);
	return () => changeListeners.delete(fn);
}

const changed = (c: DataChange) => heard(changeListeners, c);

const MAX_LOG = 2000;

export const engine = $state<{
	connected: boolean;
	version: string;
	// `git describe`'s name for it, or '' (docs/architecture/deployment/running.md#version)
	build: string;
	// where JIG's source is, or '' when none is built in (docs/library/sites/README.md)
	source: string;
	max_count?: number; // the most runs one Run queues (docs/graph/execution/run-queue.md)
	log: LogEntry[];
	queue: QueueRun[];
	offline: string[]; // the servers syncs can't reach while it appears offline (status-bar.md#offline)
}>({ connected: false, version: '', build: '', source: '', log: [], queue: [], offline: [] });

let socket: WebSocket | null = null;
// The code the engine closes a socket with when its session ends (gate.py).
const SIGNED_OUT = 4401;
let retry = 0;
let local = 0;

type EngineEntry = Omit<LogEntry, 'key'> & { seq: number };
type Message =
	| { type: 'hello'; log: EngineEntry[]; queue: QueueRun[]; offline?: string[] }
	| { type: 'offline'; hosts: string[] }
	| { type: 'log'; entry: EngineEntry }
	| { type: 'log_cleared' }
	/** One entry of the security log, as it happens: sent to a browser's session alone
	    (docs/architecture/safeguards/automated-attacks.md#the-security-log). */
	| { type: 'security'; entry: Omit<LogEntry, 'key'> }
	| { type: 'queue'; runs: QueueRun[] }
	| ({ type: 'changed' } & DataChange)
	/** What a workflow shows, tells or plays (docs/architecture/operations/window.md#show, #notify,
	    #play-sound). */
	| WindowEvent;

let connectedBefore = false;

const fromEngine = ({ seq, ...e }: EngineEntry): LogEntry => ({ ...e, key: `e${seq}` });

/** The engine's entries come in bursts (an import removed logs each deletion), so they're added
    together at most every LOG_BATCH ms, and what shows the log works it out once a burst (H133). */
let arriving: LogEntry[] = [];
let landing: ReturnType<typeof setTimeout> | undefined;
const LOG_BATCH = 50;

/** Add entries to the log, after any of the engine's still arriving. */
function append(entries: LogEntry[]): void {
	const log = [...engine.log, ...arriving, ...entries];
	dropArriving();
	engine.log = log.length > MAX_LOG ? log.slice(log.length - MAX_LOG) : log;
}

function dropArriving(): void {
	arriving = [];
	clearTimeout(landing);
	landing = undefined;
}

function receive(m: Message): void {
	switch (m.type) {
		case 'hello': {
			// The engine's entries replace ours (it may have restarted); the editor's stay.
			dropArriving();
			const mine = engine.log.filter((e) => e.key.startsWith('l'));
			engine.log = [...m.log.map(fromEngine), ...mine].sort((a, b) => a.time - b.time);
			engine.queue = m.queue;
			engine.offline = m.offline ?? [];
			// Anything may have changed while we weren't listening.
			if (connectedBefore) changed({ what: '*' });
			connectedBefore = true;
			break;
		}
		case 'log': {
			const entry = fromEngine(m.entry);
			arriving.push(entry);
			landing ??= setTimeout(() => append([]), LOG_BATCH);
			if (entry.notify) notify(entry);
			break;
		}
		case 'offline': engine.offline = m.hosts; break;
		case 'security':
			heard(securityListeners, { ...m.entry, key: `sl${local++}` });
			break;
		case 'log_cleared':
			dropArriving();
			engine.log = engine.log.filter((e) => e.key.startsWith('l'));
			break;
		case 'queue': {
			const before = new Map(engine.queue.map((r) => [r.id, r.status]));
			engine.queue = m.runs;
			for (const r of m.runs) if (ended(r.status) && !ended(before.get(r.id) ?? 'queued')) heard(endListeners, r);
			break;
		}
		case 'changed': {
			const { type: _, ...change } = m;
			changed(change);
			break;
		}
		case 'show':
		case 'notify':
		case 'sound':
		case 'media':
			// Sent to every window; each listener acts on this one's.
			heard(windowListeners, m);
			break;
	}
}

const ended = (s: QueueStatus) => s === 'succeeded' || s === 'failed';

const endListeners = new Set<(r: QueueRun) => void>();
const noticeListeners = new Set<(e: LogEntry) => void>();
const securityListeners = new Set<(e: LogEntry) => void>();
const reminderListeners = new Set<(r: Reminder) => void>();
const windowListeners = new Set<(m: WindowEvent) => void>();

/** Call `fn` for each run that finishes or fails from now on. Returns a function that stops it. */
export function onRunEnded(fn: (r: QueueRun) => void): () => void {
	endListeners.add(fn);
	return () => endListeners.delete(fn);
}

/** Call `fn` for each entry the engine asks to show (`notify`), questions aside. */
export function onNotice(fn: (e: LogEntry) => void): () => void {
	noticeListeners.add(fn);
	return () => noticeListeners.delete(fn);
}

/** Call `fn` for each entry the engine adds to its security log from now on (it's in no other
    log). Returns a function that stops it. */
export function onSecurity(fn: (e: LogEntry) => void): () => void {
	securityListeners.add(fn);
	return () => securityListeners.delete(fn);
}

/** Call `fn` for each calendar reminder the engine gives from now on. */
export function onReminder(fn: (r: Reminder) => void): () => void {
	reminderListeners.add(fn);
	return () => reminderListeners.delete(fn);
}

/** Call `fn` for each thing a workflow shows, tells or plays, in any window (`show.ts`, `tray/`,
    `sounds/events.ts`, `playing-media.svelte.ts`). */
export function onWindowEvent(fn: (m: WindowEvent) => void): () => void {
	windowListeners.add(fn);
	return () => windowListeners.delete(fn);
}

/** Tell each listener, one failing not stopping the rest. */
function heard<T>(listeners: Set<(x: T) => void>, x: T): void {
	for (const fn of listeners) {
		try {
			fn(x);
		} catch (e) {
			console.error(e);
		}
	}
}

/** An entry the engine asked to show as a toast: runs nobody was watching. */
function notify(e: LogEntry): void {
	// Questions get their own toast, with Review (`chats.svelte.ts`), and reminders theirs,
	// with Open (`calendar/reminders.svelte.ts`).
	if (e.approval) return;
	if (e.reminder) return heard(reminderListeners, e.reminder);
	heard(noticeListeners, e);
	const ms = e.level === 'error' ? 10000 : 5000;
	if (e.level === 'error') toast.error(e.message, ms);
	else if (e.level === 'warning') toast.warning(e.message, ms);
	else if (e.outcome === 'succeeded') toast.success(e.message, ms);
	else toast.info(e.message, ms);
}

/** Tell the engine this tab is the one used most recently, which an automation's Play Media
    plays in (docs/architecture/operations/window.md#play-media): when it's focused, or first
    clicked or typed in since it lost focus. Opening counts too, on the engine's side. */
let unused = false;
let watchingUse = false;
function used(): void {
	unused = false;
	if (socket?.readyState === WebSocket.OPEN) socket.send('{"type":"used"}');
}
function watchUse(): void {
	window.addEventListener('focus', used);
	window.addEventListener('blur', () => (unused = true));
	for (const type of ['pointerdown', 'keydown'] as const) {
		window.addEventListener(type, () => unused && used(), { capture: true, passive: true });
	}
}

/** Follow the engine's log and queue. Safe to call more than once. */
export function connectEvents(): void {
	if (socket) return;
	if (!watchingUse) {
		watchingUse = true;
		watchUse();
	}
	const proto = location.protocol === 'https:' ? 'wss' : 'ws';
	// As this tab, so what its runs show comes to it.
	const ws = new WebSocket(`${proto}://${location.host}/api/events?client=${CLIENT_ID}`, socketProtocols());
	socket = ws;
	ws.onopen = () => {
		engine.connected = true;
		retry = 0;
		for (const [type, body] of said) sayToEngine(type, body);
		// The engine may have restarted, its secrets locked again.
		loadAccount();
		fetch('/api/health')
			.then((r) => r.json())
			.then((h) => {
				engine.version = h.version ?? '';
				engine.build = h.build ?? '';
				engine.source = h.source ?? '';
				engine.max_count = h.max_count;
			})
			.catch(() => undefined);
	};
	ws.onmessage = (m) => receive(JSON.parse(m.data));
	ws.onclose = (e) => {
		if (socket !== ws) return;
		socket = null;
		engine.connected = false;
		// Signed out: sign-in shows, and connects again once signed in.
		if (e.code === SIGNED_OUT) return signedOut();
		// Back off up to 10 s between attempts while the engine is away.
		retry = Math.min(retry + 1, 10);
		setTimeout(connectEvents, retry * 1000);
	};
}

/** What this window tells the engine on its events socket, each in place of the last of its
    type: what it shows, to watch (`watched.ts`), the workflows it has open with unsaved changes
    (`unsaved`, docs/ai/building-workflows.md#open-workflows) and its Containers editors
    (`containers`). Said again on reconnecting: the engine forgets a window's with its socket. */
const said = new Map<'watch' | 'unsaved' | 'containers', object>();

export function sayToEngine(type: 'watch' | 'unsaved' | 'containers', body: object): void {
	said.set(type, body);
	if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ type, ...body }));
}

/** Add an editor message to the log and show it as a toast (errors and warnings stay longer). */
export function report(
	level: Exclude<LogLevel, 'result'>,
	message: string,
	extra: Partial<Omit<LogEntry, 'key' | 'time' | 'level' | 'message'>> = {},
	toast_ms?: number
): void {
	append([{ key: `l${local++}`, time: Date.now() / 1000, level, message, source: 'editor', ...extra }]);
	if (level === 'error') toast.error(message, toast_ms);
	else if (level === 'warning') toast.warning(message, toast_ms);
	else toast.info(message, toast_ms);
}

/** Empty the log, the engine's part included. */
export async function clearLog(): Promise<void> {
	dropArriving();
	engine.log = [];
	await fetch('/api/log', { method: 'DELETE' }).catch(() => undefined);
}

/** Forget finished runs in the queue. */
export async function clearFinishedRuns(): Promise<void> {
	await fetch('/api/queue', { method: 'DELETE' }).catch(() => undefined);
}

/** Stop a run, or take it off the queue; with `all`, the runs one Run queued with it too
    (Cancel All, docs/graph/execution/run-queue.md). */
export async function cancelQueued(runId: string, all = false): Promise<void> {
	await fetch(`/api/runs/${runId}/cancel${all ? '?batch=true' : ''}`, { method: 'POST' }).catch(() => undefined);
}

/** Run Next: a waiting run goes first, once (docs/graph/execution/run-queue.md#run-priority). */
export async function runNext(runId: string): Promise<void> {
	await fetch(`/api/runs/${runId}/next`, { method: 'POST', headers: clientHeaders }).catch(() => undefined);
}

// ── The stores' requests ─────────────────────────────────────────────────────

// Every write to the engine is followed, so undo and redo wait for its step (B65, B72).
if (typeof window !== 'undefined') {
	followFetch(window);
	// Every request to the engine carries this page's half of its session.
	sendSessionKey(window);
}
export { writes, writesLanded };

export interface CallOptions {
	/** Don't report a failure. */
	quiet?: boolean;
	/** Throw a failure instead of resolving to null. */
	rethrow?: boolean;
	/** The kind of record it writes, followed in `writes`: `tasks`, `agents`… */
	record?: string;
	/** It acts on records rather than writing them (publishing a post): followed in `writes`
	    while it's under way, but its failure leaves nothing unsaved, so it isn't one's. */
	acts?: boolean;
	/** A refusal (4xx: a name left out, an address taken) reported as a warning rather than an
	    error: what was asked for wasn't done, and nothing went wrong. */
	refusals?: 'warning';
}

/** A request to the engine as the editors' stores make them: JSON or a file's bytes in, JSON
    out, sent as this tab, the engine's message reported as an error, and null for a failure. */
export function engineCall<T>(method: string, path: string, body?: unknown, options: CallOptions = {}): Promise<T | null> {
	const call = request<T>(method, path, body, options);
	return method === 'GET' ? call : follow(call);
}

async function request<T>(method: string, path: string, body: unknown, options: CallOptions): Promise<T | null> {
	// Counted without being read: a store's request can start inside an effect.
	const kind = method !== 'GET' ? options.record : undefined;
	// Read back after assigning: `??=` gives the plain object, not the proxy `writes` keeps.
	const w = kind
		? untrack(() => {
				writes[kind] ??= { pending: 0, failed: false };
				return writes[kind];
			})
		: null;
	if (w) untrack(() => w.pending++);
	let ok = false;
	let error: unknown;
	try {
		const file = body instanceof Blob;
		const type = file ? body.type || 'application/octet-stream' : 'application/json';
		const res = await fetch(path, {
			method,
			headers: body !== undefined ? { 'content-type': type, ...clientHeaders } : clientHeaders,
			...(body !== undefined ? { body: file ? body : JSON.stringify(body) } : {})
		});
		if (!res.ok) throw await failure(res);
		const out = (await res.json()) as T;
		ok = true;
		return out;
	} catch (e) {
		error = e;
		const refused = options.refusals && e instanceof ApiError && e.status >= 400 && e.status < 500;
		if (!options.quiet) report(refused ? options.refusals! : 'error', `${e instanceof Error ? e.message : e}`);
		if (options.rethrow) throw e;
		return null;
	} finally {
		if (w) {
			w.pending--;
			if (!options.acts) wrote(kind!, ok, error);
		}
	}
}

/** `engineCall` for a caller that shows a failure itself, in its page or with what it was
    doing: the failure is thrown rather than reported. */
export const engineCallOrThrow = async <T>(method: string, path: string, body?: unknown) =>
	(await engineCall<T>(method, path, body, { quiet: true, rethrow: true })) as T;
