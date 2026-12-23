/* MIDI strips heard (docs/editors/sequencer.md#midi-strips): the synth's WAV of a MIDI file at a
   sequence's Tempo, which the engine makes once in the cache (`GET /api/media/synth`), played as
   any sound strip's file is. Asked again every ten minutes while it's played, so the cache keeps
   it, and when the file changes, as its notes may be new (`cached.svelte.ts`). */

import { engineCallOrThrow } from '#lib/app/engine.svelte.ts';
import { message } from '#lib/app/errors.ts';
import { cached } from './cached.svelte.ts';

interface Played {
	/** The WAV, null until it's made or when it can't be. */
	path: string | null;
	error: string;
	asked: number;
}

/** Sweeping keeps a WAV asked for in the last hour. */
const KEEP_EVERY = 10 * 60 * 1000;
const got = cached<Played>((key) => key.slice(key.indexOf('\n') + 1));
const stale = (played: Played) => Date.now() - played.asked > KEEP_EVERY;

async function ask(path: string, tempo: number, key: string): Promise<Played> {
	try {
		const made = await engineCallOrThrow<{ path: string }>('GET', `/api/media/synth?${new URLSearchParams({ path, tempo: String(tempo) })}`);
		return { path: made.path, error: '', asked: Date.now() };
	} catch (e) {
		// The WAV it had, if the file hasn't changed since (when it's forgotten, so none).
		return { path: got.peek(key)?.path ?? null, error: message(e), asked: Date.now() };
	}
}

/** The synth's WAV of a MIDI file at a tempo: its path once made, null till then; `error` says
    why it can't be. Asked for the first time it's wanted, and again every ten minutes. */
export function playedOf(path: string, tempo: number): { path: string | null; error: string } {
	const key = `${tempo}\n${path}`;
	return got.get(key, () => ask(path, tempo, key), stale) ?? { path: null, error: '' };
}
