/* Svelte Flow's own text, which screen readers are given (its `ariaLabelConfig`), in the language
   shown: read inside a `$derived`, so it follows a change of language. A link names itself
   (`SocketEdge.svelte`). */

import type { AriaLabelConfig } from '@xyflow/svelte';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';

const DIRECTIONS: Record<string, () => string> = {
	up: () => t('up'),
	down: () => t('down'),
	left: () => t('left'),
	right: () => t('right')
};

export function ariaLabels(): Partial<AriaLabelConfig> {
	return {
		'node.a11yDescription.default': tip('Press Enter or Space to select a node. Press Delete to remove it and Escape to cancel.'),
		'node.a11yDescription.keyboardDisabled': tip('Press Enter or Space to select a node, then use the arrow keys to move it. Press Delete to remove it and Escape to cancel.'),
		'node.a11yDescription.ariaLiveMessage': ({ direction, x, y }) =>
			t('Moved the selected node {direction}, to x {x}, y {y}', { direction: DIRECTIONS[direction]?.() ?? direction, x, y }),
		'edge.a11yDescription.default': tip('Press Enter or Space to select a link, then Delete to remove it or Escape to cancel.'),
		'controls.ariaLabel': t('View controls'),
		'controls.zoomIn.ariaLabel': t('Zoom In'),
		'controls.zoomOut.ariaLabel': t('Zoom Out'),
		'controls.fitView.ariaLabel': t('Frame All'),
		'controls.interactive.ariaLabel': t('Lock'),
		'minimap.ariaLabel': t('Minimap'),
		'handle.ariaLabel': t('Socket')
	};
}
