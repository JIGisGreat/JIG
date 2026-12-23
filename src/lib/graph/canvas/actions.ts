/* What the canvas does that its keys, its menus and the node editor's header share: adding,
   copying and pasting, deleting, renaming, grabbing, the Add and Swap menus, framing the view and
   viewing a node's output. */

import { sayInStatus } from '#lib/app/status-note.svelte.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
import type { Grab } from './grab.svelte.ts';
import { swapItems } from './node-menu.ts';
import { makeRoom, placeNew, type Canvas, type Point } from './placing.ts';

export interface Actions {
	/** Add a node (or `group:<id>`, `asset:<key>`, or `file:<path>` / `folder:<path>` from a File
	    Browser) at a screen point, or the middle of the canvas. */
	add(type: string, at?: Point, insert?: boolean): void;
	copy(): void;
	/** Ctrl+V: at the pointer when it's over the canvas, else beside the copied nodes' place. */
	paste(at?: Point): void;
	/** Shift+D: copies where the originals are, grabbed, as in Blender. Cancelling the move
	    leaves them there. */
	duplicate(): void;
	deleteSelected(): void;
	/** F2: rename the active node (the one selected, or the last of several). */
	rename(): void;
	startGrab(): void;
	openSwapMenu(at?: Point): void;
	/** Shift+A centred on the pointer, or Node › Add… on the canvas's middle, placing there; or under
	    the header's Add button (`owner`), placing in the middle of the canvas, closed again by
	    it while open. */
	openAddMenu(at?: Point, owner?: HTMLElement): void;
	frameAll(): void;
	frameSelected(): void;
	/** A frame as a bookmark: select it alone and fit the view to it
	    (docs/editors/node-editor/nodes-and-links.md#frames-as-bookmarks). */
	goToFrame(id: string): void;
	/** Blender's Ctrl+Shift+click: show the node's output in the viewer, and evaluate just what
	    that needs (docs/graph/execution/running.md#previews-are-observers). */
	view(id: string): Promise<void>;
}

/** The canvas's actions; `showAddMenu` opens its Add menu at a screen point, or under a button. */
export function canvasActions(c: Canvas, grab: Grab, showAddMenu: (at: Point, owner?: HTMLElement) => void): Actions {
	const { editor, flow, wf } = c;
	const acts: Actions = {
		add(type, at, insert = false) {
			const added = placeNew(c, type, at);
			if (added.length) makeRoom(c, added, insert);
		},
		copy() {
			const n = editor.copySelected();
			if (n) sayInStatus(rpt(['Copied {n} node.', 'Copied {n} nodes.'], { n }), false, 2000); // the status bar only, no toast or Info line
		},
		paste(at) {
			if (!editor.canPaste) return;
			const added = editor.paste(at ? flow.screenToFlowPosition(at) : undefined);
			if (added.length) makeRoom(c, added.map((n) => n.id));
		},
		duplicate() {
			if (editor.duplicateSelected().length) grab.start();
		},
		deleteSelected() {
			flow.deleteElements({
				nodes: editor.nodes.filter((n) => n.selected),
				edges: editor.edges.filter((e) => e.selected)
			});
		},
		rename() {
			const node = editor.nodes.findLast((n) => n.selected);
			if (node && !editor.readonly) editor.renaming = node.id;
		},
		startGrab() {
			grab.start();
		},
		openSwapMenu(at = c.pointer()) {
			const node = editor.nodes.findLast((n) => n.selected);
			if (!node || !editor.canSwap(node)) return;
			openContextMenu(at.x, at.y, swapItems(c, node.id), t('Swap'));
		},
		openAddMenu(at, owner) {
			if (owner) {
				const b = owner.getBoundingClientRect();
				showAddMenu({ x: b.left, y: b.bottom + 2 }, owner);
				return;
			}
			const r = c.root()?.getBoundingClientRect();
			showAddMenu(at ? { ...at } : r ? { x: r.left + r.width / 2, y: r.top + r.height / 2 } : { ...c.pointer() });
		},
		frameAll() {
			// Not a node whose place isn't a number, which would frame nothing (QA-66).
			const placed = editor.nodes.filter((n) => Number.isFinite(n.position.x) && Number.isFinite(n.position.y)).map((n) => ({ id: n.id }));
			flow.fitView({ ...(placed.length < editor.nodes.length && placed.length ? { nodes: placed } : {}), maxZoom: c.scale(), padding: 0.3 });
		},
		frameSelected() {
			const nodes = editor.nodes.filter((n) => n.selected).map((n) => ({ id: n.id }));
			flow.fitView(nodes.length ? { nodes, maxZoom: 1.5 * c.scale(), padding: 0.4 } : { maxZoom: c.scale(), padding: 0.3 });
		},
		goToFrame(id) {
			editor.nodes = editor.nodes.map((n) => (n.selected === (n.id === id) ? n : { ...n, selected: n.id === id }));
			flow.fitView({ nodes: [{ id }], maxZoom: 1.5 * c.scale(), padding: 0.1 });
		},
		async view(id) {
			const viewer = await editor.view(id);
			if (viewer) wf.run.start({ viewer: editor.prefix + viewer, cache: editor.cacheMode() });
		}
	};
	return acts;
}
