/* Pictures dropped or pasted onto a canvas's empty plane
   (docs/editors/window/canvas-items.md#pictures-on-a-canvas): from this computer, from the File
   Browser, or an image dragged from the Resource Manager, placed where they're let go
   (./pictures.svelte.ts); pasted, where the pointer is; or picked with Add › Image…. Over a window,
   a drop is its editor's. Files with a picture among them aren't the window's, which imports a JIG
   file dropped on it. */

import { ASSET_DRAG_TYPE } from '#lib/editors/assets/library.svelte.ts';
import { FILE_DRAG_TYPE, baseName } from '#lib/editors/files/files.svelte.ts';
import { IMAGE_EXTENSIONS, choosePicture } from '#lib/editors/files/file-dialog.svelte.ts';
import { droppedPictures, picturesIn } from '#lib/editors/chat/pictures.ts';
import { toast } from '#lib/state/toast.svelte.ts';
import { listOf } from '#lib/utils/list.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { addPictures, type PictureSource } from './pictures.svelte.ts';
import type { Workspace } from '../layout.svelte.ts';
import type { Point, Size } from './view.ts';

interface Host {
	/** Whether the event is over the empty plane, not a window. */
	onPlane: (target: EventTarget | null) => boolean;
	/** The plane's point under the event. */
	at: (e: DragEvent) => Point;
	ws: () => Workspace;
	/** The view's size in the plane's units. */
	room: () => Size;
	/** The pictures placed, to select. */
	placed: (ids: string[]) => void;
}

const isPicturePath = (path: string) => IMAGE_EXTENSIONS.some((ext) => path.toLowerCase().endsWith(ext));

/** The pictures among the File Browser's paths, saying which others were left out. */
function picturePaths(paths: string[]): string[] {
	const pictures = paths.filter(isPicturePath);
	const left = paths.filter((p) => !isPicturePath(p)).map(baseName);
	if (left.length) toast.warning(rpt(["{names} isn't a picture, so it was left out", "{names} aren't pictures, so they were left out"], { n: left.length, names: listOf(left) }));
	return pictures;
}

export function pictureDrop(host: Host) {
	/** Pictures placed at a point of the plane, each no larger than most of the view. */
	const place = async (at: Point, sources: PictureSource[]) => {
		const room = host.room();
		const ids = await addPictures(host.ws(), at, { w: room.w * 0.8, h: room.h * 0.8 }, sources);
		if (ids.length) host.placed(ids);
	};

	const taken = (e: DragEvent) => {
		const types = e.dataTransfer?.types ?? [];
		return (types.includes('Files') || types.includes(FILE_DRAG_TYPE)) && host.onPlane(e.target);
	};

	const over = (e: DragEvent) => {
		if (!taken(e)) return;
		e.preventDefault();
		e.dataTransfer!.dropEffect = 'copy';
	};

	const drop = (e: DragEvent) => {
		const data = e.dataTransfer;
		if (!data) return;
		// An image from the Resource Manager; a widget is ./widget-drop.ts's.
		const key = data.getData(ASSET_DRAG_TYPE);
		if (key.startsWith('image:') && host.onPlane(e.target)) {
			e.preventDefault();
			return void place(host.at(e), [key]);
		}
		if (!taken(e)) return;
		const browsed = data.types.includes(FILE_DRAG_TYPE);
		// Files from this computer with no picture among them are the window's: a JIG file.
		if (!browsed && !picturesIn(data.files).length) return;
		e.preventDefault();
		e.stopPropagation();
		const sources: PictureSource[] = browsed
			? picturePaths(JSON.parse(data.getData(FILE_DRAG_TYPE) || '[]') as string[])
			: droppedPictures(data.files);
		if (sources.length) void place(host.at(e), sources);
	};

	/** Ctrl+V over the plane: the pictures copied, where the pointer is. */
	const paste = (e: ClipboardEvent, at: Point) => {
		const files = picturesIn(e.clipboardData?.files);
		if (!files.length) return;
		e.preventDefault();
		void place(at, files);
	};

	/** Add › Image…: one picked as a background picture is, from the files or the image resources,
	    placed at a point of the plane (4d0b). */
	const choose = (at: Point) => choosePicture({ title: t('Add Image'), action: t('Add'), action_icon: 'lucide:image-plus', extensions: IMAGE_EXTENSIONS, onpick: (path) => place(at, [path]) });

	return { over, drop, paste, choose };
}
