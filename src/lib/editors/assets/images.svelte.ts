/* Images kept as resources (docs/graph/images/image-values.md#images-as-resources): the engine's
   list, and importing (a file, a reference, or a picture dropped from this computer), changing and
   deleting them, each an undo step. An image's key is its reference, `image:<id>`. */

import { engineCall, onDataChange, report } from '#lib/app/engine.svelte.ts';
import { history } from '#lib/app/undo.svelte.ts';
import { newName, rpt, t } from '#lib/i18n/i18n.svelte.ts';

export interface ImageResource {
	key: string;
	name: string;
	description: string;
	catalogue: string | null;
	width: number;
	height: number;
	/** When its record last changed (ISO). */
	updated: string;
}

export const imageResources = $state<{ list: ImageResource[]; loaded: boolean }>({ list: [], loaded: false });

const id = (key: string) => key.slice('image:'.length);

/** Where a tile's small copy is served. */
export const thumbnailUrl = (key: string): string => `/api/resources/images/${id(key)}/thumbnail`;

export async function loadImages(): Promise<void> {
	const body = await engineCall<{ images: ImageResource[] }>('GET', '/api/resources/images', undefined, { quiet: true });
	if (!body) return;
	imageResources.list = body.images;
	imageResources.loaded = true;
}

onDataChange((c) => {
	if (c.what === 'images' || c.what === 'catalogues' || c.what === 'reset' || c.what === '*') void loadImages();
});

/** Whether an image's reference is one kept as a resource. */
export const isKept = (key: string): boolean => imageResources.list.some((i) => i.key === key);

/** Undo an import by deleting it, redo by importing it again by its key: a deleted image's
    picture is kept in the engine's cache a while
    (docs/graph/images/image-values.md#images-as-resources). */
function pushImport(made: ImageResource, into: typeof history.into): void {
	const again = { value: made.key, name: made.name, catalogue: made.catalogue, description: made.description };
	history.push({
		name: t('Import Image'),
		undo: async () => void (await engineCall('DELETE', `/api/resources/images/${id(made.key)}`)),
		redo: async () => void (await engineCall('POST', '/api/resources/images', again))
	}, into);
}

async function imported(made: ImageResource | null, was: boolean, into: typeof history.into, quiet = false): Promise<ImageResource | null> {
	if (!made) return null;
	await loadImages();
	if (!was) pushImport(made, into);
	else if (!quiet) report('info', rpt('“{name}” is kept already.', { name: made.name }), {}, 3000);
	return made;
}

/** Keep an image as a resource: a file's path or an image's reference. One that's there already
    is found, said unless `quiet` (a picture placed on a canvas). */
export async function importImage(value: string, catalogue: string | null = null, name = '', quiet = false): Promise<ImageResource | null> {
	const into = history.into;
	const was = value.startsWith('image:') && isKept(value);
	const made = await engineCall<ImageResource>('POST', '/api/resources/images', { value, name, catalogue });
	return imported(made, was || (!!made && isKept(made.key)), into, quiet);
}

/** Keep a picture dropped from this computer as a resource. */
export async function uploadImage(file: File, catalogue: string | null = null, quiet = false): Promise<ImageResource | null> {
	const into = history.into;
	const name = file.name.replace(/\.[^.]+$/, '') || newName('Image');
	const query = new URLSearchParams({ name, ...(catalogue ? { catalogue } : {}) });
	const made = await engineCall<ImageResource>('POST', `/api/resources/images/upload?${query}`, file);
	return made && imported(made, isKept(made.key), into, quiet);
}

type Change = Partial<Pick<ImageResource, 'name' | 'description' | 'catalogue'>>;

const patch = (key: string, change: Change) => engineCall<ImageResource>('PATCH', `/api/resources/images/${id(key)}`, change);

/** Rename, describe or file an image, an undo step pushed once it's done. */
export async function updateImage(img: ImageResource, change: Change, label: string): Promise<void> {
	const into = history.into;
	const was = Object.fromEntries(Object.keys(change).map((k) => [k, img[k as keyof Change]])) as Change;
	const done = await patch(img.key, change);
	if (!done) return;
	await loadImages();
	history.push({
		name: label,
		undo: async () => void (await patch(img.key, was)),
		redo: async () => void (await patch(img.key, change))
	}, into);
}

/** Delete an image; undo imports it again with its name, description and catalogue. */
export async function deleteImage(img: ImageResource): Promise<void> {
	const into = history.into;
	const done = await engineCall('DELETE', `/api/resources/images/${id(img.key)}`);
	if (!done) return;
	imageResources.list = imageResources.list.filter((i) => i.key !== img.key);
	const again = { value: img.key, name: img.name, catalogue: img.catalogue, description: img.description };
	history.push({
		name: t('Delete Image'),
		deletes: true,
		undo: async () => void (await engineCall('POST', '/api/resources/images', again)),
		redo: async () => void (await engineCall('DELETE', `/api/resources/images/${id(img.key)}`))
	}, into);
}
