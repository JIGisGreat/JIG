/* The name of the view drawn over a 3D Viewer's top left, as Blender's: which numpad view it is,
   or the user's own, and whether it's Perspective or Orthographic. Each is one sentence to
   translate, never joined from two. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import type { AxisView } from './view3d-view.ts';

const LABELS: Record<AxisView | 'user', [() => string, () => string]> = {
	user: [() => t('User Perspective'), () => t('User Orthographic')],
	front: [() => t('Front Perspective'), () => t('Front Orthographic')],
	back: [() => t('Back Perspective'), () => t('Back Orthographic')],
	right: [() => t('Right Perspective'), () => t('Right Orthographic')],
	left: [() => t('Left Perspective'), () => t('Left Orthographic')],
	top: [() => t('Top Perspective'), () => t('Top Orthographic')],
	bottom: [() => t('Bottom Perspective'), () => t('Bottom Orthographic')]
};

export const viewLabel = (view: AxisView | null, ortho: boolean): string => LABELS[view ?? 'user'][ortho ? 1 : 0]();
