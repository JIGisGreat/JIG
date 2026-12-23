/* The sounds' settings (docs/editors/preferences/interface.md#sounds), kept with Preferences ›
   Interface's in the layout as `sounds`, and which events and interactions make which sound. No
   runes, so it's tested on its own. */

import { DEFAULT_PACK, isPack, isSound, type Pack, type Sound } from './library.ts';

/** What the window hears that makes a sound (docs/editors/window/tray.md#sounds), each switched on
    or off on its own. */
export type SoundEvent = 'notification' | 'finished' | 'failed' | 'reply' | 'mail' | 'approval' | 'download' | 'workflow';

/** Each event's sound, in the order Preferences lists them; a workflow's Play Sound names its own. */
export const EVENT_SOUNDS: Record<SoundEvent, Sound | null> = {
	notification: 'notification',
	finished: 'complete',
	failed: 'error',
	reply: 'receive',
	mail: 'receive',
	approval: 'warning',
	download: 'complete',
	workflow: null
};

export const SOUND_EVENTS = Object.keys(EVENT_SOUNDS) as SoundEvent[];

/** What the window does that makes a sound when Interactions is on
    (docs/editors/window/tray.md#sounds), each switched off on its own. */
export type Interaction = 'press' | 'toggle' | 'menu' | 'undo' | 'delete' | 'drag' | 'snap' | 'hover';

/** Each interaction's sounds, in the order Preferences lists them: the first its own, or a pair's
    first (on, open, undo, picking up) with the second its other (off, close, redo, dropping). */
export const INTERACTION_SOUNDS: Record<Interaction, readonly Sound[]> = {
	press: ['press'],
	toggle: ['toggle-on', 'toggle-off', 'check', 'uncheck'],
	menu: ['open', 'close'],
	undo: ['undo', 'redo'],
	delete: ['delete'],
	drag: ['drag-start', 'drop'],
	snap: ['snap'],
	hover: ['hover']
};

export const INTERACTIONS = Object.keys(INTERACTION_SOUNDS) as Interaction[];

/** The sound Play and the tray's volume let you hear. */
export const PREVIEW_SOUND: Sound = 'notification';

export interface SoundPrefs {
	pack: Pack;
	/** The master volume, 0 to 100 (%): every sound's, media players' too. */
	volume: number;
	/** The events' own volume and the interactions', 0 to 100 (%), under the master's. */
	event_volume: number;
	interaction_volume: number;
	/** No sound at all. */
	mute: boolean;
	/** Events make sounds, those in `off` aside. */
	events: boolean;
	/** The events turned off one at a time. */
	off: SoundEvent[];
	/** Interactions make sounds, those in `interactions_off` aside; off by default. */
	interactions: boolean;
	/** The interactions turned off one at a time. */
	interactions_off: Interaction[];
}

export const VOLUME = { default: 70, min: 0, max: 100 };
/** The events' and the interactions' own volumes by default: notifications loud, clicks quiet. */
export const SOURCE_VOLUME = { events: 100, interactions: 50 };

/** What plays through the window's player, each at its own volume. */
export type SoundSource = keyof typeof SOURCE_VOLUME;

export const DEFAULT_SOUNDS: SoundPrefs = {
	pack: DEFAULT_PACK,
	volume: VOLUME.default,
	event_volume: SOURCE_VOLUME.events,
	interaction_volume: SOURCE_VOLUME.interactions,
	mute: false,
	events: true,
	off: [],
	interactions: false,
	interactions_off: []
};

/** A saved volume as a whole percentage, or `fallback` for none. */
const percent = (saved: unknown, fallback: number): number =>
	typeof saved === 'number' && Number.isFinite(saved) ? Math.round(Math.min(VOLUME.max, Math.max(VOLUME.min, saved))) : fallback;

/** Saved settings, keeping defaults for what's missing or unknown. */
export function asSounds(saved: unknown): SoundPrefs {
	const s = (saved && typeof saved === 'object' ? saved : {}) as Record<string, unknown>;
	const within = <T extends string>(saved: unknown, all: readonly T[]): T[] => (Array.isArray(saved) ? all.filter((x) => saved.includes(x)) : []);
	return {
		pack: isPack(s.pack) ? s.pack : DEFAULT_PACK,
		volume: percent(s.volume, VOLUME.default),
		event_volume: percent(s.event_volume, SOURCE_VOLUME.events),
		interaction_volume: percent(s.interaction_volume, SOURCE_VOLUME.interactions),
		mute: s.mute === true,
		events: s.events !== false,
		off: within(s.off, SOUND_EVENTS),
		interactions: s.interactions === true,
		interactions_off: within(s.interactions_off, INTERACTIONS)
	};
}

/** The sound an event makes now, or none: Mute silences everything, Do Not Disturb every event,
    and Events and its switches theirs. `given` is the one a workflow names in place of the
    event's own (a Notify's Sound, Play Sound's): `null` for none. */
export function eventSound(prefs: SoundPrefs, event: SoundEvent, doNotDisturb: boolean, given?: Sound | null): Sound | null {
	if (prefs.mute || doNotDisturb || !prefs.events || prefs.off.includes(event)) return null;
	return given === undefined ? EVENT_SOUNDS[event] : given;
}

/** Whether an interaction makes its sound now: Mute silences it, and Interactions and its switches
    theirs. Do Not Disturb doesn't, as it's what the user does, not what comes to them. */
export function interactionHeard(prefs: SoundPrefs, kind: Interaction): boolean {
	return !prefs.mute && prefs.interactions && !prefs.interactions_off.includes(kind);
}

/** A notification's sound as the engine sends it: empty or unknown for its kind's (`undefined`),
    `none` for none (`null`), or one of the library's. */
export function noticeSound(sound: unknown): Sound | null | undefined {
	if (sound === 'none') return null;
	return isSound(sound) ? sound : undefined;
}

/** The master volume, 0 to 1, Mute as 0: every sound's, media players' too. */
export const gainOf = (prefs: SoundPrefs): number => (prefs.mute ? 0 : prefs.volume / 100);

/** The events' or the interactions' own volume, 0 to 1, played under the master's. */
export const sourceGain = (prefs: SoundPrefs, source: SoundSource): number => (source === 'events' ? prefs.event_volume : prefs.interaction_volume) / 100;
