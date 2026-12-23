/* A container's output as Info editors show it (docs/editors/info.md#a-containers-output): one
   per container however many areas show it (`joinOutput`, and the function it gives back to
   leave), its lines read first from Read Container Logs' endpoint and then followed as the
   engine announces them (`../containers/containers.svelte.ts`'s `followLogs`), the last 512 KB
   or so of their plain text kept and the oldest let go. A line both give is passed over the
   second time (`SeenLines`, by its time, stream and text), never one only stamped earlier, as
   stdout's and stderr's are stamped apart. Each line's colour escapes are
   read once as it comes (`readAnsi`): its runs are drawn, its plain text searched and copied. */

import { engineCallOrThrow, onDataChange, type DataChange } from '#lib/app/engine.svelte.ts';
import { ApiError } from '#lib/app/errors.ts';
import { readAnsi, type AnsiSpan } from '#lib/utils/ansi.ts';
import { followLogs } from '../containers/containers.svelte.ts';
import { SeenLines } from './seen-lines.ts';

export type Stream = 'stdout' | 'stderr';

export interface OutputLine {
	key: string;
	stream: Stream;
	/** Docker's time, as the engine gives it, and in seconds. */
	at: string;
	time: number;
	/** Its plain text, its escapes dropped; its coloured runs, when it has any. */
	text: string;
	spans: AnsiSpan[] | null;
}

/** `reading` until the first lines come; `gone` once it's removed; `unavailable` when the
    engine couldn't read it, saying why in `error`. */
export type OutputState = 'reading' | 'running' | 'stopped' | 'gone' | 'lost' | 'unavailable';

type Raw = [stream: Stream, at: string, text: string];

interface History {
	id: string;
	name: string;
	running: boolean;
	lines: Raw[];
	truncated: boolean;
}

/** About how much output is kept, as the engine keeps it. */
export const MAX_BYTES = 512 * 1024;
// The lines asked for first: about enough to fill 512 KB.
const TAIL = 5000;
// Seconds a line is remembered behind the latest, to pass over it given again: the engine's
// stream starts five seconds back, overlapping what was read first.
const OVERLAP = 30;

const size = (text: string) => text.length + 40;

/** Seconds from Docker's time, read to the millisecond. */
const seconds = (at: string) => (at ? Date.parse(`${at.slice(0, 23)}Z`) / 1000 : Date.now() / 1000);

export class ContainerOutput {
	lines = $state.raw<OutputLine[]>([]);
	counts = $state.raw<Record<Stream, number>>({ stdout: 0, stderr: 0 });
	state = $state<OutputState>('reading');
	name = $state('');
	error = $state<string | null>(null);
	/** Whether older lines were let go, by the engine or here. */
	truncated = $state(false);

	#bytes = 0;
	#n = 0;
	#seen = new SeenLines(OVERLAP);
	// What's announced before the first lines are read, added after them.
	#early: Raw[] | null = [];
	#users = 0;
	#unfollow: () => void;
	#unlisten: () => void;

	constructor(
		readonly id: string,
		name: string
	) {
		this.name = name;
		this.#unfollow = followLogs(id);
		this.#unlisten = onDataChange((c) => this.#heard(c));
		void this.#read();
	}

	async #read(): Promise<void> {
		try {
			const got = await engineCallOrThrow<History>('GET', `/api/containers/containers/${encodeURIComponent(this.id)}/logs?tail=${TAIL}`);
			this.name = got.name;
			this.truncated = got.truncated;
			if (this.state === 'reading') this.state = got.running ? 'running' : 'stopped';
			this.#add(got.lines);
		} catch (e) {
			if (e instanceof ApiError && e.status === 404) this.state = 'gone';
			else {
				this.state = 'unavailable';
				this.error = e instanceof Error ? e.message : String(e);
			}
		}
		const early = this.#early ?? [];
		this.#early = null;
		this.#add(early);
	}

	#heard(c: DataChange): void {
		const logs = c.what === 'containers' ? c.logs : undefined;
		if (!logs || logs.id !== this.id) return;
		if (logs.name) this.name = logs.name;
		if (logs.state && (this.state !== 'reading' || logs.state === 'gone')) this.state = logs.state;
		if (logs.skipped) this.truncated = true;
		if (!logs.lines?.length) return;
		if (this.#early) this.#early.push(...logs.lines);
		else this.#add(logs.lines);
	}

	/** Lines added after those kept, but for any kept already, and the oldest let go past
	    `MAX_BYTES`. */
	#add(raw: Raw[]): void {
		if (!raw.length) return;
		const fresh: OutputLine[] = [];
		const counts = { ...this.counts };
		for (const [stream, at, text] of raw) {
			if (!this.#seen.fresh(stream, at, text)) continue;
			const read = readAnsi(text);
			fresh.push({ key: `o${this.#n++}`, stream, at, time: seconds(at), text: read.text, spans: read.spans });
			this.#bytes += size(read.text);
			counts[stream]++;
		}
		if (!fresh.length) return;
		let lines = this.lines.concat(fresh);
		let drop = 0;
		while (this.#bytes > MAX_BYTES && drop < lines.length - 1) {
			this.#bytes -= size(lines[drop].text);
			counts[lines[drop].stream]--;
			drop++;
		}
		if (drop) {
			lines = lines.slice(drop);
			this.truncated = true;
		}
		this.lines = lines;
		this.counts = counts;
	}

	join(): void {
		this.#users++;
	}

	/** One area less; none left, the engine stops following it. */
	leave(): boolean {
		if (--this.#users > 0) return false;
		this.#unfollow();
		this.#unlisten();
		return true;
	}
}

const open = new Map<string, ContainerOutput>();

/** A container's output for an area to show, until it calls what's given back. */
export function joinOutput(id: string, name: string): { output: ContainerOutput; leave: () => void } {
	let output = open.get(id);
	if (!output) open.set(id, (output = new ContainerOutput(id, name)));
	output.join();
	let left = false;
	return {
		output,
		leave: () => {
			if (left) return;
			left = true;
			if (output.leave()) open.delete(id);
		}
	};
}
