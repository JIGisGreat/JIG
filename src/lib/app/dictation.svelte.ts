/* Dictation (docs/editors/window/status-bar.md#dictation): the microphone recorded in the browser,
   a piece of a few seconds sent to the engine's dictation while you speak, each cut where it's
   quietest and its words given as they come, then the whole recording heard again when you stop,
   which settles them. One request at a time: what's said while one is out waits for the next. The
   sound is made 16 kHz mono here (`dictation-audio.ts`), so a piece is a small WAV.

   A voice note's recording (`voice-note.svelte.ts`) is heard by one too, for its words as it
   records: given the voice note's microphone, which it leaves on, it keeps nothing but what's
   waiting to be sent, isn't heard again (the engine hears the saved file), and passes the samples
   on for the voice note's waveform. */

import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { failure, message } from './errors.ts';
import { report } from './engine.svelte.ts';
import { loadedDefaults } from '#lib/graph/models.svelte.ts';
import { joined, loudness, quietest, RATE, Resampler, wav } from './dictation-audio.ts';
import { stopMedia } from './playing-media.svelte.ts';
import { stopReading } from './reading.svelte.ts';
import { stopVoiceNote } from './voice-note.svelte.ts';

// Seconds of speech in a piece sent while speaking, and how far back from its end the place to cut
// it is looked for.
const PIECE = 4;
const LOOK = 1;
// How loud a piece must be to be sent: quieter is silence, which Whisper would hear words in.
const QUIET = 0.005;
// The longest recording, in seconds; dictation stops itself there.
const MOST = 15 * 60;

// The microphone's samples, a few thousand at a time, sent from the audio thread.
const TAP = `registerProcessor('jig-dictation', class extends AudioWorkletProcessor {
	constructor() { super(); this.kept = []; this.n = 0; }
	process(inputs) {
		const c = inputs[0] && inputs[0][0];
		if (c) { this.kept.push(c.slice(0)); this.n += c.length; }
		if (this.n >= 4096) {
			const all = new Float32Array(this.n); let at = 0;
			for (const k of this.kept) { all.set(k, at); at += k.length; }
			this.port.postMessage(all, [all.buffer]); this.kept = []; this.n = 0;
		}
		return true;
	}
});`;

export type DictationPhase = 'off' | 'starting' | 'listening' | 'settling';

/** Whether the page may use the microphone: only a secure one, localhost or HTTPS. */
export const microphoneAllowed = (): boolean => !!(window.isSecureContext && navigator.mediaDevices?.getUserMedia);

/** What a recording that isn't dictation (a voice note's) wants of one. */
export interface Hearing {
	/** The samples, 16 kHz mono, as they come. */
	onsamples?: (samples: Float32Array) => void;
	/** A piece that couldn't be heard: no more are sent, but the samples still come. */
	onfailed?: (error: string) => void;
}

export class Dictation {
	phase = $state<DictationPhase>('off');
	/** Seconds recorded. */
	seconds = $state(0);

	private stream: MediaStream | null = null;
	private context: AudioContext | null = null;
	private resampler: Resampler | null = null;
	// Everything recorded, and what's recorded but not yet sent as a piece.
	private whole: Float32Array[] = [];
	private waiting: Float32Array[] = [];
	private pieces: string[] = [];
	private sending = false;
	// The language the first piece was heard in, which the next are heard in.
	private language = 'auto';
	// A recording's number, so what comes back after it stopped or another began is dropped.
	private take = 0;
	// A voice note's microphone, which isn't this one's to stop, and nothing kept to hear again.
	private shared = false;
	// Whether pieces are sent: not after a shared recording's couldn't be heard.
	private hears = true;

	/** `onheard` is given the words so far as each piece comes back, then the whole's, settled;
	    `onend` is called once it's off again, however it ended. */
	constructor(
		private readonly onheard: (text: string, settled: boolean) => void,
		private readonly onend: () => void = () => {},
		private readonly hearing: Hearing = {}
	) {}

	get on(): boolean {
		return this.phase !== 'off';
	}

	/** Start, from the microphone, or hearing `shared`, a voice note's, which is left on. */
	async start(shared?: MediaStream): Promise<void> {
		if (this.on) return;
		this.shared = !!shared;
		this.hears = true;
		if (!shared && !microphoneAllowed()) {
			return report('error', rpt('The microphone needs a secure page: open JIG at localhost or over HTTPS to dictate.'));
		}
		// A reply being read aloud or Media playing would be heard, and a voice note would hear
		// the words.
		if (!shared) stopReading();
		if (!shared) stopMedia();
		if (!shared) stopVoiceNote();
		this.phase = 'starting';
		this.sending = false;
		const take = ++this.take;
		try {
			if (!(await loadedDefaults()).speech) {
				throw new Error(rpt('Choose a speech model in Preferences › AI › Default Models to dictate.'));
			}
			const stream = shared ?? await navigator.mediaDevices.getUserMedia({
				audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true }
			});
			if (take !== this.take) return void (shared || stream.getTracks().forEach((t) => t.stop()));
			this.stream = stream;
			const context = (this.context = new AudioContext());
			const url = URL.createObjectURL(new Blob([TAP], { type: 'text/javascript' }));
			try {
				await context.audioWorklet.addModule(url);
			} finally {
				URL.revokeObjectURL(url);
			}
			if (take !== this.take) return;
			this.resampler = new Resampler(context.sampleRate);
			const tap = new AudioWorkletNode(context, 'jig-dictation');
			tap.port.onmessage = (e: MessageEvent<Float32Array>) => this.heard(take, e.data);
			context.createMediaStreamSource(stream).connect(tap);
			this.whole = [];
			this.waiting = [];
			this.pieces = [];
			this.language = 'auto';
			this.seconds = 0;
			this.phase = 'listening';
		} catch (e) {
			this.release();
			this.end();
			const why = e instanceof DOMException && e.name === 'NotAllowedError'
				? rpt('The microphone was refused: allow it for this page in the browser to dictate.')
				: message(e);
			if (shared && this.hearing.onfailed) this.hearing.onfailed(why);
			else report('error', rpt("Couldn't dictate: {error}", { error: why }));
		}
	}

	/** Stop recording, and hear the whole of it again, which settles the words. */
	async stop(): Promise<void> {
		if (this.phase !== 'listening' || this.shared) return this.cancel();
		const take = this.take;
		this.release();
		this.phase = 'settling';
		const all = joined(this.whole);
		this.whole = [];
		this.waiting = [];
		let text = this.pieces.join(' ');
		try {
			if (loudness(all) >= QUIET) text = (await this.ask(all, 'auto')).text;
		} catch (e) {
			report('error', rpt("Couldn't hear the whole recording again, so its pieces' words are kept: {error}", { error: message(e) }));
		}
		if (take !== this.take) return;
		this.onheard(text, true);
		this.end();
	}

	/** Stop without settling: what was heard so far stays as it is. */
	cancel(): void {
		this.take++;
		this.release();
		this.whole = [];
		this.waiting = [];
		this.end();
	}

	private end(): void {
		if (this.phase === 'off') return;
		this.phase = 'off';
		this.onend();
	}

	private release(): void {
		if (!this.shared) this.stream?.getTracks().forEach((t) => t.stop());
		void this.context?.close().catch(() => undefined);
		this.stream = null;
		this.context = null;
	}

	private heard(take: number, samples: Float32Array): void {
		if (take !== this.take || this.phase !== 'listening' || !this.resampler) return;
		const made = this.resampler.push(samples);
		if (!this.shared) this.whole.push(made);
		if (this.hears) this.waiting.push(made);
		this.seconds += made.length / RATE;
		this.hearing.onsamples?.(made);
		if (!this.shared && this.seconds >= MOST) return void this.stop();
		void this.sendPiece(take);
	}

	/** Send what's waiting once it's a piece long and nothing else is out. */
	private async sendPiece(take: number): Promise<void> {
		const length = this.waiting.reduce((n, p) => n + p.length, 0);
		if (this.sending || length < PIECE * RATE) return;
		const waiting = joined(this.waiting);
		const cut = quietest(waiting, waiting.length - LOOK * RATE);
		const piece = waiting.slice(0, cut);
		this.waiting = [waiting.slice(cut)];
		if (loudness(piece) < QUIET) return;
		this.sending = true;
		try {
			const got = await this.ask(piece, this.language);
			if (take !== this.take || this.phase !== 'listening') return;
			if (got.text) {
				this.pieces.push(got.text);
				if (this.language === 'auto') this.language = got.language;
				this.onheard(this.pieces.join(' '), false);
			}
		} catch (e) {
			if (take !== this.take) return;
			if (this.shared && this.hearing.onfailed) {
				this.hears = false;
				this.waiting = [];
				return this.hearing.onfailed(message(e));
			}
			this.cancel();
			report('error', rpt("Couldn't dictate: {error}", { error: message(e) }));
		} finally {
			if (take === this.take) this.sending = false;
		}
		if (take === this.take) void this.sendPiece(take);
	}

	private async ask(samples: Float32Array, language: string): Promise<{ text: string; language: string }> {
		const res = await fetch(`/api/speech/dictate?language=${encodeURIComponent(language)}`, {
			method: 'POST',
			headers: { 'content-type': 'audio/wav' },
			body: wav(samples)
		});
		const body = await res.json().catch(() => null);
		if (!res.ok) throw new Error((await failure(res, body)).message);
		return body;
	}
}
