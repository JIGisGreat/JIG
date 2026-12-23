/* The window's one player (docs/editors/window/tray.md#sounds): Web Audio, an AudioContext made and
   started by the first click, tap or key, since browsers play nothing before one, and every sound
   through its source's gain, the events' or the interactions' volume, then one gain, the master
   volume (which media players follow too, `state/master-volume.ts`). A sound is fetched and decoded the first time it's played
   and kept while its pack is chosen; the events' sounds are fetched as the player starts and as
   another pack is chosen (`interactions.svelte.ts` hears the choice).

   `playEvent` is what the window hears (`events.ts`, the tray, a workflow's Play Sound), held back
   by Mute, Do Not Disturb and the event's switch; `playInteraction` what the user does
   (`interactions.svelte.ts`, undo, the node editor), held back by Mute and the interaction's
   switch; `playSound` plays any of a pack's sounds by name at a source's volume, held back by
   Mute alone (Preferences' Play). */

import { interfacePrefs } from '../interface.svelte.ts';
import { soundUrl, type Pack, type Sound } from './library.ts';
import { EVENT_SOUNDS, eventSound, gainOf, interactionHeard, INTERACTION_SOUNDS, INTERACTIONS, SOUND_EVENTS, sourceGain, type Interaction, type SoundEvent, type SoundSource } from './prefs.ts';

/** The same sound again this soon is left out rather than played over itself (ms). */
const AGAIN_AFTER = 80;
/** At most this many sounds at once. */
const VOICES = 8;

let context: AudioContext | null = null;
let master: GainNode | null = null;
/** Each source's gain, into the master's. */
let sources: Record<SoundSource, GainNode> | null = null;
let kept: Pack | null = null;
const buffers = new Map<Sound, Promise<AudioBuffer | null>>();
const lastPlayed = new Map<Sound, number>();
let playing = 0;

/** A pack's sound, decoded once; the kept sounds are dropped when another pack is chosen. */
function buffer(pack: Pack, sound: Sound): Promise<AudioBuffer | null> {
	if (kept !== pack) {
		buffers.clear();
		kept = pack;
	}
	const had = buffers.get(sound);
	if (had) return had;
	const ctx = context!;
	const got: Promise<AudioBuffer | null> = fetch(soundUrl(pack, sound))
		.then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(`${r.status}`))))
		.then((bytes) => ctx.decodeAudioData(bytes))
		.catch(() => {
			// Asked again next time, rather than kept as missing; only its own entry, never one
			// made since for another pack.
			if (buffers.get(sound) === got) buffers.delete(sound);
			return null;
		});
	buffers.set(sound, got);
	return got;
}

/** Play one of the chosen pack's sounds at a source's volume, unless muted. Nothing plays before
    the first click, tap or key, and a sound asked for then isn't kept to play late. */
export function playSound(sound: Sound, from: SoundSource = 'events'): void {
	const prefs = interfacePrefs.sounds;
	if (prefs.mute || !context || context.state !== 'running' || !master || !sources) return;
	const now = performance.now();
	if (now - (lastPlayed.get(sound) ?? -Infinity) < AGAIN_AFTER || playing >= VOICES) return;
	lastPlayed.set(sound, now);
	const ctx = context, all = master, out = sources[from], pack = prefs.pack;
	void buffer(pack, sound).then((b) => {
		const now = interfacePrefs.sounds;
		if (!b || now.mute || now.pack !== pack) return;
		all.gain.value = gainOf(now);
		out.gain.value = sourceGain(now, from);
		const source = ctx.createBufferSource();
		source.buffer = b;
		source.connect(out);
		playing++;
		source.onended = () => {
			playing--;
			source.disconnect();
		};
		source.start();
	});
}

/** The sound of something the window heard, as the user's settings and Do Not Disturb allow:
    the event's own, or `given` in its place (a workflow's), `null` for none. */
export function playEvent(event: SoundEvent, given?: Sound | null): void {
	const sound = eventSound(interfacePrefs.sounds, event, interfacePrefs.do_not_disturb, given);
	if (sound) playSound(sound);
}

/** The sound of something the user did, `sound` one of its kind's, if Interactions is on and
    its switch too. Cheap when off: nothing but the check. */
export function playInteraction(kind: Interaction, sound: Sound): void {
	if (interactionHeard(interfacePrefs.sounds, kind)) playSound(sound, 'interactions');
}

/** Fetch and decode sounds before they're first played (the interactions', as they're turned on),
    once the player has started. */
export function preload(sounds: readonly Sound[]): void {
	if (!context || context.state !== 'running') return;
	for (const sound of sounds) void buffer(interfacePrefs.sounds.pack, sound);
}

/** Fetch and decode the events' sounds of the chosen pack, once the player has started: as it
    starts, and as another pack is chosen, so they're ready before the first one comes. */
export function preloadEvents(): void {
	const sounds: Sound[] = [];
	for (const e of SOUND_EVENTS) {
		const sound = EVENT_SOUNDS[e];
		if (sound) sounds.push(sound);
	}
	preload(sounds);
}

/** Make the AudioContext on the first click, tap or key, and resume it if the browser suspends it.
    More than one gesture may call it (a press, then its release): once made it only resumes. */
function start(): void {
	if (!context) {
		try {
			context = new AudioContext();
		} catch {
			return stop(); // no Web Audio: the window stays silent
		}
		master = context.createGain();
		master.connect(context.destination);
		const into = (): GainNode => {
			const g = context!.createGain();
			g.connect(master!);
			return g;
		};
		sources = { events: into(), interactions: into() };
		// Suspended again (a phone's browser, put away): the next click, tap or key resumes it.
		context.onstatechange = () => (context?.state === 'running' ? started() : listen());
	}
	if (context.state === 'suspended') void context.resume();
	if (context.state === 'running') started();
}

function started(): void {
	stop();
	preloadEvents();
	if (interfacePrefs.sounds.interactions) preload(INTERACTIONS.flatMap((k) => INTERACTION_SOUNDS[k]));
}

/* The events that count as a user's activation: a touch's pointerdown doesn't (the HTML spec's
   activation-triggering events), so a tap starts the player on its pointerup or touchend. */
const GESTURES = ['pointerdown', 'pointerup', 'touchend', 'keydown'] as const;

function listen(): void {
	for (const g of GESTURES) window.addEventListener(g, start, true);
}

function stop(): void {
	for (const g of GESTURES) window.removeEventListener(g, start, true);
}

if (typeof window !== 'undefined') listen();
