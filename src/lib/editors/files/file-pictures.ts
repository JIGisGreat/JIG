/** A file's picture for a thumbnail (docs/editors/file-browser/previews.md#videos): an image as it
    is, a PDF's first page and a video's frame as the engine draws them small, a 3D file as the
    3D Viewer draws it (`view3d/thumbnails.svelte.ts`), the file's time
    and size in the address so the copy the browser keeps for good is the file's as it is. The
    File Browser's Thumbnails and a collection's files in the Resource Manager. */

import { shown } from '#lib/app/picture-urls.ts';
import { browserDraws, q, rawUrl, type FileEntry } from './files.svelte.ts';
import { isPdf, pdfPageUrl } from './pdf-view.ts';
import { geometryPicture } from '#lib/editors/view3d/thumbnails.svelte.ts';
import { isGeometryPath } from '#lib/editors/view3d/view3d-space.svelte.ts';

type Pictured = Pick<FileEntry, 'path' | 'kind' | 'extension' | 'mime' | 'modified' | 'size'>;

/** A picture larger than this is shown by its icon: the browser would read it whole. */
const LARGEST_IMAGE = 20_000_000;

/** Drawn at the next of these above the thumbnail's size on the screen, so a few sizes are
    drawn and kept rather than one for each step of the slider. */
const SIZES = [64, 128, 256, 512];

const drawnAt = (thumb: number) => SIZES.find((s) => s >= thumb * (globalThis.devicePixelRatio || 1)) ?? 512;

/** A video, by what the engine says it is; a `.ts` file is TypeScript more often than video. */
export const isVideo = (e: Pick<FileEntry, 'kind' | 'extension' | 'mime'>) =>
	e.kind === 'file' && e.mime.startsWith('video/') && e.extension.toLowerCase() !== 'ts';

/** A video's frame a tenth of the way in, `size` pixels on its longer side. */
export const videoThumbnailUrl = (e: Pick<FileEntry, 'path' | 'modified' | 'size'>, size: number) =>
	`/api/media/thumbnail?${q({ path: e.path, size: String(size), v: `${e.modified} ${e.size ?? ''}` })}`;

/** The picture for a file shown `thumb` pixels wide; none for a file without one. */
export function filePicture(e: Pictured, thumb: number): string | undefined {
	if (e.kind !== 'file') return undefined;
	if (e.mime.startsWith('image/')) return (e.size ?? 0) < LARGEST_IMAGE && browserDraws(e) ? shown(rawUrl(e.path)) : undefined;
	if (isPdf(e)) return shown(pdfPageUrl(e, drawnAt(thumb)));
	if (isVideo(e)) return shown(videoThumbnailUrl(e, drawnAt(thumb)));
	if (isGeometryPath(e.path)) return geometryPicture(e, drawnAt(thumb));
	return undefined;
}
