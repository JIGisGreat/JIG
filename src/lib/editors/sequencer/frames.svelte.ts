/* Strips' frames for their thumbnails (docs/editors/sequencer.md#thumbnails): each file's shape,
   asked of the engine once a session (`/api/media/info`), and the address of a frame of it
   (`/api/media/frame`, which draws it once and keeps it in its cache), counted again when the
   file changes so the browser asks anew (`cached.svelte.ts`). */

import { shown } from '#lib/app/picture-urls.ts';
import { cached } from './cached.svelte.ts';

/** Each file's width over its height, null when it has no picture. */
const shapes = cached<number | null>();

async function ask(path: string): Promise<number | null> {
	try {
		const res = await fetch(`/api/media/info?${new URLSearchParams({ path })}`);
		const info = res.ok ? ((await res.json()) as { width?: number; height?: number }) : {};
		return info.width && info.height ? info.width / info.height : null;
	} catch {
		return null;
	}
}

/** A file's width over its height, asked for the first time it's wanted; undefined until it
    comes, null when it has no picture. */
export function aspectOf(path: string): number | null | undefined {
	return shapes.get(path, () => ask(path));
}

/** The address of a file's frame `seconds` in, `size` pixels on its longer side. */
export function frameUrl(path: string, seconds: number, size: number): string {
	const at = String(Math.round(seconds * 1000) / 1000);
	return shown(`/api/media/frame?${new URLSearchParams({ path, at, size: String(size), v: String(shapes.changes(path)) })}`);
}
