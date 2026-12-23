/* Media dropped on the Media Player from a File Browser (docs/editors/video-player.md#looking-at-it):
   a video or sound file opens in the area; anything else is said not to. */

import { report } from '#lib/app/engine.svelte.ts';
import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { FILE_DRAG_TYPE, baseName } from '../files/files.svelte.ts';
import { isMediaPath, showMedia } from './video-space.svelte.ts';

/** Whether a drag carries files from a File Browser. */
export const carriesFiles = (e: DragEvent): boolean => !!e.dataTransfer?.types.includes(FILE_DRAG_TYPE);

/** Open the first media file dropped, in the area. */
export function dropMedia(area: AreaLeaf, e: DragEvent): void {
	const paths = JSON.parse(e.dataTransfer?.getData(FILE_DRAG_TYPE) || '[]') as string[];
	const found = paths.find(isMediaPath);
	if (found) showMedia(area, { path: found, media: null, from: { name: baseName(found) } });
	else report('info', rpt('Only video and sound files open here.'), {}, 3000);
}
