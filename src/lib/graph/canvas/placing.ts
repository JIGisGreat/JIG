/* Placing nodes on the canvas (docs/editors/node-editor/editing.md#placing-nodes): adding a node,
   group, asset, file, folder, agent or image where it was asked for, then making room once it's
   measured (a node dropped on a link goes into it, nodes it landed on move aside), and the same for
   nodes dragged. */

import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
import { report } from '#lib/app/engine.svelte.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { findAsset, findPrompt } from '#lib/editors/assets/library.svelte.ts';
import { assetLibraries, isLibraryKey } from '#lib/editors/assets/asset-libraries.svelte.ts';
import type { useSvelteFlow } from '@xyflow/svelte';
import { PROMPT_PREFIX, type GraphEditor, type GraphNode } from '../editor.svelte.ts';
import { placedAs } from '../registry.svelte.ts';
import { AGENT_PREFIX } from '../add-items.ts';
import { playInteraction } from '#lib/app/sounds/player.ts';
import type { Workflow } from '../workflow.svelte.ts';
import type { NodeSpace } from '../NodeEditor.svelte';

export type Point = { x: number; y: number };

/** What the canvas's modules act on: one area's canvas. */
export interface Canvas {
	area: AreaLeaf;
	space: NodeSpace;
	wf: Workflow;
	editor: GraphEditor;
	flow: ReturnType<typeof useSvelteFlow>;
	root(): HTMLElement | undefined;
	/** Where the pointer was last, in screen coordinates. */
	pointer(): Point;
	/** The zoom of the canvas window the editor is in, settled, which Svelte Flow's zoom includes
	    (app/canvas/zoom.svelte.ts); 1 elsewhere. */
	scale(): number;
}

/** Add a node (or `group:<id>`, `asset:<key>`, `file:<path>`, `folder:<path>`, an agent or an
    image resource, `image:<id>`) at a screen point, or the middle of the canvas, without making
    room: the ids of what was added. */
export function placeNew(c: Canvas, type: string, at?: Point): string[] {
	const { editor } = c;
	if (editor.readonly) {
		report('info', editor.readonlyWhy, {}, 2500);
		return [];
	}
	let screen = at;
	if (!screen) {
		const r = c.root()?.getBoundingClientRect();
		screen = r ? { x: r.left + r.width / 2 - 80, y: r.top + r.height / 2 - 40 } : c.pointer();
	}
	const pos = c.flow.screenToFlowPosition(screen);
	const before = new Set(editor.nodes.map((n) => n.id));
	if (type.startsWith('group:')) editor.addGroupInstance(type.slice('group:'.length), pos);
	else if (type.startsWith('asset:')) addAsset(c, type.slice('asset:'.length), pos);
	else if (type.startsWith('file:')) addFile(c, type.slice('file:'.length), pos);
	else if (type.startsWith(AGENT_PREFIX)) addPlaced(c, 'agent', { key: type.slice(AGENT_PREFIX.length) }, pos);
	else if (type.startsWith('folder:')) addPlaced(c, 'folder', { path: type.slice('folder:'.length) }, pos);
	else if (type.startsWith('image:')) addPlaced(c, 'image', { key: type }, pos);
	else editor.addNode(type, pos);
	return editor.nodes.filter((n) => !before.has(n.id)).map((n) => n.id);
}

/** Once new nodes are measured: a node dropped on a link goes into it (`insert`), and nodes
    they landed on move aside. */
export function makeRoom(c: Canvas, ids: string[], insert = false): void {
	measured(c, ids, (nodes) => {
		if (insert && nodes.length === 1) {
			const edge = insertCandidate(c, nodes[0]);
			if (edge) c.editor.insertOnLink(nodes[0].id, edge);
		}
		c.editor.pushApart(ids);
	});
}

/** Calls `then` once new nodes are measured, and their handles with `handles` (or after 20
    frames). */
export function measured(c: Canvas, ids: string[], then: (nodes: GraphNode[]) => void, handles = false): void {
	let frames = 0;
	const wait = () => {
		const nodes = ids.map((id) => c.editor.node(id)).filter((n): n is GraphNode => !!n);
		const ready = nodes.every((n) => n.measured?.width && (!handles || c.flow.getInternalNode(n.id)?.internals.handleBounds));
		if (!ready && frames++ < 20) return void requestAnimationFrame(wait);
		then(nodes);
	};
	requestAnimationFrame(wait);
}

/** A file dropped from a File Browser: a Load File node for it, as Blender adds an Image node
    for a dropped image (docs/editors/file-browser/browsing.md#working-with-files). */
function addFile(c: Canvas, path: string, pos: Point): void {
	const at = Math.max(path.lastIndexOf('/'), path.lastIndexOf('\\'));
	const folder = at > 0 ? path.slice(0, at) : at === 0 ? path.slice(0, 1) : '';
	addPlaced(c, 'file', { folder, name: path.slice(at + 1) }, pos);
}

/** What isn't a node type (an agent, a file, a folder, an image) as the node the engine places it as
    (`registry.places`), its parts in that node's inputs. */
function addPlaced(c: Canvas, kind: string, parts: Record<string, string>, pos: Point): void {
	const node = placedAs(kind, parts);
	if (node) c.editor.addNode(node.type, pos, { values: node.values });
	else report('warning', NO_PLACE[kind]?.() ?? rpt('The engine has no node to add that as.'), {}, 2500);
}

/** Why a kind of thing can't be placed, a sentence each. */
const NO_PLACE: Record<string, () => string> = {
	agent: () => rpt('The engine has no node to add that agent as.'),
	file: () => rpt('The engine has no node to add that file as.'),
	folder: () => rpt('The engine has no node to add that folder as.'),
	image: () => rpt('The engine has no node to add that image as.')
};

/** A linked instance of an asset, or a local one for this workflow's own
    (docs/graph/groups.md#linked-workflows). */
function addAsset(c: Canvas, key: string, pos: Point): void {
	const { editor, wf } = c;
	if (isLibraryKey(key)) {
		const item = assetLibraries.items.find((i) => i.key === key);
		if (!item) return report('warning', rpt('That asset is no longer in its library.'), {}, 2500);
		if (editor.addLibraryAsset(item, pos)) void wf.resolveLinks();
		return;
	}
	if (key.startsWith(PROMPT_PREFIX)) {
		const prompt = findPrompt(key);
		if (!prompt) return report('warning', rpt('That prompt is no longer in the library.'), {}, 2500);
		if (editor.addPrompt(prompt, pos)) void wf.resolveLinks();
		return;
	}
	const asset = findAsset(key);
	if (!asset) return report('warning', rpt('That asset is no longer in the library.'), {}, 2500);
	const local = asset.workflow.id === wf.id;
	if (!local && !asset.saved) {
		return report('warning', rpt('Save “{name}” first: other workflows link its saved version.', { name: asset.workflow.name }), {}, 3000);
	}
	if (!editor.canAddAsset(asset)) {
		const name = asset.name;
		const why = local ? rpt('“{name}” can\'t be added here: it would contain itself.', { name }) : rpt('“{name}” can\'t be added here: “{name}” uses this workflow.', { name });
		return report('warning', why, {}, 3000);
	}
	if (editor.addAsset(asset, pos) && !local) void wf.resolveLinks();
}

/** The link a node over it would go into: one its body crosses, nearest its middle, that it
    can take. */
export function insertCandidate(c: Canvas, node: GraphNode): string | null {
	const { editor, flow } = c;
	const root = c.root();
	const w = node.measured?.width ?? 0;
	const h = node.measured?.height ?? 0;
	if (!w || !root || editor.edges.some((e) => e.source === node.id || e.target === node.id)) return null;
	const a = flow.flowToScreenPosition(node.position);
	const b = flow.flowToScreenPosition({ x: node.position.x + w, y: node.position.y + h });
	const mid = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
	let best: { id: string; d: number } | null = null;
	for (const el of root.querySelectorAll<SVGGElement>('.svelte-flow__edge[data-id]')) {
		const id = el.dataset.id!;
		const box = el.getBoundingClientRect();
		if (box.right < a.x || box.left > b.x || box.bottom < a.y || box.top > b.y) continue;
		const path = el.querySelector<SVGPathElement>('path.svelte-flow__edge-path');
		if (!path) continue;
		const length = path.getTotalLength();
		const steps = Math.min(120, Math.max(8, Math.ceil(length / 12)));
		for (let i = 0; i <= steps; i++) {
			const p = path.getPointAtLength((length * i) / steps);
			const s = flow.flowToScreenPosition({ x: p.x, y: p.y });
			if (s.x < a.x || s.x > b.x || s.y < a.y || s.y > b.y) continue;
			const d = Math.hypot(s.x - mid.x, s.y - mid.y);
			if ((!best || d < best.d) && editor.insertSockets(node.id, id)) best = { id, d };
		}
	}
	return best?.id ?? null;
}

/** Dragging nodes, by the pointer or by G: a frame brings its members, and a single node shows
    the link it would go into; let go, it goes into it and pushes the nodes it landed on aside. */
export class Dragging {
	private frame = 0;

	private c: Canvas;

	constructor(c: Canvas) {
		this.c = c;
	}

	start(nodes: GraphNode[]): void {
		this.c.editor.dragStart(nodes);
		playInteraction('drag', 'drag-start');
	}

	move(nodes: GraphNode[]): void {
		const { editor } = this.c;
		editor.drag(nodes);
		cancelAnimationFrame(this.frame);
		if (nodes.length !== 1 || nodes[0].type === 'frame' || editor.readonly) {
			editor.insertTarget = null;
			return;
		}
		const id = nodes[0].id;
		this.frame = requestAnimationFrame(() => {
			const node = editor.node(id);
			editor.insertTarget = node ? insertCandidate(this.c, node) : null;
		});
	}

	stop(nodes: GraphNode[]): void {
		const { editor } = this.c;
		cancelAnimationFrame(this.frame);
		editor.dragStop(nodes);
		const target = editor.insertTarget;
		editor.insertTarget = null;
		// Put down, or snapped into the link it was dropped on.
		const inserts = !!target && nodes.length === 1 && !editor.readonly && nodes[0].type !== 'frame';
		if (inserts) playInteraction('snap', 'snap');
		else playInteraction('drag', 'drop');
		if (editor.readonly || nodes.some((n) => n.type === 'frame')) return;
		if (target && nodes.length === 1) editor.insertOnLink(nodes[0].id, target);
		editor.pushApart(nodes.map((n) => n.id));
	}

	/** A drag put back (G cancelled): no link to go into. */
	cancel(): void {
		cancelAnimationFrame(this.frame);
		this.c.editor.insertTarget = null;
	}
}
