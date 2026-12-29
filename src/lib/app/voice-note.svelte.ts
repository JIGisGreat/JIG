/* Voice notes (docs/editors/file-browser/previews.md#voice-notes): one recording for the window,
   from the microphone into a folder. The browser records it compressed (MediaRecorder); stopped,
   it's sent to `POST /api/speech/note`, which saves it as an M4A named for when it was made and its
   words, heard by the default speech model, beside it in a `.txt`. It and dictation share the
   microphone, so one starting stops the other, and a reply read aloud stops so it isn't heard.

   While it records, a pop-up (`VoiceNotePopup.svelte`) shows its time, the microphone's waveform
   and its words: the same microphone heard by a `Dictation` of its own, a few seconds at a time,
   its samples gathered into peaks as the Video Sequencer's waveforms are drawn from. */

import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { loadedDefaults } from '#lib/graph/models.svelte.ts';
import { failure, message } from './errors.ts';
import { report } from './engine.svelte.ts';
import { Gathering } from '#lib/editors/sequencer/waveform.ts';
import { dictation } from './dictating.svelte.ts';
import { Dictation, microphoneAllowed } from './dictation.svelte.ts';
import { RATE } from './dictation-audio.ts';
import { stopMedia } from './playing-media.svelte.ts';
import { stopReading } from './reading.svelte.ts';

/** Where a voice note goes when it isn't recorded from a File Browser: a folder in the files
    folder, made the first time. */
export const VOICE_NOTES = 'Voice Notes';
// The longest voice note, in seconds; recording stops itself there.
const MOST = 60 * 60;
// What the browser records in, the first it can: Opus in WebM or Ogg, else AAC.
const TYPES = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4'];

export type VoiceNotePhase = 'off' | 'starting' | 'recording' | 'saving';

/** The voice note being recorded: its phase, seconds and folder; its words heard so far, or why
    they couldn't be; how much of its waveform is gathered (`heard`, its peaks); and whether its
    pop-up was hidden. Reactive. */
export const voiceNote = $state<{
	phase: VoiceNotePhase;
	seconds: number;
	folder: string;
	words: string;
	unheard: string;
	gathered: number;
	hidden: boolean;
}>({ phase: 'off', seconds: 0, folder: '', words: '', unheard: '', gathered: 0, hidden: false });

/** The voice note's waveform so far, at 16 kHz; `voiceNote.gathered` follows it. */
export let heard = new Gathering(RATE);

let recorder: MediaRecorder | null = null;
let stream: MediaStream | null = null;
let clock: ReturnType<typeof setInterval> | null = null;
// Hearing its words as it records, made the first time (dictation's module imports this one).
let hearing: Dictation | null = null;

function words(): Dictation {
	return (hearing ??= new Dictation(
		(text) => {
			voiceNote.words = text;
		},
		() => {},
		{
			onsamples: (samples) => {
				heard.push(samples);
				voiceNote.gathered = heard.seconds;
			},
			onfailed: (error) => {
				voiceNote.unheard = error;
			}
		}
	));
}

/** Start a voice note into `folder` (relative to the files folder, `Voice Notes` when not given),
    or stop and save the one being recorded. */
export async function toggleVoiceNote(folder = VOICE_NOTES): Promise<void> {
	if (voiceNote.phase === 'recording') return stopVoiceNote();
	if (voiceNote.phase !== 'off') return;
	if (!microphoneAllowed()) {
		return report('error', rpt('The microphone needs a secure page: open JIG at localhost or over HTTPS to record a voice note.'));
	}
	if (dictation.on) await dictation.stop();
	stopReading();
	stopMedia();
	voiceNote.phase = 'starting';
	voiceNote.folder = folder;
	voiceNote.seconds = 0;
	voiceNote.words = voiceNote.unheard = '';
	voiceNote.gathered = 0;
	voiceNote.hidden = false;
	heard = new Gathering(RATE);
	try {
		if (!(await loadedDefaults()).speech) {
			throw new Error(rpt('Choose a speech model in Preferences › AI › Default Models to record a voice note.'));
		}
		stream = await navigator.mediaDevices.getUserMedia({
			audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true }
		});
		const mimeType = TYPES.find((type) => MediaRecorder.isTypeSupported(type));
		const made = (recorder = new MediaRecorder(stream, mimeType ? { mimeType } : {}));
		const chunks: Blob[] = [];
		made.ondataavailable = (e) => e.data.size && chunks.push(e.data);
		made.onstop = () => void save(new Blob(chunks, { type: made.mimeType }));
		made.start(1000);
		const began = Date.now();
		clock = setInterval(() => {
			voiceNote.seconds = (Date.now() - began) / 1000;
			if (voiceNote.seconds >= MOST) stopVoiceNote();
		}, 250);
		voiceNote.phase = 'recording';
		void words().start(stream);
	} catch (e) {
		release();
		voiceNote.phase = 'off';
		const why = e instanceof DOMException && e.name === 'NotAllowedError'
			? rpt('The microphone was refused: allow it for this page in the browser to record a voice note.')
			: message(e);
		report('error', rpt("Couldn't record a voice note: {error}", { error: why }));
	}
}

/** Stop recording, and save what was recorded. */
export function stopVoiceNote(): void {
	if (voiceNote.phase !== 'recording' || !recorder) return;
	voiceNote.phase = 'saving';
	recorder.stop();
	release();
}

function release(): void {
	if (clock) clearInterval(clock);
	clock = null;
	hearing?.cancel();
	stream?.getTracks().forEach((t) => t.stop());
	stream = null;
	recorder = null;
}

async function save(recording: Blob): Promise<void> {
	try {
		const res = await fetch(`/api/speech/note?folder=${encodeURIComponent(voiceNote.folder)}`, {
			method: 'POST',
			headers: { 'content-type': recording.type || 'application/octet-stream' },
			body: recording
		});
		const body = await res.json().catch(() => null);
		if (!res.ok) throw new Error((await failure(res, body)).message);
		const [name, folder] = String(body.sound).split(/[/\\]/).reverse();
		report('info', body.text
			? rpt('Saved {name} in {folder}, with its words beside it.', { name, folder })
			: rpt('Saved {name} in {folder}, but no words were heard in it.', { name, folder }));
	} catch (e) {
		report('error', rpt("Couldn't save the voice note: {error}", { error: message(e) }));
	} finally {
		voiceNote.phase = 'off';
	}
}
