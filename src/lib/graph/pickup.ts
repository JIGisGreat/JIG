/* Blender's link pick-up: pressing on an input that has a link detaches the link, which
   then follows the pointer from its output. Dropped on an input it links there (the same
   input puts it back); dropped anywhere else it's removed.

   This is what Svelte Flow's EdgeReconnectAnchor does, started from the socket itself:
   the anchor lives in the edge-label layer, which is drawn under the nodes, so it can't
   receive the press. */

import { useStore } from '@xyflow/svelte';
import { XYHandle } from '@xyflow/system';
import type { GraphEdge } from './editor.svelte.ts';
import { useEditor } from './context.ts';
import { slotAt } from './multi-input.ts';
import { playInteraction } from '#lib/app/sounds/player.ts';

/** Call during component setup. Returns a capturing `mousedown` and `touchstart` handler for an
    input socket: the events Svelte Flow's Handle starts a link on, which a stopped
    `pointerdown` doesn't stop. */
export function usePickUp(nodeId: () => string) {
	const editor = useEditor();
	const store = useStore();

	return (event: MouseEvent | TouchEvent, handle: string) => {
		const touch = 'touches' in event;
		if (touch ? event.touches.length !== 1 : event.button !== 0) return;
		if (event.shiftKey || event.ctrlKey || event.metaKey || event.altKey || editor.readonly) return;
		// A multi-input socket's pill: the link of the slot pressed (the ones below move up).
		const links = editor.linksInto(nodeId(), handle);
		const pill = (event.target as Element | null)?.closest('.svelte-flow__handle');
		const y = touch ? event.touches[0].clientY : event.clientY;
		const edge: GraphEdge | undefined =
			links.length > 1 && pill ? links[slotAt(pill.getBoundingClientRect(), links.length, y)] : links[0];
		if (!edge) return;
		// Keep the Handle's own handler from also starting a new link from this input. Not
		// preventDefault: that suppresses the mouse events XYHandle listens to.
		event.stopPropagation();

		XYHandle.onPointerDown(event, {
			autoPanOnConnect: store.autoPanOnConnect,
			connectionMode: store.connectionMode,
			connectionRadius: store.connectionRadius,
			domNode: store.domNode,
			handleId: edge.sourceHandle ?? null,
			nodeId: edge.source,
			nodeLookup: store.nodeLookup,
			isTarget: false,
			edgeUpdaterType: 'source',
			lib: 'svelte',
			flowId: store.flowId,
			cancelConnection: store.cancelConnection,
			panBy: store.panBy,
			isValidConnection: editor.isValidConnection,
			// Once the drag passes the threshold the link is lifted off, as in Blender: it
			// is no longer drawn and no longer counts for the cycle check.
			onConnectStart: () => editor.removeEdges([edge.id]),
			onConnect: (connection) => {
				editor.connect(connection);
				playInteraction('snap', 'snap');
			},
			updateConnection: store.updateConnection,
			getTransform: () => [store.viewport.x, store.viewport.y, store.viewport.zoom],
			getFromHandle: () => store.connection.fromHandle,
			dragThreshold: store.connectionDragThreshold,
			handleDomNode: event.currentTarget as HTMLElement
		});
	};
}
