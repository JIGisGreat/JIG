/* Blender's link-drag search (docs/editors/node-editor/editing.md#placing-nodes): a new link let go
   of in empty space offers the nodes with a socket it fits, and the one picked is added with that
   socket where the link was let go. */

import type { Connection, OnConnectEnd } from '@xyflow/svelte';
import type { PopupMenuItem } from '#lib/components/PopupMenu.svelte';
import { linkItems, type LinkFrom, type LinkPick } from '../link-search.ts';
import { measured, placeNew, type Canvas, type Point } from './placing.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

export interface LinkMenu extends Point {
	items: PopupMenuItem[];
	picks: Map<string, LinkPick>;
	from: LinkFrom;
	title: string;
}

/** The search for a link let go of: none on a socket or a node, nor for a link picked up off
    an input (`pickup.ts` ends its own drags). */
export function linkMenu(c: Canvas, ...[event, state]: Parameters<OnConnectEnd>): LinkMenu | null {
	const { editor } = c;
	if (state.toHandle || !state.fromNode || !state.fromHandle?.id || editor.readonly) return null;
	const at = 'changedTouches' in event ? event.changedTouches[0] : event;
	if (document.elementFromPoint(at.clientX, at.clientY)?.closest('.svelte-flow__node')) return null;
	const from: LinkFrom = { nodeId: state.fromNode.id, handle: state.fromHandle.id, side: state.fromHandle.type };
	const { items, picks } = linkItems(editor, from);
	if (!items.length) return null;
	const name = editor.socket(from.nodeId, from.handle)?.label;
	return { x: at.clientX, y: at.clientY, items, picks, from, title: name ? t('Link “{socket}”', { socket: name }) : t('Link') };
}

/** The node picked, added with the linked socket where the link was let go. */
export function addLinked(c: Canvas, pick: LinkPick, from: LinkFrom, at: Point): void {
	const { editor, flow } = c;
	const ids = placeNew(c, pick.add, at);
	if (ids.length !== 1) return;
	const id = ids[0];
	measured(c, ids, () => {
		const node = editor.node(id);
		const bounds = flow.getInternalNode(id)?.internals.handleBounds;
		const h = [...(bounds?.source ?? []), ...(bounds?.target ?? [])].find((b) => b.id === pick.handle);
		if (node && h) {
			const p = flow.screenToFlowPosition(at);
			const position = { x: p.x - h.x - h.width / 2, y: p.y - h.y - h.height / 2 };
			editor.nodes = editor.nodes.map((n) => (n.id === id ? { ...n, position } : n));
		}
		const conn: Connection =
			from.side === 'source'
				? { source: from.nodeId, sourceHandle: from.handle, target: id, targetHandle: pick.handle }
				: { source: id, sourceHandle: pick.handle, target: from.nodeId, targetHandle: from.handle };
		if (editor.isValidConnection(conn)) editor.connect(conn);
		editor.pushApart(ids);
	}, true);
}
