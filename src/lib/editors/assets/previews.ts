/* Assets' preview pictures (docs/library/assets.md#previews): the engine keeps a picture as a
   preview and gives back its name, and the asset's metadata names it, so setting one is an edit
   of the metadata like any other, undone as the field's edits are. `AssetPreview.svelte` is the
   sidebar's row. */

import { engineCall } from '#lib/app/engine.svelte.ts';
import { report } from '#lib/app/engine.svelte.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { choosePicture } from '#lib/editors/files/file-dialog.svelte.ts';

/** Set Preview…: a picture from Files or Resources, kept as a preview; `onkept` gets its name. */
export function pickPreview(name: string, onkept: (preview: string) => void): void {
	choosePicture({
		title: t('Preview for “{name}”', { name }),
		action: t('Use Picture'),
		action_icon: 'lucide:image',
		onpick: async (path) => {
			const out = await engineCall<{ preview: string }>('POST', '/api/previews', { path });
			if (out) onkept(out.preview);
		}
	});
}

/** Generate Preview: `draw` makes the picture (the group as a drawing), kept as a preview. */
export async function generatePreview(name: string, draw: () => Promise<Blob | null>): Promise<string | null> {
	const picture = await draw();
	if (!picture) {
		report('warning', rpt('“{name}” has no nodes to draw a preview from', { name }));
		return null;
	}
	return (await engineCall<{ preview: string }>('POST', '/api/previews/upload', picture))?.preview ?? null;
}
