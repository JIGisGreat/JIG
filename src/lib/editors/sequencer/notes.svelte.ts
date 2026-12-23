/* MIDI files' notes for their strips (docs/editors/sequencer.md#midi-strips), asked of the engine
   once a session for each file a strip shows (`/api/media/notes`, in beats), and asked again
   when the file changes (`cached.svelte.ts`). */

import { cached } from './cached.svelte.ts';
import type { MidiNotes } from './notes.ts';

/** Each file's notes, null when it has none to give (it couldn't be read). */
const got = cached<MidiNotes | null>();

async function ask(path: string): Promise<MidiNotes | null> {
	try {
		const res = await fetch(`/api/media/notes?${new URLSearchParams({ path, steps_per_beat: '1' })}`);
		return res.ok ? ((await res.json()) as MidiNotes) : null;
	} catch {
		return null;
	}
}

/** A file's notes, asked for the first time they're wanted; undefined until they come. */
export function notesOf(path: string): MidiNotes | null | undefined {
	return got.get(path, () => ask(path));
}
