/* Docker's or Podman's containers as the Containers editor reads them
   (docs/editors/containers/README.md): whether they can be reached, each kind a page at a time, one
   inspected, the pulls going and the stats of the containers shown, followed through the engine's
   `changed` announcements; and what the editor tells the engine it shows (`follow`), so the event
   stream and stats are read only while it's open, and the output Info editors show (`followLogs`).
   Its actions are in `container-actions.svelte.ts`. */

import { engineCall, onDataChange, sayToEngine, type DataChange } from '#lib/app/engine.svelte.ts';
import type { EngineMessage } from '#lib/app/errors.ts';

export type Kind = 'containers' | 'images' | 'networks' | 'volumes';
export const KINDS: Kind[] = ['containers', 'images', 'networks', 'volumes'];

export interface Port {
	ip: string;
	public: number;
	private: number;
	type: string;
}

export interface Container {
	id: string;
	short_id: string;
	name: string;
	state: string;
	status: string;
	image: string;
	image_id: string;
	created: string | null;
	ips: { network: string; ip: string }[];
	ports: Port[];
	project: string;
	service: string;
	own: boolean;
	/** Whether a running one has a shell (/bin/sh); null while it isn't running. */
	shell?: boolean | null;
}

export interface Image {
	id: string;
	short_id: string;
	tags: string[];
	size: number;
	created: string | null;
	containers: number;
	in_use: boolean;
}

export interface Network {
	id: string;
	short_id: string;
	name: string;
	driver: string;
	scope: string;
	internal: boolean;
	created: string | null;
	containers: number;
}

export interface Volume {
	name: string;
	driver: string;
	mountpoint: string;
	scope: string;
	created: string | null;
	project: string;
	containers: number;
	in_use: boolean;
}

export type Item = Container | Image | Network | Volume;

/** One inspected: its fields as listed, and Docker's whole document. */
export type Inspected = Item & { inspect: Record<string, unknown> };

export interface Page {
	items: Item[];
	total: number;
	offset: number;
	limit: number;
	/** How many each of the kind's filters would leave, `all` too. */
	counts: Record<string, number>;
	/** Grouped containers: each Compose project's, and how many run. */
	stacks?: Record<string, { containers: number; running: number }>;
}

/** A place a socket may be, and what was found there. */
export interface Tried {
	path: string;
	source: string;
	found: 'ok' | 'missing' | 'denied' | 'not_socket' | 'unsupported';
}

export interface ContainerStatus {
	available: boolean;
	enabled: boolean;
	why: string | null;
	why_said: EngineMessage | null;
	socket: string | null;
	source: string | null;
	tried: Tried[];
	kind: 'docker' | 'podman' | null;
	name: string | null;
	version: string | null;
	api_version: string | null;
	own: string | null;
}

export type Pull = NonNullable<DataChange['pull']>;
export type Stats = NonNullable<DataChange['stats']>;

/** What's listed and inspected is named by its id, a volume by its name. */
export const keyOf = (item: Item): string => ('id' in item ? item.id : item.name);

export const containers = $state<{
	status: ContainerStatus | null;
	/** The pulls going, and those just ended, by image. */
	pulls: Record<string, Pull>;
	/** The latest CPU and memory of each container shown. */
	stats: Record<string, Stats>;
}>({ status: null, pulls: {}, stats: {} });

/** Whether containers can be reached, and why not. */
export async function loadStatus(): Promise<ContainerStatus | null> {
	const status = await engineCall<ContainerStatus>('GET', '/api/containers/status', undefined, { quiet: true });
	containers.status = status;
	return status;
}

/** A page of a kind, searched, narrowed, sorted and grouped as the editor asks. */
export function listPage(kind: Kind, params: Record<string, string | number | boolean>): Promise<Page | null> {
	const query = new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)]));
	return engineCall<Page>('GET', `/api/containers/${kind}?${query}`, undefined, { quiet: true });
}

/** One of a kind, by its id or name; null when it's gone. */
export const inspect = (kind: Kind, key: string) =>
	engineCall<Inspected>('GET', `/api/containers/${kind}/${encodeURIComponent(key)}`, undefined, { quiet: true });

/** The pulls going when the editor opens. */
export async function loadPulls(): Promise<void> {
	const got = await engineCall<{ pulls: Pull[] }>('GET', '/api/containers/pulls', undefined, { quiet: true });
	for (const p of got?.pulls ?? []) containers.pulls[p.image] = p;
}

// ── What the editor shows, told to the engine ──────────────────────────────

const shown = new Map<symbol, string[]>();
// The containers whose output Info editors show, each as many times as it's shown.
const logged = new Map<string, number>();
let due = false;
let said = '';
// The most containers whose stats are asked for, as the engine takes them.
const MAX_STATS = 64;

/** A Containers editor open, from its `$effect`: the engine follows Docker's events while any
    is, and reads the stats of the running containers each `show`s, until `stop`. */
export function follow(): { show: (ids: string[]) => void; stop: () => void } {
	const key = Symbol();
	shown.set(key, []);
	tell();
	return {
		show: (ids) => {
			shown.set(key, ids);
			tell();
		},
		stop: () => {
			shown.delete(key);
			tell();
		}
	};
}

/** A container's output shown, from an Info editor (`../info/container-log.svelte.ts`): the
    engine follows it while any is, until the function given back is called. */
export function followLogs(id: string): () => void {
	logged.set(id, (logged.get(id) ?? 0) + 1);
	tell();
	let stopped = false;
	return () => {
		if (stopped) return;
		stopped = true;
		const n = (logged.get(id) ?? 1) - 1;
		if (n > 0) logged.set(id, n);
		else logged.delete(id);
		tell();
	};
}

function tell(): void {
	if (due) return;
	due = true;
	queueMicrotask(() => {
		due = false;
		const stats = [...new Set([...shown.values()].flat())].slice(0, MAX_STATS);
		const logs = [...logged.keys()];
		const text = JSON.stringify([shown.size > 0, stats, logs]);
		if (text === said) return;
		said = text;
		// What's no longer shown isn't kept, so it isn't shown stale when it comes back.
		for (const id of Object.keys(containers.stats)) if (!stats.includes(id)) delete containers.stats[id];
		sayToEngine('containers', { open: shown.size > 0, stats, logs });
	});
}

// ── Following the engine ───────────────────────────────────────────────────

const ENDED = new Set<Pull['step']>(['done', 'failed', 'stopped']);
// How long a pull that ended stays shown, in ms: long enough to read why it failed.
const ENDED_SHOWN = 8000;

onDataChange((c) => {
	if (c.what === 'reset' || c.what === '*') void loadStatus();
	if (c.what !== 'containers') return;
	if (c.stats && said.includes(`"${c.stats.id}"`)) containers.stats[c.stats.id] = c.stats;
	if (c.kind === 'daemon') void loadStatus();
	const p = c.pull;
	if (!p) return;
	containers.pulls[p.image] = p;
	if (ENDED.has(p.step))
		setTimeout(() => {
			if (containers.pulls[p.image]?.step === p.step) delete containers.pulls[p.image];
		}, p.step === 'done' ? 1500 : ENDED_SHOWN);
});
