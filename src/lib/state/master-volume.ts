/* The master volume every sound plays under (docs/editors/window/tray.md#sounds): media players'
   too, so at a master of 50% a player at 100% plays at 50%. The window sets it from Preferences'
   sounds (`setMasterGain`, Mute as 0); a `<video>` or `<audio>` is heard at its own volume times it
   through `heardAt`, and set again as the master changes, until `letGo`. What mixes its own sound
   (the Video Sequencer's) reads `masterGain()` as it levels it, or follows it with `onMasterGain`.
   No runes, so the design system's players use it and it's tested on its own. */

/** What `heardAt` sets: a media element's volume, or a stand-in for one. */
export interface Heard {
	volume: number;
}

let gain = 1;
const heard = new Map<Heard, number>();
const followers = new Set<(gain: number) => void>();

/** A source's own volume (0 to 1, or more for a mix's gain) under the master's, as an element's
    volume takes it: 0 to 1. */
export const scaled = (own: number, master: number): number => Math.min(1, Math.max(0, own * master));

/** The master volume now, 0 to 1, Mute as 0. */
export const masterGain = (): number => gain;

/** Set the master volume, and every element heard under it with it. */
export function setMasterGain(next: number): void {
	const g = Number.isFinite(next) ? Math.min(1, Math.max(0, next)) : 1;
	if (g === gain) return;
	gain = g;
	for (const [el, own] of heard) el.volume = scaled(own, gain);
	for (const f of followers) f(gain);
}

/** Play an element at its own volume under the master's, and keep it so as the master changes,
    until `letGo`. Called again as its own volume changes. */
export function heardAt(el: Heard, own: number): void {
	heard.set(el, own);
	el.volume = scaled(own, gain);
}

/** Stop following an element, as it goes. */
export function letGo(el: Heard): void {
	heard.delete(el);
}

/** Be told each time the master changes; returns what stops it. */
export function onMasterGain(f: (gain: number) => void): () => void {
	followers.add(f);
	return () => followers.delete(f);
}
