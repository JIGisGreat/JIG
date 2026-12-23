/* Reading aloud (docs/editors/chat/composer.md#reading-aloud): one voice for the window, so a reply
   read stops the one before. The reply's Markdown is made words (`spoken-text.ts`) and cut into
   pieces, each said by the engine's default voice model (`POST /api/speech/speak`, a WAV) and
   played in turn, the next asked for while one plays, so the first is heard in a moment however
   long the reply, under the master volume. Dictating stops it, so the microphone doesn't hear it. */

import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { heardAt, letGo } from '#lib/state/master-volume.ts';
import { failure, message } from './errors.ts';
import { report } from './engine.svelte.ts';
import { spokenPieces, spokenText } from './spoken-text.ts';

export type ReadingPhase = 'off' | 'starting' | 'speaking';

/** What's being read: its id (a message's), and whether it's heard yet. Reactive. */
export const reading = $state<{ id: string | null; phase: ReadingPhase }>({ id: null, phase: 'off' });

// A reading's number, so what comes back after it stopped or another began is dropped.
let take = 0;
let asking: AbortController | null = null;
let playing: { audio: HTMLAudioElement; done: () => void } | null = null;

/** Read `markdown` aloud in `voice` (one of Speak Text's, empty for Phonon's default), as `id`;
    reading `id` again stops it. */
export async function readAloud(id: string, markdown: string, voice = ''): Promise<void> {
	if (reading.id === id) return stopReading();
	stopReading();
	const pieces = spokenPieces(spokenText(markdown));
	if (!pieces.length) return report('info', rpt('There are no words in it to read aloud.'));
	const mine = ++take;
	const ask = (asking = new AbortController());
	reading.id = id;
	reading.phase = 'starting';
	const said = async (text: string): Promise<string> => {
		const res = await fetch('/api/speech/speak', {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ text, voice }),
			signal: ask.signal
		});
		if (!res.ok) throw new Error((await failure(res, await res.json().catch(() => null))).message);
		return URL.createObjectURL(await res.blob());
	};
	let next: Promise<string> | null = said(pieces[0]);
	try {
		for (let i = 0; next; i++) {
			const url = await next;
			next = i + 1 < pieces.length ? said(pieces[i + 1]) : null;
			// Stopped meanwhile, it's waited on below; a failure then isn't said.
			next?.catch(() => undefined);
			if (mine !== take) return URL.revokeObjectURL(url);
			reading.phase = 'speaking';
			try {
				await play(url);
			} finally {
				URL.revokeObjectURL(url);
			}
			if (mine !== take) return;
		}
	} catch (e) {
		if (mine === take) report('error', rpt("Couldn't read it aloud: {error}", { error: message(e) }));
	} finally {
		if (mine === take) end();
	}
}

/** Stop reading, whatever's read. */
export function stopReading(): void {
	if (reading.phase === 'off') return;
	take++;
	asking?.abort();
	playing?.audio.pause();
	playing?.done();
	end();
}

function end(): void {
	asking = null;
	playing = null;
	reading.id = null;
	reading.phase = 'off';
}

/** Play a WAV until it ends, or it's stopped. */
function play(url: string): Promise<void> {
	return new Promise((resolve, reject) => {
		const audio = new Audio(url);
		// Under the master volume, followed while it plays.
		heardAt(audio, 1);
		const done = () => {
			letGo(audio);
			resolve();
		};
		playing = { audio, done };
		audio.onended = done;
		audio.onerror = () => {
			letGo(audio);
			reject(new Error(rpt("The browser couldn't play the speech.")));
		};
		audio.play().catch(reject);
	});
}
