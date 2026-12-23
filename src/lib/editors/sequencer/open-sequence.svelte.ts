/* A sequence open in the window (docs/editors/sequencer.md#playing), one per file however many
   areas show it: Sequence Info's answer, read again when something else changes the file; one
   clock (`SequencePlayer`) and one set of media with one sound mix (`SequenceMedia`), so Space in
   any Video Sequencer or Timeline showing it plays every Preview of it and its sound once. Areas
   join it while they show it (`join`) and leave when they stop (`leave`); the last to leave
   closes it. Where it's played to, Mute Sound and the frame kept when it stops are written to
   every area showing it, so each opens there; zoom, scroll and selection stay each area's. */

import { untrack } from 'svelte';
import { engineCall, engineCallOrThrow, mine, onDataChange } from '#lib/app/engine.svelte.ts';
import { message } from '#lib/app/errors.ts';
import { unowned } from '#lib/utils/unowned.svelte.ts';
import { q } from '../files/files.svelte.ts';
import { passed, type Seen } from '../timeline/marker-runs.ts';
import { SequenceMedia } from './sequence-media.svelte.ts';
import { SequencePlayer } from './sequence-player.svelte.ts';
import { remember } from './sequencer-space.svelte.ts';
import type { SequenceInfo } from './strips.ts';

/** What an area showing a sequence keeps of its playing: its area state's fields. */
export interface Keeper {
	frame: number;
	muted: boolean;
	/** The proxies' size it asks for (docs/editors/sequencer.md#the-sidebar), if it asks. */
	proxy?: number;
}

export class OpenSequence {
	info = $state.raw<SequenceInfo | null>(null);
	error = $state('');
	loading = $state(false);
	muted = $state(false);
	readonly player: SequencePlayer;
	readonly media: SequenceMedia;
	/** The areas showing it, by id: plain, as joining and leaving happen inside effects and
	    their teardowns, where state written may not yet read back; `changed` tells `proxy`. */
	private keepers = new Map<string, Keeper>();
	private changed = $state(0);
	private reads = 0;
	private host: HTMLDivElement;
	/** The clock as last seen, for the markers played past. */
	private seen: Seen = { frame: 0, playing: false, moves: 0 };
	private stop: () => void;

	/** The proxies' size: Automatic unless an area asks for one, then the largest asked for. */
	proxy = $derived((void this.changed, Math.max(0, ...[...this.keepers.values()].map((k) => k.proxy ?? 0))));

	constructor(readonly path: string) {
		this.player = new SequencePlayer(() => ({ rate: this.info?.frame_rate || 24, start: this.info?.start ?? 0, end: this.info?.end ?? 0 }));
		this.player.onrest = (f) => {
			for (const k of this.keepers.values()) k.frame = f;
		};
		// The strips' media play here, out of sight, as a browser decodes what's on the page.
		this.host = document.createElement('div');
		this.host.className = 'os-media';
		this.host.setAttribute('aria-hidden', 'true');
		Object.assign(this.host.style, { position: 'fixed', left: '0', top: '0', width: '1px', height: '1px', overflow: 'hidden', opacity: '0', pointerEvents: 'none' });
		document.body.append(this.host);
		this.media = new SequenceMedia(() => this.host);
		this.stop = $effect.root(() => {
			$effect(() => this.follow());
			// The strips' media brought to each frame, playing or not, whichever area plays it.
			$effect(() => {
				const info = this.info;
				const frame = this.player.frame;
				const playing = this.player.playing;
				void this.media.changed;
				if (info) this.media.sync(info, frame, playing, this.proxy, this.muted);
			});
			// Markers that run workflows, as playback passes them, once whichever area plays it.
			$effect(() => {
				const now = { frame: this.player.frame, playing: this.player.playing, moves: this.player.moves };
				untrack(() => this.pass(now));
			});
		});
		void this.load();
	}

	/** Start what each marker played past runs (docs/editors/timeline.md#markers-that-run-workflows),
	    if this JIG allowed it; its run shows in the queue and Info as any run does. */
	private pass(now: Seen): void {
		const was = this.seen;
		this.seen = now;
		const info = this.info;
		const runs = info?.markers.filter((m) => m.run && m.allowed) ?? [];
		if (!info || !runs.length) return;
		const hit = new Set(passed(was, now, runs.map((m) => m.frame), info));
		for (const m of runs) {
			if (hit.has(m.frame)) void engineCall('POST', '/api/sequences/markers/run', { path: this.path, marker: m.id });
		}
	}

	/** Read it again. */
	async load(): Promise<void> {
		const n = ++this.reads;
		this.loading = true;
		try {
			const got = await engineCallOrThrow<SequenceInfo>('GET', `/api/sequences/info?${q({ path: this.path })}`);
			if (n !== this.reads) return;
			this.info = got;
			this.error = '';
			remember(this.path);
		} catch (e) {
			if (n !== this.reads) return;
			this.info = null;
			this.error = message(e);
		} finally {
			if (n === this.reads) this.loading = false;
		}
	}

	/** An edit's answer, the sequence as it is now. */
	put(info: SequenceInfo | null): void {
		if (!info) return;
		this.reads++;
		this.loading = false;
		this.info = info;
		this.error = '';
	}

	/** Mute Sound, for every area showing it. */
	setMuted(on: boolean): void {
		this.muted = on;
		for (const k of this.keepers.values()) k.muted = on;
	}

	private follow(): () => void {
		return onDataChange((c) => {
			if (c.what === '*' || (c.what === 'files' && !mine(c) && c.paths?.includes(this.path))) void this.load();
		});
	}

	/** An area showing it: the first sets where it's played to and Mute Sound, the rest take them. */
	add(id: string, k: Keeper): void {
		const first = !this.keepers.size;
		this.keepers.set(id, k);
		this.changed++;
		if (first) {
			this.player.frame = Math.max(0, Math.round(k.frame));
			this.muted = k.muted;
		} else {
			k.frame = this.player.frame;
			k.muted = this.muted;
		}
	}

	/** An area that stopped showing it. */
	drop(id: string): void {
		this.keepers.delete(id);
		this.changed++;
	}

	/** Whether any area shows it. */
	get used(): boolean {
		return this.keepers.size > 0;
	}

	close(): void {
		this.player.stop();
		this.media.close();
		this.stop();
		this.host.remove();
	}
}

const open = new Map<string, OpenSequence>();
let joins = 0;

/** A key for one component's joining, each its own, as two can show one area (a pop-up's). */
export const joinKey = (): string => `join-${++joins}`;

/** The sequence open for a file, if an area shows it. */
export const openFor = (path: string): OpenSequence | undefined => open.get(path);

/** An area shows a sequence: the one open for its file, opened if none is. `key` is the
    component's `joinKey()`. */
export function join(path: string, key: string, k: Keeper): OpenSequence {
	let s = open.get(path);
	if (!s) {
		s = unowned(() => new OpenSequence(path));
		open.set(path, s);
	}
	s.add(key, k);
	return s;
}

/** An area no longer shows a sequence: closed when it was the last, once the effects running
    now have run, so an area showing it again at once (its effect run again) keeps it playing. */
export function leave(path: string, key: string): void {
	const s = open.get(path);
	if (!s) return;
	s.drop(key);
	if (s.used) return;
	queueMicrotask(() => {
		if (s.used || open.get(path) !== s) return;
		open.delete(path);
		s.close();
	});
}
