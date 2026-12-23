/* The Video Sequencer's media (docs/editors/sequencer.md#the-preview): each strip near the playhead
   gets an element of its own, a muted `<video>` for a movie, an `<audio>` for a sound through a
   gain of the editor's mix (under the window's master volume), an `<img>` for a picture, playing the file as it is or the proxy the
   engine makes, as a Preview of Media plays (`../video/playback.ts`). Each frame the player
   gives, they're sent where `compose.ts` says (sought when still, nudged back when they drift
   while playing), and the Preview draws them onto its canvas from V1 up. Strips far from the
   playhead have none, so a long sequence costs what's near. A video has one seek in flight, the
   last asked for next, and its last good frame kept, drawn while it seeks, so a scrub shows
   frames, never black. A dissolve's second strip, held before its start, is held still. A
   picture browsers can't open (TIFF, EXR, TGA, DPX) is shown through the engine's PNG of it, and
   a MIDI file's strip is heard through the synth's WAV of it at the sequence's Tempo. */

import { engineCallOrThrow } from '#lib/app/engine.svelte.ts';
import { message } from '#lib/app/errors.ts';
import { shown } from '#lib/app/picture-urls.ts';
import { imageUrl } from '#lib/graph/images.svelte.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { masterGain, scaled } from '#lib/state/master-volume.ts';
import { fileTime, fit, frameAt, near } from './compose.ts';
import { followPlayback, playbackUrl, type Playback } from '../video/playback.ts';
import { isMidiPath, isPicture, type SequenceInfo, type Strip } from './strips.ts';
import { playedOf } from './synth.svelte.ts';

/** How far a playing element may drift from the clock, in seconds, before it's sought. */
const DRIFT = 0.15;
/** Seconds of strips kept ready behind the playhead and ahead of it. */
const BEHIND = 1;
const AHEAD = 3;
/** A frame's size when the sequence gives none and nothing's loaded to take it from. */
const FALLBACK = { width: 1920, height: 1080 };

interface Source {
	playback: Playback | null;
	error: string;
	stop: () => void;
}

interface Held {
	el: HTMLVideoElement | HTMLAudioElement | HTMLImageElement;
	url: string;
	gain?: GainNode;
	/** Where to seek once the seek in flight lands. */
	next?: number | null;
	/** A video's last good frame, drawn while it seeks. */
	kept?: HTMLCanvasElement;
}

/** A still the engine made of a picture browsers can't open: its URL once made, or why not. */
interface Still {
	url: string | null;
	error: string;
}

const rawUrl = (path: string) => shown(`/api/files/raw?path=${encodeURIComponent(path)}`);
/** Pictures browsers open as they are. */
const OPENED = /\.(png|jpe?g|webp|gif|bmp|avif|svg)$/i;

export class SequenceMedia {
	/** Bumped when something drawn changes underneath: a proxy ready, a frame sought. */
	changed = $state(0);
	/** A proxy's progress while one near the playhead is being made, else null. */
	making = $state<number | null>(null);
	/** What can't be played, said once in the Preview. */
	failed = $state('');
	private sources = new Map<string, Source>();
	private held = new Map<string, Held>();
	private stills = new Map<string, Still>();
	private mix: AudioContext | null = null;
	private size = 0;
	private tempo = 120;

	constructor(private host: () => HTMLElement | undefined) {}

	/** Bring the strips near a frame to it, playing or still. */
	sync(info: SequenceInfo, frame: number, playing: boolean, size: number, muted: boolean): void {
		if (size !== this.size) {
			for (const s of this.sources.values()) s.stop();
			this.sources.clear();
			this.size = size;
		}
		const rate = info.frame_rate;
		this.tempo = info.tempo || 120;
		// A MIDI file's strip waits for the synth's WAV of it (docs/nodes/notes.md#in-a-sequence).
		const wanted = near(info, frame, BEHIND * rate, AHEAD * rate).filter((s) => s.kind !== 'colour' && this.fileOf(s));
		this.follow(wanted, size);
		const keep = new Set<string>();
		for (const s of wanted) {
			const url = this.urlOf(s);
			if (!url) continue;
			keep.add(s.id);
			const h = this.held.get(s.id);
			if (!h || h.url !== url) this.hold(s, url);
		}
		for (const [id, h] of this.held) if (!keep.has(id)) this.release(id, h);
		if (playing) this.wake();
		const now = frameAt(info, frame);
		const shown = new Map([...now.pictures, ...now.sounds].map((x) => [x.strip.id, x]));
		for (const s of wanted) {
			const h = this.held.get(s.id);
			if (!h || h.el instanceof HTMLImageElement) continue;
			const el = h.el;
			const x = shown.get(s.id);
			if (!x) {
				el.pause();
				// Ready at its first frame for when the playhead reaches it.
				const first = fileTime(s, s.start, rate);
				if (playing && Math.abs(el.currentTime - first) > DRIFT) this.seek(h, first);
				continue;
			}
			if (!isPicture(s)) this.level(h, muted ? 0 : x.weight);
			// A dissolve's second strip before its start is held on its first frame, still.
			const held = frame < s.start;
			if (playing && !held) {
				if (el.paused) {
					this.seek(h, x.time);
					void el.play().catch(() => {});
				} else if (Math.abs(el.currentTime - x.time) > DRIFT) this.seek(h, x.time);
			} else {
				el.pause();
				if (Math.abs(el.currentTime - x.time) > 0.5 / rate) this.seek(h, x.time);
			}
		}
	}

	/** Draw a frame onto a canvas the frame's size. */
	draw(ctx: CanvasRenderingContext2D, info: SequenceInfo, frame: number): void {
		const { width, height } = ctx.canvas;
		ctx.globalAlpha = 1;
		ctx.fillStyle = '#000';
		ctx.fillRect(0, 0, width, height);
		for (const p of frameAt(info, frame).pictures) {
			ctx.globalAlpha = Math.min(1, Math.max(0, p.weight));
			if (p.strip.kind === 'colour') {
				ctx.fillStyle = p.strip.colour || '#808080';
				ctx.fillRect(0, 0, width, height);
				continue;
			}
			const held = this.held.get(p.strip.id);
			const el = held && this.picture(held);
			const [w, h] = el ? natural(el) : [0, 0];
			if (!el || !w) continue;
			const at = fit(w, h, width, height);
			ctx.drawImage(el, at.x, at.y, at.width, at.height);
		}
		ctx.globalAlpha = 1;
	}

	/** What a strip's picture is drawn from: a video's frame when it has one to show, kept for
	    while it seeks, else the frame kept; an image as it is. */
	private picture(h: Held): HTMLVideoElement | HTMLImageElement | HTMLCanvasElement | null {
		const el = h.el;
		if (el instanceof HTMLAudioElement) return null;
		if (el instanceof HTMLImageElement) return el;
		if (el.readyState >= 2 && !el.seeking && el.videoWidth) {
			if (!h.kept) h.kept = document.createElement('canvas');
			const kept = h.kept;
			if (kept.width !== el.videoWidth || kept.height !== el.videoHeight) {
				kept.width = el.videoWidth;
				kept.height = el.videoHeight;
			}
			kept.getContext('2d')?.drawImage(el, 0, 0);
			return el;
		}
		return h.kept ?? null;
	}

	/** Seek, one seek in flight: one asked for meanwhile waits, the last asked for. */
	private seek(h: Held, time: number): void {
		const el = h.el;
		if (el instanceof HTMLImageElement) return;
		if (el.seeking) h.next = time;
		else {
			h.next = null;
			el.currentTime = time;
		}
	}

	/** The frame's size: the sequence's, or its lowest, earliest picture's, as the render takes it. */
	frameSize(info: SequenceInfo): { width: number; height: number } {
		if (info.width && info.height) return { width: info.width, height: info.height };
		const first = info.strips.filter((s) => isPicture(s) && s.kind !== 'colour').sort((a, b) => a.channel - b.channel || a.start - b.start)[0];
		const el = first && this.held.get(first.id)?.el;
		const [w, h] = el ? natural(el) : [0, 0];
		if (w && h) return { width: w, height: h };
		const p = first?.source ? this.sources.get(first.source)?.playback : null;
		return p?.width && p.height ? { width: p.width, height: p.height } : FALLBACK;
	}

	/** Let everything go. */
	close(): void {
		for (const [id, h] of this.held) this.release(id, h);
		for (const s of this.sources.values()) s.stop();
		this.sources.clear();
		this.stills.clear();
		void this.mix?.close().catch(() => {});
		this.mix = null;
	}

	// ── Sources and elements ─────────────────────────────────────────────────

	private follow(wanted: Strip[], size: number): void {
		const files = new Set(wanted.filter((s) => s.kind !== 'image').map((s) => this.fileOf(s)!));
		for (const [path, s] of this.sources) if (!files.has(path)) {
			s.stop();
			this.sources.delete(path);
		}
		for (const path of files) {
			if (this.sources.has(path)) continue;
			const source: Source = { playback: null, error: '', stop: () => {} };
			this.sources.set(path, source);
			source.stop = followPlayback(path, size, (p, e) => {
				source.playback = p;
				source.error = e;
				if (e) this.failed = e;
				this.progress();
				this.changed++;
			});
		}
		this.progress();
	}

	private progress(): void {
		const waiting = [...this.sources.values()].filter((s) => s.playback && !s.playback.ready);
		this.making = waiting.length ? waiting.reduce((n, s) => n + (s.playback?.progress ?? 0), 0) / waiting.length : null;
	}

	/** The file a strip plays: its own, or for a MIDI file the synth's WAV of it, null until it's
	    made (and why not, said once in the Preview). */
	private fileOf(s: Strip): string | null {
		if (!s.source || !isMidiPath(s.source)) return s.source ?? null;
		const played = playedOf(s.source, this.tempo);
		if (played.error && this.failed !== played.error) this.failed = played.error;
		return played.path;
	}

	private urlOf(s: Strip): string | null {
		if (s.kind === 'image') return OPENED.test(s.source!) ? rawUrl(s.source!) : this.still(s.source!);
		const p = this.sources.get(this.fileOf(s)!)?.playback;
		return p?.ready ? playbackUrl(p) : null;
	}

	/** A picture browsers can't open, read by the engine and kept as a PNG of it: its URL once
	    ready, null till then or when it can't be (said once in the Preview). */
	private still(path: string): string | null {
		const known = this.stills.get(path);
		if (known) return known.url;
		const still: Still = { url: null, error: '' };
		this.stills.set(path, still);
		engineCallOrThrow<{ ref: string }>('POST', '/api/images/load', { path, shown: true })
			.then((r) => {
				still.url = imageUrl(r.ref);
			})
			.catch((e) => {
				still.error = message(e);
				this.failed = rpt('Couldn’t show {name}: {error}', { name: path.split('/').pop() ?? path, error: still.error });
			})
			.finally(() => this.changed++);
		return null;
	}

	private hold(s: Strip, url: string): void {
		const old = this.held.get(s.id);
		if (old) this.release(s.id, old);
		const bump = () => this.changed++;
		let el: Held['el'];
		let held: Held | null = null;
		if (s.kind === 'image') {
			el = new Image();
			el.addEventListener('load', bump);
			const name = s.source!.split('/').pop() ?? s.source!;
			el.addEventListener('error', () => (this.failed = rpt('The browser couldn’t open {name}.', { name })));
		} else {
			const media = document.createElement(s.kind === 'movie' ? 'video' : 'audio');
			media.preload = 'auto';
			media.muted = s.kind === 'movie';
			if (media instanceof HTMLVideoElement) media.playsInline = true;
			media.addEventListener('loadeddata', bump);
			el = media;
			const h = { el: media } as Held;
			media.addEventListener('seeked', () => {
				bump();
				const to = h.next;
				if (to == null) return;
				// The frame landed on is drawn first, then on to the last asked for.
				requestAnimationFrame(() => {
					if (h.next !== to) return;
					h.next = null;
					if (Math.abs(media.currentTime - to) > 1e-4) this.seek(h, to);
				});
			});
			held = h;
		}
		el.className = 'sm-media';
		el.src = url;
		this.host()?.append(el);
		const h: Held = held ?? { el, url };
		h.url = url;
		this.held.set(s.id, h);
		if (this.mix && el instanceof HTMLAudioElement) this.connect(h);
	}

	private release(id: string, h: Held): void {
		if (!(h.el instanceof HTMLImageElement)) h.el.pause();
		h.gain?.disconnect();
		h.el.removeAttribute('src');
		h.el.remove();
		this.held.delete(id);
	}

	// ── The mix ──────────────────────────────────────────────────────────────

	/** Start the mix, on a press that plays, as the browser lets sound start then. */
	private wake(): void {
		if (this.mix) {
			if (this.mix.state === 'suspended') void this.mix.resume().catch(() => {});
			return;
		}
		try {
			this.mix = new AudioContext();
		} catch {
			return;
		}
		for (const h of this.held.values()) if (h.el instanceof HTMLAudioElement) this.connect(h);
	}

	private connect(h: Held): void {
		if (!this.mix || h.gain) return;
		try {
			const gain = this.mix.createGain();
			this.mix.createMediaElementSource(h.el as HTMLAudioElement).connect(gain).connect(this.mix.destination);
			h.gain = gain;
		} catch { /* played at the element's own volume */ }
	}

	/** A sound's level under the master volume, set again each frame it plays, so a change to the
	    master is heard at once: through its gain, louder than the file too, else the element's
	    volume. */
	private level(h: Held, value: number): void {
		if (h.gain) h.gain.gain.value = value * masterGain();
		else (h.el as HTMLAudioElement).volume = scaled(value, masterGain());
	}
}

function natural(el: Held['el'] | HTMLCanvasElement): [number, number] {
	if (el instanceof HTMLCanvasElement) return [el.width, el.height];
	if (el instanceof HTMLImageElement) return el.complete ? [el.naturalWidth, el.naturalHeight] : [0, 0];
	if (el instanceof HTMLVideoElement) return el.readyState >= 2 ? [el.videoWidth, el.videoHeight] : [0, 0];
	return [0, 0];
}
