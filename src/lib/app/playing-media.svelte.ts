/* A workflow's Play Media (docs/architecture/operations/window.md#play-media): the `media` window
   event for this tab, its sound played in the background under the master volume, one
   at a time, a new one in place of what's playing. What it plays is what a Preview plays
   (`editors/video/playback.ts`): the file as it is, or a proxy of its sound alone, waited for while
   the engine makes it. An `<audio>` plays a video's file as its sound alone. Mute holds it back, Do
   Not Disturb doesn't: it's played on purpose. The status bar shows it, and stops it. */

import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { heardAt, letGo } from '#lib/state/master-volume.ts';
import { playbackUrl, type Playback } from '#lib/editors/video/playback.ts';
import { CLIENT_ID, onDataChange, onWindowEvent, report } from './engine.svelte.ts';
import { errorText } from './errors.ts';
import { interfacePrefs } from './interface.svelte.ts';

export type PlayingPhase = 'off' | 'preparing' | 'playing';

/** What's playing: its name, whether it's heard yet, and a proxy's progress till then. Reactive. */
export const playingMedia = $state<{ name: string; phase: PlayingPhase; progress: number }>({ name: '', phase: 'off', progress: 0 });

let audio: HTMLAudioElement | null = null;
/** A proxy being made, played when it's ready. */
let waiting: Playback | null = null;

/** Play `playback`'s sound as `name`, in place of what's playing; nothing while muted, saying so. */
export function playMedia(name: string, playback: Playback): void {
	stopMedia();
	if (interfacePrefs.sounds.mute) return report('info', rpt('“{name}” wasn’t played: sound is muted', { name }));
	playingMedia.name = name;
	if (playback.ready) return start(playback);
	waiting = playback;
	playingMedia.phase = 'preparing';
	playingMedia.progress = playback.progress ?? 0;
}

/** Stop what's playing, or waiting to. */
export function stopMedia(): void {
	waiting = null;
	if (audio) {
		const el = audio;
		audio = null;
		el.pause();
		letGo(el);
		el.removeAttribute('src');
	}
	playingMedia.name = '';
	playingMedia.phase = 'off';
	playingMedia.progress = 0;
}

function start(playback: Playback): void {
	const name = playingMedia.name;
	const el = new Audio(playbackUrl(playback));
	audio = el;
	// Under the master volume, followed while it plays: Mute, as 0, silences it meanwhile.
	heardAt(el, 1);
	playingMedia.phase = 'playing';
	const failed = (text: string) => {
		if (audio !== el) return;
		stopMedia();
		report('error', text);
	};
	el.onended = () => { if (audio === el) stopMedia(); };
	el.onerror = () => failed(rpt("The browser couldn't play “{name}”.", { name }));
	el.play().catch((e: unknown) => {
		// Before a click, tap or key in this tab, the browser plays nothing.
		if (e instanceof DOMException && e.name === 'NotAllowedError') failed(rpt("The browser wouldn't play “{name}” before the page was clicked.", { name }));
	});
}

onWindowEvent((m) => {
	if (m.type === 'media' && (!m.window || m.window === CLIENT_ID)) playMedia(m.name, m.playback);
});

onDataChange((c) => {
	if (c.what !== 'proxies' || !c.proxy || !waiting || c.proxy.id !== waiting.proxy) return;
	if (c.proxy.error) {
		const name = playingMedia.name;
		stopMedia();
		report('error', rpt("Couldn't play “{name}”: {error}", { name, error: errorText(c.proxy) }));
	} else if (c.proxy.ready) {
		const ready = waiting;
		waiting = null;
		start(ready);
	} else playingMedia.progress = c.proxy.progress ?? playingMedia.progress;
});
