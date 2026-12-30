/* Group operations (docs/graph/groups.md): make group (Ctrl+G), ungroup (Ctrl+Alt+G), make unique,
   make local (for linked groups), and entering / leaving groups (Tab). All follow
   Blender's behaviour, and act on the editor state they're given. Nothing changes a
   linked group: an editor showing one is read-only. */

import { report } from '#lib/app/engine.svelte.ts';
import { newName, rpt } from '#lib/i18n/i18n.svelte.ts';
import { listOf } from '#lib/utils/list.ts';
import { isLinkKey, type GraphEditor } from './editor.svelte.ts';
import { canvasNode, canvasToGroup, nodeData, uid, type GraphEdge, type GraphNode } from './convert.svelte.ts';
import { inHandle, nodeDef, outHandle, socketId } from './registry.svelte.ts';
import type { GroupInterface } from './types.ts';

/** Rough node footprint, for laying out Group Input/Output around grouped nodes. */
const NODE_WIDTH = 180;
const IO_GAP = 120;

const isIO = (editor: GraphEditor, n: GraphNode) => {
	const k = editor.kindOf(n);
	return k === 'group_input' || k === 'group_output';
};

function bounds(nodes: GraphNode[]) {
	const xs = nodes.map((n) => n.position.x);
	const ys = nodes.map((n) => n.position.y);
	const minX = Math.min(...xs);
	const maxX = Math.max(...xs) + NODE_WIDTH;
	const minY = Math.min(...ys);
	const maxY = Math.max(...ys);
	return { minX, maxX, minY, maxY, cx: (minX + maxX) / 2, cy: (minY + maxY) / 2 };
}

/** `node` with its frame set, or cleared when `parent` is undefined. */
function inFrame(node: GraphNode, parent: string | undefined): GraphNode {
	const { parent: _, ...data } = node.data;
	return { ...node, data: parent ? { ...data, parent } : data };
}

const edge = (source: string, sourceHandle: string, target: string, targetHandle: string): GraphEdge => ({
	id: uid('l'),
	type: 'socket',
	source,
	sourceHandle,
	target,
	targetHandle
});

// ── Make group ───────────────────────────────────────────────────────────────

/** Why `ids` can't be grouped, if they hold part of a zone: either node of a pair takes the
    other and the whole body, as a zone can't cross a group's edge
    (docs/graph/zones/how-zones-run.md#groups-and-nesting). Nodes of a body alone are fine. */
function partOfZone(editor: GraphEditor, ids: Set<string>): string | null {
	const zones = editor.zones;
	for (const [output, members] of zones.members()) {
		const input = zones.inputs.get(output)!;
		if (!ids.has(input) && !ids.has(output)) continue;
		const left = members.filter((id) => !ids.has(id));
		if (!left.length) continue;
		const name = (id: string) => {
			const n = editor.node(id);
			return n ? editor.nodeTitle(n.data) : id;
		};
		const pair = [input, output].filter((id) => !ids.has(id)).map(name);
		const body = left.length - pair.length;
		const missing = listOf([...pair, ...(body ? [rpt(['{n} node of its body', '{n} nodes of its body'], { n: body })] : [])]);
		return rpt('Make Group takes a whole zone: select {missing} too, or only nodes of its body.', { missing });
	}
	return null;
}

/** Move the selected nodes into a new group definition and replace them with an
    instance. Links crossing the selection become interface sockets, one per distinct
    socket on the outside. Then enter the new group, as Blender does. */
export function makeGroup(editor: GraphEditor): void {
	const selected = editor.nodes.filter((n) => n.selected && !isIO(editor, n));
	const groupType = editor.findKind('group');
	const inType = editor.findKind('group_input');
	const outType = editor.findKind('group_output');
	if (editor.readonly || !selected.length || !groupType || !inType || !outType) return;

	const ids = new Set(selected.map((n) => n.id));
	const part = partOfZone(editor, ids);
	if (part) return void report('warning', part, {}, 4000);
	const iface: GroupInterface = { inputs: [], outputs: [] };
	const instanceId = uid('n');
	const inputId = uid('n');
	const outputId = uid('n');
	const inner: GraphEdge[] = [];
	const outer: GraphEdge[] = [];
	const inputFor = new Map<string, string>(); // outside "node|handle" -> interface input id
	const outputFor = new Map<string, string>(); // inside "node|handle" -> interface output id

	for (const e of editor.edges) {
		const fromIn = ids.has(e.source);
		const toIn = ids.has(e.target);
		if (fromIn && toIn) {
			inner.push(e);
		} else if (!fromIn && toIn) {
			const key = `${e.source}|${e.sourceHandle}`;
			let sid = inputFor.get(key);
			if (!sid) {
				const sock = editor.socket(e.target, e.targetHandle);
				sid = uid('si');
				iface.inputs.push({ id: sid, name: sock?.name ?? newName('Input'), type: sock?.type.id ?? 'any' });
				inputFor.set(key, sid);
				outer.push(edge(e.source, e.sourceHandle!, instanceId, inHandle(sid)));
			}
			inner.push(edge(inputId, outHandle(sid), e.target, e.targetHandle!));
		} else if (fromIn && !toIn) {
			const key = `${e.source}|${e.sourceHandle}`;
			let sid = outputFor.get(key);
			if (!sid) {
				const sock = editor.socket(e.source, e.sourceHandle);
				sid = uid('so');
				iface.outputs.push({ id: sid, name: sock?.name ?? newName('Output'), type: sock?.type.id ?? 'any' });
				outputFor.set(key, sid);
				inner.push(edge(e.source, e.sourceHandle!, outputId, inHandle(sid)));
			}
			outer.push(edge(instanceId, outHandle(sid), e.target, e.targetHandle!));
		} else {
			outer.push(e);
		}
	}

	const b = bounds(selected);
	const io = (id: string, type: string, x: number): GraphNode => ({
		id,
		type: 'jig',
		position: { x, y: 0 },
		data: { type, values: {}, properties: {}, ui: {} }
	});
	// Frames go with the nodes; a node keeps its frame only if the frame goes too.
	const innerNodes: GraphNode[] = [
		io(inputId, inType, b.minX - b.cx - NODE_WIDTH - IO_GAP),
		...selected.map((n) => ({
			...inFrame(n, n.data.parent && ids.has(n.data.parent) ? n.data.parent : undefined),
			selected: false,
			position: { x: n.position.x - b.cx, y: n.position.y - b.cy }
		})),
		io(outputId, outType, b.maxX - b.cx + IO_GAP)
	];
	// The instance takes the frame the grouped nodes were in, if they shared one.
	const parents = new Set(selected.filter((n) => !n.data.parent || !ids.has(n.data.parent)).map((n) => n.data.parent));
	const parent = parents.size === 1 ? [...parents][0] : undefined;

	const gid = uid('g');
	const name = editor.uniqueGroupName(newName('NodeGroup'));
	editor.groups = { ...editor.groups, [gid]: canvasToGroup(name, iface, innerNodes, inner, editor.doc.scale) };

	const instance: GraphNode = {
		id: instanceId,
		type: 'jig',
		position: { x: b.cx - NODE_WIDTH / 2, y: b.cy },
		selected: true,
		data: { type: groupType, values: {}, properties: {}, ui: {}, group: gid, ...(parent ? { parent } : {}) }
	};
	editor.nodes = [
		...editor.nodes
			.filter((n) => !ids.has(n.id))
			.map((n) => (n.data.parent && ids.has(n.data.parent) ? inFrame(n, undefined) : n)),
		instance
	];
	editor.edges = outer;
	// Its nodes keep the sizes they were drawn at, so they're shown at once (QA-154).
	editor.doc.liveGroup(gid, innerNodes);
	enterGroup(editor, instanceId);
}

// ── Ungroup ──────────────────────────────────────────────────────────────────

/** Replace each selected group instance with a copy of its contents, reconnecting links
    through the interface. Unlinked instance inputs become the inner sockets' values. */
export function ungroup(editor: GraphEditor): void {
	const instances = editor.nodes.filter((n) => n.selected && editor.kindOf(n) === 'group' && n.data.group);
	if (editor.readonly || !instances.length) return;
	for (const inst of instances) ungroupOne(editor, inst);
}

function ungroupOne(editor: GraphEditor, inst: GraphNode): void {
	const def = editor.groupDef(inst.data.group!);
	if (!def) return;
	const problem = isLinkKey(inst.data.group) && editor.doc.linkProblem(inst.data.group!);
	if (problem) return report('warning', rpt('“{name}” can\'t be ungrouped: {problem}.', { name: def.name, problem }));
	const kinds = new Map(def.nodes.map((n) => [n.id, nodeDef(n.type)?.kind]));
	const isIn = (id: string) => kinds.get(id) === 'group_input';
	const isOut = (id: string) => kinds.get(id) === 'group_output';
	const body = def.nodes.filter((n) => !isIn(n.id) && !isOut(n.id));

	// Place the contents around where the instance was.
	const xs = body.map((n) => n.position[0]);
	const ys = body.map((n) => n.position[1]);
	const cx = body.length ? (Math.min(...xs) + Math.max(...xs) + NODE_WIDTH) / 2 : 0;
	const cy = body.length ? (Math.min(...ys) + Math.max(...ys)) / 2 : 0;
	const ids = new Map(body.map((n) => [n.id, uid('n')]));
	const scale = editor.doc.scale;
	// Frames inside keep their nodes; what was in no frame joins the instance's frame.
	const added: GraphNode[] = body.map((n) => ({
		...canvasNode(
			ids.get(n.id)!,
			{ x: inst.position.x + (NODE_WIDTH / 2 + n.position[0] - cx) * scale, y: inst.position.y + (n.position[1] - cy) * scale },
			{
				...nodeData(structuredClone(n), scale),
				parent: (n.parent && ids.get(n.parent)) || inst.data.parent
			}
		),
		selected: true
	}));
	for (const n of added) if (!n.data.parent) delete n.data.parent;

	const outside = editor.edges.filter((e) => e.source !== inst.id && e.target !== inst.id);
	const intoInstance = new Map(
		editor.edges.filter((e) => e.target === inst.id).map((e) => [socketId(e.targetHandle), e])
	);
	const fromInstance = editor.edges.filter((e) => e.source === inst.id);
	const links: GraphEdge[] = [];

	/** Outside sources feeding interface input `sid`, or null if it's unlinked. */
	const outerSource = (sid: string) => intoInstance.get(sid) ?? null;

	for (const l of def.links) {
		const [src, out] = l.from;
		const [dst, inp] = l.to;
		if (isOut(dst)) continue; // handled per outer link below
		if (!ids.has(dst)) continue;
		if (isIn(src)) {
			const outerEdge = outerSource(out);
			if (outerEdge) {
				links.push(edge(outerEdge.source, outerEdge.sourceHandle!, ids.get(dst)!, inHandle(inp)));
			} else {
				// Unlinked group input: its value moves onto the inner socket.
				const value = inst.data.values[out] ?? def.interface.inputs.find((s) => s.id === out)?.default;
				const node = added.find((n) => n.id === ids.get(dst));
				if (node && value !== undefined) node.data.values[inp] = value;
			}
		} else if (ids.has(src)) {
			links.push(edge(ids.get(src)!, outHandle(out), ids.get(dst)!, inHandle(inp)));
		}
	}

	// Links leaving the instance: follow the Group Output socket back to its inner source.
	const feeding = new Map(def.links.filter((l) => isOut(l.to[0])).map((l) => [l.to[1], l.from]));
	for (const e of fromInstance) {
		const from = feeding.get(socketId(e.sourceHandle));
		if (!from) continue;
		const [src, out] = from;
		if (ids.has(src)) {
			links.push(edge(ids.get(src)!, outHandle(out), e.target, e.targetHandle!));
		} else if (isIn(src)) {
			const outerEdge = outerSource(out); // pass-through: input straight to output
			if (outerEdge) links.push(edge(outerEdge.source, outerEdge.sourceHandle!, e.target, e.targetHandle!));
		}
	}

	editor.nodes = [
		...editor.nodes.filter((n) => n.id !== inst.id).map((n) => (n.selected ? { ...n, selected: false } : n)),
		...added
	];
	editor.edges = [...outside, ...links];
}

// ── Make unique ──────────────────────────────────────────────────────────────

/** Point this instance at a copy of its definition, leaving other instances alone. */
export function makeUnique(editor: GraphEditor, instanceId: string): void {
	const inst = editor.node(instanceId);
	if (isLinkKey(inst?.data.group)) return void makeLocal(editor, instanceId);
	const def = inst?.data.group ? editor.groupDef(inst.data.group) : undefined;
	if (editor.readonly || !inst || !def) return;
	const gid = uid('g');
	const name = editor.uniqueGroupName(def.name);
	editor.groups = { ...editor.groups, [gid]: { ...structuredClone(def), name } };
	editor.updateData(instanceId, (d) => ({ ...d, group: gid }));
	report('info', rpt('“{name}” is now a separate copy.', { name }), {}, 2500);
}

// ── Make local ───────────────────────────────────────────────────────────────

/** Blender's Make Local: copy a linked instance's definition into this workflow and point
    the instance at the copy, which no longer follows its source. Other linked instances
    stay linked, and so do linked groups inside it. Returns the new group's id. */
export function makeLocal(editor: GraphEditor, instanceId: string): string | null {
	const inst = editor.node(instanceId);
	const key = inst?.data.group;
	const def = key && isLinkKey(key) ? editor.groupDef(key) : undefined;
	if (editor.readonly || !inst || !def) return null;
	const problem = editor.doc.linkProblem(key!);
	if (problem) {
		report('warning', rpt('“{name}” can\'t be made local: {problem}.', { name: def.name, problem }));
		return null;
	}
	const { link: _, ...rest } = structuredClone(def);
	const gid = uid('g');
	const name = editor.uniqueGroupName(def.name);
	editor.groups = { ...editor.groups, [gid]: { ...rest, name } };
	editor.updateData(instanceId, (d) => ({ ...d, group: gid }));
	report('info', rpt('“{name}” is now a local copy that can be edited here.', { name }), {}, 2500);
	return gid;
}

// ── Enter / exit ─────────────────────────────────────────────────────────────
// The path is the area's own: other areas showing the workflow stay where they are.

export function enterGroup(editor: GraphEditor, instanceId: string): boolean {
	const inst = editor.node(instanceId);
	const gid = inst?.data.group;
	if (!inst || !gid || !editor.groups[gid]) return false;
	editor.doc.liveGroup(gid);
	editor.path = [...editor.path, { group: gid, instance: instanceId }];
	return true;
}

/** Leave groups until `depth` levels remain (1 = back at the root). Selects the instance
    the user came out of. */
export function exitTo(editor: GraphEditor, depth: number): void {
	if (depth < 1 || depth >= editor.path.length) return;
	const cameFrom = editor.path[depth].instance;
	editor.path = editor.path.slice(0, depth);
	editor.nodes = editor.nodes.map((n) => (!!n.selected === (n.id === cameFrom) ? n : { ...n, selected: n.id === cameFrom }));
}

export const exitGroup = (editor: GraphEditor) => exitTo(editor, editor.path.length - 1);

/** Blender's Tab: enter the selected group instance, or leave the current group. */
export function toggleGroup(editor: GraphEditor): void {
	const selected = editor.nodes.filter((n) => n.selected);
	if (selected.length === 1 && editor.kindOf(selected[0]) === 'group' && enterGroup(editor, selected[0].id)) return;
	exitGroup(editor);
}
