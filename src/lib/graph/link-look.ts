/* What a link looks like apart from where it is: its colour, blended into the input's colour when
   that input converts the value, whether it's dimmed or red, and how far below the handle's middle
   it ends on a multi-input socket. Shared by each link Svelte Flow draws (`SocketEdge.svelte`) and
   the links a drag moves (`MovingLinks.svelte`), so the two look the same. */

import type { GraphEditor } from './editor.svelte.ts';
import type { GraphNodeData, ResolvedSocket } from './node-state.ts';
import type { RunState } from './run.svelte.ts';
import { slotPx } from './multi-input.ts';
import { socketId } from './registry.svelte.ts';

type SocketType = ResolvedSocket['type'] | undefined;

/** The colour of the output it comes from (Blender's wire colours). */
export const linkColour = (out: SocketType): string => out?.colour ?? 'var(--colour-text-secondary)';

/** Into an input that converts the value (an Integer into a Float), the input's colour, which
    the link blends into along the way, as in Blender; Any takes a value as it is, so it doesn't
    blend. */
export function linkBlend(out: SocketType, into: SocketType): string | null {
	return out && into && out.id !== into.id && out.id !== 'any' && into.id !== 'any' && into.colour !== linkColour(out) ? (into.colour ?? null) : null;
}

/** Dimmed: the last run skipped either end, or the value of the output it comes from, out of a
    group instance only partly skipped (docs/graph/execution/running.md#lazy-inputs). */
export function linkSkipped(run: RunState, prefix: string, source: string, target: string, sourceHandle: string | null | undefined): boolean {
	return run.skipped.has(prefix + source) || run.skipped.has(prefix + target) || run.skipped.has(`${prefix}${source}:${socketId(sourceHandle)}`);
}

/** Red: out of a zone's body (docs/graph/zones/how-zones-run.md#whats-in-a-zone), or a field
    where one can't go (docs/graph/fields.md#where-a-field-goes). */
export const linkInvalid = (editor: GraphEditor, id: string, source: string, target: string): boolean =>
	editor.zones.leaves(source, target) || editor.fields.refused.has(id);

/** Into a multi-input socket, each link ends at the middle of its own slot of the pill
    (docs/editors/node-editor/nodes-and-links.md#multi-input-sockets), the handle's middle being
    the pill's: how far below it, in canvas pixels. */
export function slotOffset(editor: GraphEditor, id: string, target: string, handle: string | null | undefined, to: GraphNodeData | undefined, into: ResolvedSocket | undefined): number {
	if (!handle || to?.ui.collapsed || !into?.input?.multi) return 0;
	const links = editor.linksInto(target, handle);
	const k = links.findIndex((e) => e.id === id);
	return k < 0 ? 0 : (k - (links.length - 1) / 2) * slotPx();
}
