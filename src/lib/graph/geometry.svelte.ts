/* Geometry where values are shown (docs/nodes/geometry/the-value.md#preview), and materials, which
   a 3D Viewer shows on its preview sphere (docs/nodes/materials.md#preview): the one a Preview
   showed last, for a 3D Viewer that follows Previews as an Image Viewer follows them
   (docs/editors/3d-viewer.md#what-it-shows), and a Preview's right-click, Open in 3D Viewer. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { isViewable, type Viewable } from './preview-summary.ts';

/** The geometry or material a Preview showed last, in any workflow: its value, the Preview's
    engine path, and its workflow's name. */
export const lastViewablePreview = $state<{ value: Viewable | null; node: string; workflow: string }>({ value: null, node: '', workflow: '' });

/** A Preview's value seen in a run: kept as `lastViewablePreview` when it's geometry or a
    material. */
export function previewedViewable(value: unknown, node: string, workflow: string): void {
	if (!isViewable(value)) return;
	lastViewablePreview.value = value;
	lastViewablePreview.node = node;
	lastViewablePreview.workflow = workflow;
}

/** A Preview's geometry's or material's right-click: nothing on a wall display, which has no
    3D Viewer to open it in. */
export const viewableItems = (value: Viewable): MenuButtonItem[] => onWall() ? [] : [
	{
		id: 'view3d',
		label: t('Open in 3D Viewer'),
		icon: 'lucide:box',
		onclick: () => void import('#lib/editors/view3d/view3d-space.svelte.ts').then((m) => m.openViewable(value))
	}
];
