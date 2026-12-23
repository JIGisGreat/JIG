/* The Containers sidebar's Run tab's runs
   (docs/editors/containers/logs-and-console.md#the-run-tab): Run in Container started in the
   background through its endpoint, the same operation the node runs, what it writes followed as the
   engine announces it (`containers` changing with `container_run`), and stopped. Each container's
   runs are kept here, newest first, until the page reloads: never saved. Output is cut into lines
   as it comes, each read once for its colours (`readAnsi`), and kept to the engine's 10 MB a
   stream. */

import { engineCallOrThrow, onDataChange, type DataChange } from '#lib/app/engine.svelte.ts';
import { engineText, message } from '#lib/app/errors.ts';
import { readAnsi, type AnsiSpan } from '#lib/utils/ansi.ts';

export type Stream = 'stdout' | 'stderr';
type Ended = NonNullable<DataChange['container_run']>;

export interface RunLine {
	key: string;
	stream: Stream;
	text: string;
	spans: AnsiSpan[] | null;
}

/** What a run is asked to do, as the tab's form has it. */
export interface RunForm {
	command: string;
	shell: boolean;
	folder: string;
	user: string;
	/** Seconds, 0 for none. */
	timeout: number;
}

/** As the node keeps each stream. */
export const MAX_STREAM = 10 * 1024 * 1024;

export class ContainerRun {
	readonly id: string;
	readonly form: RunForm;
	/** When it was sent, in ms. */
	readonly started = Date.now();
	step = $state<'running' | 'done' | 'failed' | 'timeout' | 'stopped'>('running');
	exit_code = $state<number | null>(null);
	duration_ms = $state<number | null>(null);
	error = $state('');
	ending = $state<Ended['ending']>('');
	cut = $state.raw<string[]>([]);
	/** Its whole lines so far, and each stream's line not yet ended. */
	lines = $state.raw<RunLine[]>([]);
	open = $state.raw<Record<Stream, string>>({ stdout: '', stderr: '' });
	#sizes: Record<Stream, number> = { stdout: 0, stderr: 0 };
	#n = 0;

	constructor(id: string, form: RunForm) {
		this.id = id;
		this.form = form;
	}

	/** What it wrote, cut into lines; a stream past 10 MB is left out, as the engine leaves it. */
	heard(out: [Stream, string][]): void {
		const lines = [...this.lines];
		const open = { ...this.open };
		for (const [stream, piece] of out) {
			const room = MAX_STREAM - this.#sizes[stream];
			const text = piece.length > room ? piece.slice(0, Math.max(0, room)) : piece;
			this.#sizes[stream] += text.length;
			const parts = (open[stream] + text).split('\n');
			open[stream] = parts.pop() ?? '';
			for (const part of parts) lines.push(this.#line(stream, part));
		}
		this.lines = lines;
		this.open = open;
	}

	ended(e: Ended): void {
		const rest = (['stdout', 'stderr'] as const).filter((s) => this.open[s]).map((s) => this.#line(s, this.open[s]));
		if (rest.length) this.lines = [...this.lines, ...rest];
		this.open = { stdout: '', stderr: '' };
		this.step = e.step ?? 'done';
		this.exit_code = e.exit_code ?? null;
		this.duration_ms = e.duration_ms ?? null;
		this.error = e.error ? engineText(e.error, e.error_said) : '';
		this.ending = e.ending ?? '';
		this.cut = e.cut ?? [];
	}

	/** Every line as it's drawn, the streams' unended ones last. */
	drawn(): RunLine[] {
		const open = (['stdout', 'stderr'] as const).filter((s) => this.open[s]).map((s) => ({ key: `open-${s}`, stream: s, ...readAnsi(this.open[s].replace(/\r$/, '')) }));
		return open.length ? [...this.lines, ...open] : this.lines;
	}

	/** Its plain text, for copying: colour codes dropped. */
	plain(): string {
		return this.drawn().map((l) => l.text).join('\n');
	}

	#line(stream: Stream, text: string): RunLine {
		return { key: String(this.#n++), stream, ...readAnsi(text.replace(/\r$/, '')) };
	}
}

/** Each container's runs, by its id, newest first. */
export const runs = $state<Record<string, ContainerRun[]>>({});
const going = new Map<string, ContainerRun>();

function newId(): string {
	const bytes = crypto.getRandomValues(new Uint8Array(9));
	return 'run-' + [...bytes].map((b) => b.toString(16).padStart(2, '0')).join('');
}

/** Run a command in a container; refused, the run says why. */
export async function startRun(container: string, form: RunForm): Promise<ContainerRun> {
	const run = new ContainerRun(newId(), { ...form });
	going.set(run.id, run);
	runs[container] = [run, ...(runs[container] ?? [])];
	try {
		await engineCallOrThrow('POST', `/api/containers/containers/${encodeURIComponent(container)}/runs`, { id: run.id, ...form });
	} catch (e) {
		going.delete(run.id);
		run.ended({ id: run.id, step: 'failed', error: message(e) });
	}
	return run;
}

/** Stop a run: what it runs is ended, its children too
 * (docs/editors/containers/logs-and-console.md#ending-what-runs). */
export async function stopRun(run: ContainerRun): Promise<void> {
	try {
		await engineCallOrThrow('POST', `/api/containers/runs/${encodeURIComponent(run.id)}/stop`, {});
	} catch {
		// It ended meanwhile: its end is announced.
	}
}

onDataChange((c) => {
	const r = c.what === 'containers' ? c.container_run : undefined;
	const run = r && going.get(r.id);
	if (!r || !run) return;
	if (r.out?.length) run.heard(r.out);
	if (r.step) {
		going.delete(r.id);
		run.ended(r);
	}
});
