/* Images where values are shown (docs/graph/images/image-values.md#preview): a reference's picture,
   shown full size over the window (ImageOverlay.svelte), and its menu, Copy Reference, Save As,
   which saves through Save Image's operation, and Keep as Resource, Import Image's, left out for
   one kept already. The Resource Manager offers an image's too. */

import { engineCall, report } from '#lib/app/engine.svelte.ts';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import { copyText } from '#lib/utils/clipboard.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { importImage, isKept } from '#lib/editors/assets/images.svelte.ts';
import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';

const REFERENCE = /^image:([0-9a-f]{16})$/;

/** Whether a value is an image's reference, `image:<id>`. */
export const isImage = (value: unknown): value is string => typeof value === 'string' && REFERENCE.test(value);

/** Where the engine serves a reference's picture; a message's from its chat's copy once the
    cache has let it go (docs/ai/models/replies-and-embeddings.md#images-in-messages). */
export const imageUrl = (ref: string, chat?: string): string =>
	`/api/images/${ref.slice('image:'.length)}${chat ? `?chat=${encodeURIComponent(chat)}` : ''}`;

/** Where the engine serves a reference's picture made small, its longer side `size` pixels
    (64, 128, 256 or 512): a grid's tiles. */
export const thumbUrl = (ref: string, size: 64 | 128 | 256 | 512, chat?: string): string =>
	`${imageUrl(ref, chat)}${chat ? '&' : '?'}size=${size}`;

/** The image a Preview showed last, in any workflow, for an Image Viewer set to follow it, as
    Blender's Image Editor follows the Viewer node (docs/editors/image-viewer.md#following-a-preview):
    its reference (the first, for a list), the Preview's engine path, and its workflow's name. */
export const lastPreview = $state<{ ref: string | null; node: string; workflow: string }>({ ref: null, node: '', workflow: '' });

/** A Preview's value seen in a run: kept as `lastPreview` when it's an image or a list of them. */
export function previewed(value: unknown, node: string, workflow: string): void {
	const ref = isImage(value) ? value : Array.isArray(value) && isImage(value[0]) ? value[0] : null;
	if (!ref) return;
	lastPreview.ref = ref;
	lastPreview.node = node;
	lastPreview.workflow = workflow;
}

/** The picture shown full size, and the one Save As is asking where to save. */
export const imageView = $state<{ shown: string | null; saving: string | null; name?: string }>({ shown: null, saving: null });

export function imageItems(ref: string): MenuButtonItem[] {
	const items: MenuButtonItem[] = [
		{ id: 'view', label: t('View Full Size'), icon: 'lucide:maximize-2', onclick: () => { imageView.shown = ref; } },
		// A wall display has no Image Viewer to open it in.
		...(onWall() ? [] : [{
			id: 'viewer',
			label: t('Open in Image Viewer'),
			icon: 'lucide:image',
			onclick: () => {
				imageView.shown = null;
				void import('#lib/editors/image/image-space.svelte.ts').then((m) => m.openImage(ref));
			}
		}]),
		{ id: 'copy', label: t('Copy Reference'), icon: 'lucide:copy', separator: true, onclick: () => void copyReference(ref) },
		{
			id: 'save_as',
			label: t('Save As…'),
			icon: 'lucide:save',
			onclick: () => {
				imageView.shown = null;
				imageView.saving = ref;
			}
		},
		{
			id: 'keep',
			label: t('Keep as Resource'),
			icon: 'lucide:image-plus',
			description: tip('In the Resource Manager’s Images, cleaned up and made WebP'),
			onclick: () => void importImage(ref).then((made) => made && report('info', rpt('Kept “{name}” in Images.', { name: made.name }), {}, 3000))
		}
	];
	// A wall display keeps nothing in the Resource Manager
	// (docs/editors/dashboard/wall-display.md#editors-on-a-wall).
	return isKept(ref) || onWall() ? items.filter((i) => i.id !== 'keep') : items;
}

/** What the Resource Manager adds for a kept image after its View Full Size. */
export const keptImageItems = (ref: string): MenuButtonItem[] => imageItems(ref).filter((i) => i.id === 'viewer' || i.id === 'copy' || i.id === 'save_as');

async function copyReference(ref: string): Promise<void> {
	try {
		await copyText(ref);
		report('info', rpt('Copied the reference.'), {}, 2000);
	} catch {
		report('error', rpt("Couldn't copy: the browser didn't allow it."));
	}
}

/** Save a picture to a path picked in the file dialog, with Format's extension. */
/** Save As's settings, Save Image's: Quality is JPEG's and WebP's, Depth and Compression EXR's. */
export interface ImageSaving {
	format: string;
	quality: number;
	depth: string;
	compression: string;
}

export async function saveImage(ref: string, path: string, saving: ImageSaving): Promise<void> {
	const done = await engineCall<{ path: string }>('POST', `${imageUrl(ref)}/save`, { path, ...saving });
	if (done) report('info', rpt('Saved {path}.', { path: done.path }), {}, 3000);
}
