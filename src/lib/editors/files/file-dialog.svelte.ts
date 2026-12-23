/* Blender's file dialog (docs/editors/file-browser/file-dialog.md): the File Browser in a window
   over everything, with a file name bar, for picking a file to open or where to save one on the
   engine's filesystem. Import and export use it instead of the browser's own file picker, so they
   work with the same files workflows do. One dialog is open at a time. */

import type { Snippet } from 'svelte';
import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
import type { FileEntry } from './files.svelte.ts';

export interface FileDialogRequest {
	/** The dialog's title: "Import", "Export “Main”". */
	title: string;
	/** The confirm button. */
	action: string;
	action_icon?: string;
	/** Open picks a file that's there; save names one, which may be new; folder picks a folder,
	    the one selected or else the one shown, and lists only folders. */
	mode: 'open' | 'save' | 'folder';
	/** Open: with no name, the action picks the folder shown, as Blender's file path fields do. */
	folders?: boolean;
	/** The folder it opens in (relative to the files folder, or whole); else the last one used. */
	start?: string;
	/** The file name a save starts with. */
	name?: string;
	/** Files shown, by extension (".json"); folders always are. Everything when unset. */
	extensions?: string[];
	/** Files shown, when an extension isn't enough to tell (text files: `isText`). */
	accept?: (entry: FileEntry) => boolean;
	/** Added to a saved name that has none of `extensions`. */
	extension?: string;
	/** Picks a picture: offers the images kept as resources beside the files, and `onpick` gets a
	    picked one's reference, `image:<id>`, which the engine takes where it takes a picture's
	    path (docs/graph/images/image-values.md#images-as-resources). */
	images?: boolean;
	/** Settings for what the dialog does, in its sidebar, as Blender's import and export options. */
	options?: Snippet;
	/** Gets the full path. */
	onpick: (path: string) => void | Promise<void>;
	oncancel?: () => void;
}

/** The pictures a place shows as they are (agents', dashboards'), as the engine's `PICTURE_TYPES`. */
export const PICTURE_EXTENSIONS = ['.png', '.jpg', '.jpeg', '.gif', '.webp'];

/** Every picture the engine reads (docs/graph/images/image-values.md#references): those, BMP, TIFF
    and EXR, which are imported as resources and attached in chats but not shown as a place's. */
export const IMAGE_EXTENSIONS = [...PICTURE_EXTENSIONS, '.bmp', '.tif', '.tiff', '.exr'];

/** The request that's open, and for a picture, whether it shows the files or the resources: the
    last one used, for the session. */
export const fileDialog = $state<{ open: FileDialogRequest | null; source: 'files' | 'images' }>({ open: null, source: 'files' });

/** The dialog's File Browser state. It isn't an area of the layout, and it lasts the session, so
    the next dialog opens in the folder the last one used, as Blender's does. */
export const dialogArea = $state<AreaLeaf>({ kind: 'area', id: 'file-dialog', type: 'files', spaces: {} });

/** Pick a picture, from the files or the images kept as resources. */
export function choosePicture(request: Omit<FileDialogRequest, 'mode' | 'images'>): void {
	chooseFile({ extensions: PICTURE_EXTENSIONS, ...request, mode: 'open', images: true });
}

export function chooseFile(request: FileDialogRequest): void {
	fileDialog.open?.oncancel?.();
	fileDialog.open = request;
}
