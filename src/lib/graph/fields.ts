/* Which sockets of a group carry a field, from links alone, as Blender infers its sockets' shapes:
   the editor's twin of `engine/jig/compiler/fields.py` (docs/graph/fields.md#where-a-field-goes),
   for drawing a socket as a diamond and a link that gives a field where one can't go as invalid.
   The engine's is the one a run goes by and names the error; this one only draws, and looks no
   further than the group: a group instance's outputs are drawn as one value, and its inputs as
   taking anything. A queue, never recursion. */

import type { NodeDescriptor } from './types.ts';

/** A node as the rule needs it: one with a field socket, a reroute, or one that takes any value
    (a group instance, a Preview). Any other node takes no field and gives none. */
export interface FieldNode {
	id: string;
	/** Its inputs that take a field, by handle, or every one. */
	takes: Set<string> | 'any';
	/** Its outputs that are always fields. */
	sources: string[];
	/** Its outputs that are fields when an input takes one. */
	dependents: string[];
	/** Its inputs whose field is worked out on another geometry, which make no output one. */
	elsewhere?: Set<string>;
	/** A reroute's output, which gives what comes in. */
	passes?: string;
	/** A muted node's sockets, by handle with their types: each linked output passes on the
	    input the engine's `internal_input` picks, as `internalLinks` does. */
	muted?: { inputs: Typed[]; outputs: Typed[] };
}

/** A socket's handle and type id. */
export interface Typed {
	handle: string;
	type: string;
}

/** How well an input of one type passes through to an output of another on a muted node:
    the registry's `internalLinkPriority`, given by the caller, as the rule has no registry. */
export type Priority = (from: string, to: string) => number;

/** The socket types a field can be, the engine's `fields.TYPES`. */
const FIELD_TYPES = new Set(['float', 'int', 'bool', 'vector2', 'vector3', 'vector4', 'colour']);

type Props = Record<string, unknown>;

/** Whether a socket of a field node can carry one at the type it's resolved to: always, but one
    whose type a property gives, which can only where that's a field's type. */
export function fieldType(s: { type_from?: string }, type: string): boolean {
	return !s.type_from || FIELD_TYPES.has(type);
}

/** A socket's type id, its property's value where a property gives it. */
function typeOf(s: { type: string | null; type_from?: string }, def: NodeDescriptor, props: Props): string {
	if (!s.type_from) return s.type ?? '';
	return String(props[s.type_from] ?? def.properties?.find((p) => p.id === s.type_from)?.default ?? '');
}

/** The properties a node's socket types are given by, as the rule's key keeps them. */
function typeProps(def: NodeDescriptor, props: Props | undefined): string {
	const named = [...def.inputs, ...def.outputs].flatMap((s) => (s.type_from ? [s.type_from] : []));
	if (!named.length || !props) return '';
	return JSON.stringify(Object.fromEntries([...new Set(named)].map((p) => [p, props[p]])));
}

/** A link as the rule needs it. */
export interface FieldLink {
	id: string;
	source: string;
	sourceHandle?: string | null;
	target: string;
	targetHandle?: string | null;
}

export class Fields {
	/** The outputs that give a field, as `node|handle`. */
	outputs = new Set<string>();
	/** The inputs given one. */
	fed = new Set<string>();
	/** The links that give one where it can't go, by id. */
	refused = new Set<string>();
}

type Lookup = (type: string) => NodeDescriptor | undefined;

export const key = (node: string, handle: string | null | undefined) => `${node}|${handle ?? ''}`;

const NONE = new Fields();

const counts = new WeakMap<NodeDescriptor, boolean>();

/** Whether the rule needs a node of this type: worked out once a type, as it's asked each time
    the canvas's nodes move. */
export function needed(def: NodeDescriptor): boolean {
	let found = counts.get(def);
	if (found === undefined) {
		found = def.kind === 'reroute' || def.kind === 'group' || def.kind === 'preview' || def.inputs.some((i) => i.field) || def.outputs.some((o) => o.field === 'source');
		counts.set(def, found);
	}
	return found;
}

/** The node a descriptor makes, for the rule, given its properties; undefined for one that takes
    and gives no field. An input whose type a property gives takes one only when that type is a
    field's (a Switch of Text takes none), as the engine's `_takes`. */
export function fieldNode(id: string, def: NodeDescriptor, props: Props = {}): FieldNode | undefined {
	if (def.kind === 'reroute') return { id, takes: 'any', sources: [], dependents: [], passes: `out:${def.outputs[0]?.id}` };
	if (def.kind === 'group' || def.kind === 'preview') return { id, takes: 'any', sources: [], dependents: [] };
	const takes = new Set(def.inputs.filter((i) => i.field && fieldType(i, typeOf(i, def, props))).map((i) => `in:${i.id}`));
	const sources = def.outputs.filter((o) => o.field === 'source').map((o) => `out:${o.id}`);
	const dependents = def.outputs.filter((o) => o.field === 'dependent').map((o) => `out:${o.id}`);
	const elsewhere = new Set(def.inputs.filter((i) => i.field_on).map((i) => `in:${i.id}`));
	return takes.size || sources.length ? { id, takes, sources, dependents, elsewhere } : undefined;
}

/** The nodes the rule needs, a line each, `id`, type, whether it's muted and the properties its
    socket types are given by: kept as the live group's state, changed only when they do, so
    moving and measuring nodes, which replace the list, don't have every link look again (as
    `view.svelte.ts`'s `zoneKey`). */
export function fieldKey(nodes: { id: string; data: { type: string; mute?: boolean; properties?: Props } }[], lookup: Lookup): string {
	let key = '';
	for (const n of nodes) {
		const def = lookup(n.data.type);
		// A muted node passes on what it's given, so it's drawn as taking anything.
		if (def && (n.data.mute || needed(def))) key += `${key ? '\n' : ''}${n.id}\t${n.data.type}\t${n.data.mute ? 'm' : ''}\t${typeProps(def, n.data.properties)}`;
	}
	return key;
}

/** A muted node for the rule: it takes anything, and passes on what its outputs' inputs are given. */
function mutedNode(id: string, def: NodeDescriptor, props: Props): FieldNode {
	const typed = (s: { id: string; type: string | null; type_from?: string }, side: 'in' | 'out') => ({ handle: `${side}:${s.id}`, type: typeOf(s, def, props) });
	const muted = { inputs: def.inputs.map((i) => typed(i, 'in')), outputs: def.outputs.map((o) => typed(o, 'out')) };
	return { id, takes: 'any', sources: [], dependents: [], muted };
}

export function fieldNodes(key: string, lookup: Lookup): FieldNode[] {
	if (!key) return [];
	return key.split('\n').flatMap((line) => {
		const [id, type, muted, props] = line.split('\t');
		const def = lookup(type);
		const given: Props = props ? JSON.parse(props) : {};
		const made = def && (muted ? mutedNode(id, def, given) : fieldNode(id, def, given));
		return made ? [made] : [];
	});
}

/** The fields of a group with `nodes` (those `fieldNode` makes) and `links`; `priority` picks a
    muted node's inputs, as the engine's. */
export function fieldsOf(nodes: FieldNode[], links: FieldLink[], priority: Priority = (a, b) => (a === b ? 2 : 0)): Fields {
	if (!nodes.some((n) => n.sources.length)) return NONE;
	const found = new Fields();
	const byId = new Map(nodes.map((n) => [n.id, n]));
	const from = new Map<string, FieldLink[]>();
	const linked = new Set<string>();
	for (const l of links) {
		const k = key(l.source, l.sourceHandle);
		from.set(k, [...(from.get(k) ?? []), l]);
		linked.add(k).add(key(l.target, l.targetHandle));
	}
	// The input a muted node's output passes on: the best type match, a linked one over one
	// that isn't (`internal_input`).
	const through = (n: FieldNode, out: Typed): string | undefined => {
		let best: string | undefined;
		let bestPriority = -1;
		let bestLinked = false;
		for (const inp of n.muted?.inputs ?? []) {
			const p = priority(inp.type, out.type);
			if (p < 0) continue;
			const isLinked = linked.has(key(n.id, inp.handle));
			if (p > bestPriority || (isLinked && !bestLinked)) [best, bestPriority, bestLinked] = [inp.handle, p, isLinked];
		}
		return best;
	};
	const queue: string[] = [];
	const give = (k: string) => {
		if (found.outputs.has(k)) return;
		found.outputs.add(k);
		queue.push(k);
	};
	for (const n of nodes) for (const h of n.sources) give(key(n.id, h));
	while (queue.length) {
		for (const l of from.get(queue.pop()!) ?? []) {
			found.fed.add(key(l.target, l.targetHandle));
			const to = byId.get(l.target);
			if (!to || (to.takes !== 'any' && !to.takes.has(l.targetHandle ?? ''))) found.refused.add(l.id);
			else if (to.passes) give(key(to.id, to.passes));
			else if (to.muted) {
				for (const out of to.muted.outputs) if (through(to, out) === (l.targetHandle ?? '')) give(key(to.id, out.handle));
			}
			else if (!to.elsewhere?.has(l.targetHandle ?? '')) for (const h of to.dependents) give(key(to.id, h));
		}
	}
	return found;
}
