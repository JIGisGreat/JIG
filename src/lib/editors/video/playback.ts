/* How the browser plays Media (docs/nodes/media/recipes.md#playing-media): the engine's answer, the
   file as it is or a proxy it makes in the cache, and following it, a proxy's progress as `proxies`
   changes until it's ready, asked for again every ten minutes while it's shown so the cache
   keeps it. A Preview of Media's (`graph/MediaView.svelte`) and the Media Player's. */

import { engineCallOrThrow, onDataChange } from '#lib/app/engine.svelte.ts';
import { shown } from '#lib/app/picture-urls.ts';
import { errorText, message } from '#lib/app/errors.ts';

/** How the engine plays Media (`POST /api/media/playback`): its file as it is, or a proxy's id,
    ready or being made, with what it gives. */
export interface Playback {
	file?: string;
	proxy?: string;
	/** The proxy's size, in percent. */
	size?: number;
	ready: boolean;
	progress?: number;
	duration: number;
	width: number;
	height: number;
	frame_rate: number;
	video: boolean;
	audio: boolean;
}

const askPlayback = (media: unknown, size: number) =>
	engineCallOrThrow<Playback>('POST', '/api/media/playback', { media, size });

/** Where the browser loads what the engine said to play. */
export const playbackUrl = (p: Playback): string =>
	p.file ? shown(`/api/files/raw?path=${encodeURIComponent(p.file)}`) : `/api/media/proxies/${p.proxy}`;

/** Sweeping keeps a proxy shown in the last hour. */
const KEEP_EVERY = 10 * 60 * 1000;

/** Ask how to play Media at a proxy's size (0 for Automatic) and follow the answer: `set` gets
    each, with an error's text when it can't be played. Returns what stops it. */
export function followPlayback(media: unknown, size: number, set: (playback: Playback | null, error: string) => void): () => void {
	let live = true;
	let now: Playback | null = null;
	const put = (p: Playback | null, error: string) => {
		now = p;
		if (live) set(p, error);
	};
	const ask = () => askPlayback(media, size).then((got) => put(got, ''), (e) => put(null, message(e)));
	void ask();
	const keep = setInterval(() => { if (now?.proxy) void ask(); }, KEEP_EVERY);
	const off = onDataChange((c) => {
		if (c.what !== 'proxies' || !c.proxy || !now || c.proxy.id !== now.proxy) return;
		if (c.proxy.error) put(now, errorText(c.proxy));
		else put({ ...now, progress: c.proxy.progress ?? now.progress, ready: !!c.proxy.ready }, '');
	});
	return () => {
		live = false;
		clearInterval(keep);
		off();
	};
}
