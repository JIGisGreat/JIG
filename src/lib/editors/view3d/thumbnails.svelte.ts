/* 3D files' thumbnails (docs/editors/file-browser/previews.md#3d-files): drawn by the 3D Viewer's
   renderer (`thumbnail-draw.ts`, loaded with three.js the first time one is), one at a time, and
   kept by the engine in its cache for the file as it is, so each is drawn once; the file's time and
   size in the address, so the copy the browser keeps for good is the file's as it is. A file asked
   for is shown by its icon until its thumbnail is there, and by its icon for good if it can't be
   drawn (one the engine can't read, or a page without WebGL). */

import { SvelteMap } from 'svelte/reactivity';
import { engineCall } from '#lib/app/engine.svelte.ts';
import { shown } from '#lib/app/picture-urls.ts';
import { q, type FileEntry } from '#lib/editors/files/files.svelte.ts';
import { glbUrl } from './view3d-space.svelte.ts';

type Pictured = Pick<FileEntry, 'path' | 'modified' | 'size'>;

/** A file larger than this is shown by its icon: reading it takes the engine a while. */
const LARGEST = 100_000_000;

/** Each thumbnail's address, by whether it's there to show. */
const known = new SvelteMap<string, boolean>();
/** The addresses asked about, so each is asked once. */
const asked = new Set<string>();
const waiting: { url: string; path: string; size: number }[] = [];
let drawing = false;

const thumbnailUrl = (e: Pictured, size: number) =>
	`/api/geometry/thumbnail?${q({ path: e.path, size: String(size), v: `${e.modified} ${e.size ?? ''}` })}`;

/** A 3D file's thumbnail `size` pixels square, once it's there; asked for, or drawn, the first
    time it's wanted. */
export function geometryPicture(e: Pictured, size: number): string | undefined {
	if ((e.size ?? 0) > LARGEST) return undefined;
	const url = thumbnailUrl(e, size);
	if (known.get(url)) return shown(url);
	if (!asked.has(url)) {
		asked.add(url);
		// Not while the page is drawn, which mustn't change what it reads.
		queueMicrotask(() => void ask(url, e.path, size));
	}
	return undefined;
}

/** Whether it's kept, by the browser or the engine; drawn if it isn't. */
async function ask(url: string, path: string, size: number): Promise<void> {
	try {
		const res = await fetch(url);
		if (res.status !== 204) return void known.set(url, res.ok);
	} catch {
		return void known.set(url, false);
	}
	waiting.push({ url, path, size });
	if (!drawing) void drawAll();
}

async function drawAll(): Promise<void> {
	drawing = true;
	try {
		for (let job = waiting.shift(); job; job = waiting.shift()) {
			try {
				await draw(job.path, job.size);
				known.set(job.url, true);
			} catch {
				known.set(job.url, false);
			}
		}
	} finally {
		drawing = false;
	}
}

async function draw(path: string, size: number): Promise<void> {
	const res = await fetch(glbUrl(path));
	if (!res.ok) throw new Error(res.statusText);
	const { drawThumbnail } = await import('./thumbnail-draw.ts');
	const png = await drawThumbnail(await res.arrayBuffer(), size);
	await engineCall('PUT', `/api/geometry/thumbnail?${q({ path, size: String(size) })}`, png, { quiet: true, rethrow: true });
}
