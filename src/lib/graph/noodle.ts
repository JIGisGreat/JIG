/* How links are drawn (docs/editors/node-editor/nodes-and-links.md#links): Blender's noodles, a
   bezier whose handles reach out of each socket by a tenth of the horizontal distance per step of
   Noodle Curving (Preferences › Themes), straight at 0. Shared by the links and the one being
   dragged. */

import { Position } from '@xyflow/svelte';
import { appearance } from '#lib/app/appearance.svelte.ts';

export interface NoodleEnds {
	sourceX: number;
	sourceY: number;
	sourcePosition: Position;
	targetX: number;
	targetY: number;
	targetPosition: Position;
}

/** The SVG path from one socket to the other, curved as Preferences says. */
export function noodlePath(p: NoodleEnds, curving = appearance.noodle_curving): string {
	const { sourceX: x0, sourceY: y0, targetX: x1, targetY: y1 } = p;
	if (!curving) return `M${x0},${y0} L${x1},${y1}`;
	const reach = (curving / 10) * Math.abs(x1 - x0);
	const out = (side: Position) => (side === Position.Left ? -reach : side === Position.Right ? reach : 0);
	return `M${x0},${y0} C${x0 + out(p.sourcePosition)},${y0} ${x1 + out(p.targetPosition)},${y1} ${x1},${y1}`;
}
