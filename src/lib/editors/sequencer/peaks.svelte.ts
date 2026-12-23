/* Sounds' peaks for their waveforms (docs/editors/sequencer.md#waveforms), asked of the engine
   once a session for each file a strip shows (`/api/media/peaks`, which reads them once and keeps
   them in its cache), and asked again when the file changes (`cached.svelte.ts`). */

import { cached } from './cached.svelte.ts';
import type { Peaks } from './waveform.ts';

/** Each file's peaks, null when it has none to give (no sound, or it couldn't be read). */
const got = cached<Peaks | null>();

async function ask(path: string): Promise<Peaks | null> {
	try {
		const res = await fetch(`/api/media/peaks?${new URLSearchParams({ path })}`);
		return res.ok ? { per_second: Number(res.headers.get('x-per-second')) || 100, data: new Int8Array(await res.arrayBuffer()) } : null;
	} catch {
		return null;
	}
}

/** A file's peaks, asked for the first time they're wanted; undefined until they come. */
export function peaksOf(path: string): Peaks | null | undefined {
	return got.get(path, () => ask(path));
}
