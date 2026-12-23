/* A Media Player's playing (docs/editors/video-player.md#playing), one per area's component: the
   `<video>` it plays through, where it is in frames and seconds, what's loaded, and Blender's
   playback actions (play and pause, a frame on or back, the start and the end, a frame typed or
   scrubbed to). The canvas puts each frame shown on the GPU and tells it the frame's time
   (`shown`), so the frame number is the frame drawn; a seek lands in a frame's middle. One seek
   is in flight at a time: one asked for meanwhile waits, the last asked for, so a scrub shows
   frames as fast as they decode rather than none until it stops. With In or Out set (`range`),
   playing, looping and the start and the end keep to them (docs/editors/video-player.md#in-and-out). */

import { frameAt, frameCount, rateOf, timeOf } from './video-time.ts';

export class Player {
	video: HTMLVideoElement | null = null;
	playing = $state(false);
	/** The time of the frame shown, in seconds. */
	time = $state(0);
	duration = $state(0);
	/** Frames a second: the media's, or Blender's default for sound alone. */
	rate = $state(rateOf(0));
	/** The stretches loaded, in seconds. */
	loaded = $state<[number, number][]>([]);
	waiting = $state(false);
	/** In to Out, in frames, while either is set: where it plays, loops, starts and ends. */
	range = $state<[number, number] | null>(null);
	/** Whether it plays again from the start (or In) at the end (or Out): the area's Loop. */
	loop = $state(true);
	/** Called when it stops or is moved, to keep where it is. */
	onrest: (time: number) => void = () => {};
	/** Where to go once the seek in flight lands. */
	private next: number | null = null;

	frame = $derived(frameAt(this.time, this.rate));
	frames = $derived(frameCount(this.duration, this.rate));
	/** The first and last frame played: In and Out's, or the clip's. */
	bounds = $derived<[number, number]>(this.range ?? [0, Math.max(0, this.frames - 1)]);

	/** Follow a `<video>`: what it plays and loads. Returns what lets it go. */
	attach(video: HTMLVideoElement): () => void {
		this.video = video;
		const on: Record<string, () => void> = {
			play: () => (this.playing = true),
			pause: () => {
				this.playing = false;
				this.time = video.currentTime;
				this.onrest(video.currentTime);
			},
			durationchange: () => (this.duration = Number.isFinite(video.duration) ? video.duration : 0),
			seeked: () => {
				if (this.next !== null) {
					// The frame landed on is drawn first (the canvas listens too), then on.
					requestAnimationFrame(() => {
						const to = this.next;
						if (to === null || this.video !== video) return;
						this.next = null;
						if (video.seeking) this.next = to;
						else if (Math.abs(to - video.currentTime) > 1e-4) video.currentTime = to;
						else this.time = to;
					});
					return;
				}
				this.time = video.currentTime;
				if (video.paused) this.onrest(video.currentTime);
			},
			timeupdate: () => {
				// Frames are told by the canvas while it draws them; sound alone has none.
				if (!video.videoWidth) {
					this.time = video.currentTime;
					this.keepIn(video.currentTime);
				}
			},
			// Out at the clip's last frame: the element doesn't loop itself while In or Out is set.
			ended: () => {
				if (this.range && this.loop) {
					this.seek(timeOf(this.range[0], this.rate, this.duration));
					void video.play().catch(() => {});
				}
			},
			progress: () => (this.loaded = Array.from({ length: video.buffered.length }, (_, i) => [video.buffered.start(i), video.buffered.end(i)])),
			waiting: () => (this.waiting = true),
			playing: () => (this.waiting = false),
			canplay: () => (this.waiting = false)
		};
		for (const [name, fn] of Object.entries(on)) video.addEventListener(name, fn);
		return () => {
			for (const [name, fn] of Object.entries(on)) video.removeEventListener(name, fn);
			if (this.video === video) this.video = null;
			this.next = null;
		};
	}

	/** A frame drawn, at its media time, kept inside the clip (a loop played again). */
	shown(time: number): void {
		if (this.next !== null) return;
		this.time = Math.min(Math.max(0, time), this.duration || time);
		this.keepIn(time);
	}

	/** Playing past Out: from In again with Loop on, otherwise stopped at Out. */
	private keepIn(time: number): void {
		const v = this.video;
		if (!this.range || !v || v.paused || v.seeking || this.next !== null) return;
		const [first, last] = this.range;
		if (frameAt(time, this.rate) <= last) return;
		if (this.loop) this.seek(timeOf(first, this.rate, this.duration));
		else this.toFrame(last);
	}

	toggle(): void {
		const v = this.video;
		if (!v) return;
		if (v.paused) {
			const [first, last] = this.bounds;
			if (v.ended || v.currentTime >= this.duration - 1e-3 || (this.range && this.frame >= last)) this.seek(timeOf(first, this.rate, this.duration));
			void v.play().catch(() => {});
		} else v.pause();
	}

	pause(): void {
		this.video?.pause();
	}

	/** Go to a time, paused or playing. */
	seek(time: number): void {
		const v = this.video;
		if (!v) return;
		const to = Math.min(Math.max(0, time), Math.max(0, this.duration - 1e-3));
		this.time = to;
		if (v.seeking) this.next = to;
		else {
			this.next = null;
			v.currentTime = to;
		}
	}

	/** Go to a frame, from 0, paused. */
	toFrame(frame: number): void {
		this.pause();
		this.seek(timeOf(frame, this.rate, this.duration));
	}

	/** A frame on or back (Left and Right). */
	step(by: number): void {
		this.toFrame(this.frame + by);
	}

	/** The first or last frame, or In and Out while set (Shift+Left and Shift+Right). */
	toStart(): void {
		this.toFrame(this.bounds[0]);
	}

	toEnd(): void {
		this.toFrame(this.bounds[1]);
	}
}
