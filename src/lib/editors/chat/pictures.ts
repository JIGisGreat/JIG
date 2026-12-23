/* Pictures in a chat's messages (docs/ai/models/replies-and-embeddings.md#images-in-messages):
   those pasted, dropped or attached in the composer, kept in the engine's cache as they're added
   (one browsers don't show, a TIFF, as a PNG of it: `shown`) and sent as references; shown from the
   chat's own copy once the cache has let one go (`imageUrl`). Other files go as attachments
   (docs/editors/chat/composer.md#files): one from this computer written into the files folder
   first, under Chat Attachments and the day. */

import { newName, rpt } from '#lib/i18n/i18n.svelte.ts';
import { engineCall, report } from '#lib/app/engine.svelte.ts';
import { message } from '#lib/app/errors.ts';
import { toast } from '#lib/state/toast.svelte.ts';
import { iso_day } from '#lib/utils/calendar.ts';
import { IMAGE_EXTENSIONS } from '#lib/editors/files/file-dialog.svelte.ts';
import { baseName, fileIcon, upload } from '#lib/editors/files/files.svelte.ts';

/** The pictures among files pasted, dropped or picked. */
export const picturesIn = (files: Iterable<File> | null | undefined): File[] =>
	[...(files ?? [])].filter((f) => f.type.startsWith('image/'));

/** The pictures among files dropped, saying which of the others were left out. */
export function droppedPictures(files: Iterable<File> | null | undefined): File[] {
	const all = [...(files ?? [])];
	const pictures = picturesIn(all);
	const left = all.length - pictures.length;
	if (left) {
		const other = all.find((f) => !pictures.includes(f));
		if (left > 1) toast.warning(rpt(["{n} file isn't a picture, so it was left out", "{n} files aren't pictures, so they were left out"], { n: left }));
		else if (other?.name) toast.warning(rpt("{name} isn't a picture, so it was left out", { name: other.name }));
		else toast.warning(rpt("A file isn't a picture, so it was left out"));
	}
	return pictures;
}

/** Keep a picture from this computer in the engine's cache: its reference, or null when the engine
    refused it (it isn't a picture JIG reads), which is said. */
export async function uploadPicture(file: File): Promise<string | null> {
	const name = encodeURIComponent(file.name || newName('The picture'));
	const kept = await engineCall<{ ref: string }>('POST', `/api/images?name=${name}&shown=true`, file);
	return kept?.ref ?? null;
}

/** A picture file the engine has, picked in the file dialog, read into its cache: its reference. */
export async function loadPicture(path: string): Promise<string | null> {
	const kept = await engineCall<{ ref: string }>('POST', '/api/images/load', { path, shown: true });
	return kept?.ref ?? null;
}

/** Whether a path picked in the file dialog is a picture, which goes with the message as one. */
export const isPicturePath = (path: string) => path.startsWith('image:') || IMAGE_EXTENSIONS.some((e) => path.toLowerCase().endsWith(e));

/** A file from this computer written into the files folder to attach (Chat Attachments, then the
    day; a name that's taken numbered): its path, or null when it couldn't be, which is said. */
export async function uploadAttachment(file: File): Promise<string | null> {
	const name = file.name || newName('Attachment');
	try {
		return await upload(`${newName('Chat Attachments')}/${iso_day(new Date())}`, new File([file], name, { type: file.type }), false, true);
	} catch (e) {
		report('error', rpt("Couldn't attach {name}: {error}", { name, error: message(e) }));
		return null;
	}
}

/** An attached file's icon, as the File Browser draws it, from its name. */
export function attachedIcon(path: string): string {
	const name = baseName(path);
	const dot = name.lastIndexOf('.');
	return fileIcon({ kind: 'file', name, extension: dot > 0 ? name.slice(dot + 1) : '', mime: '', link: false });
}
