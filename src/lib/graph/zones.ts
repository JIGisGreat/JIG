/* Which zone each node of a group is in, from links alone, as Blender works it out: the editor's
   twin of `engine/jig/compiler/membership.py` (docs/graph/zones/how-zones-run.md#whats-in-a-zone),
   for drawing each zone's region and a link out of a body as invalid. The engine's is the one a run
   goes by and the one that names errors; this one only draws, and draws nothing for zones that
   don't nest. Loops and sets, never recursion. */

import { appearance } from '#lib/app/appearance.svelte.ts';
import type { NodeDescriptor, NodeKind } from './types.ts';

/** A zone's colour, by its Input's node type: the one Preferences › Themes sets, else the
    theme's token for it (`--ne-zone-logic-repeat_input`), else every zone's. */
export function zoneColour(type: string): string {
	return appearance.zones[type] ?? `var(--ne-zone-${type.replace(/\W/g, '-')}, var(--ne-zone-default))`;
}

/** A node as the rule needs it: only zone nodes and Group Outputs need their kinds, as any
    other node is in a zone by its links alone. */
export interface ZoneNode {
	id: string;
	kind: NodeKind;
	type: string;
	/** A zone Input's Output, by id. */
	pair?: string;
	/** A zone Input's Output's type, from its descriptor. */
	pairType?: string;
}

/** A group's zones, by the ids of their Outputs. */
export class Zones {
	/** Each zone Output's Input, for the pairs that are sound. */
	inputs = new Map<string, string>();
	/** Each zone Input's Output. */
	outputs = new Map<string, string>();
	/** The zone each node is in, innermost: a zone's pair is in the zone around it. */
	zone = new Map<string, string>();
	/** Each zone's zones around it. */
	around = new Map<string, Set<string>>();

	/** Whether `zone` is `outer` or inside it; every zone is inside no zone. */
	inside(zone: string | undefined, outer: string | undefined): boolean {
		return outer === undefined || zone === outer || (!!zone && !!this.around.get(zone)?.has(outer));
	}

	/** Whether a link leaves a zone's body: from a node in it, or its Input, to anything outside
	    but its Output (docs/graph/zones/how-zones-run.md#whats-in-a-zone). */
	leaves(source: string, target: string): boolean {
		const gives = this.outputs.get(source) ?? this.zone.get(source);
		const takes = this.inputs.has(target) ? target : this.zone.get(target);
		return !this.inside(takes, gives);
	}

	/** Each zone's nodes, by its Output: the pair, its body, and the zones nested in it with
	    theirs. */
	members(): Map<string, string[]> {
		const out = new Map<string, string[]>([...this.inputs].map(([o, i]) => [o, [i, o]]));
		const add = (zone: string, node: string) => {
			out.get(zone)?.push(node);
			for (const z of this.around.get(zone) ?? []) out.get(z)?.push(node);
		};
		for (const [node, zone] of this.zone) add(zone, node);
		return out;
	}
}

const NONE = new Zones();

const ZONE_KINDS = new Set<NodeKind | undefined>(['zone_input', 'zone_output', 'group_output']);
type Lookup = (type: string) => NodeDescriptor | undefined;

/** The nodes whose kinds decide what's in each zone, a line each: kept as the live group's
    state, changed only when they do, so moving and measuring nodes, which replace the list,
    don't have every link look at the zones again. */
export function zoneKey(nodes: { id: string; data: { type: string; pair?: string } }[], lookup: Lookup): string {
	let key = '';
	for (const n of nodes) if (ZONE_KINDS.has(lookup(n.data.type)?.kind)) key += `${key ? '\n' : ''}${n.id}\t${n.data.type}\t${n.data.pair ?? ''}`;
	return key;
}

export function zoneNodes(key: string, lookup: Lookup): ZoneNode[] {
	if (!key) return [];
	return key.split('\n').map((line) => {
		const [id, type, pair] = line.split('\t');
		const def = lookup(type)!;
		return { id, type, kind: def.kind, pair: pair || undefined, pairType: def.pair };
	});
}

/** The zones of a group with `nodes` (its zone nodes and Group Outputs; any other node only
    needs to be in `links`) and `links`. */
export function zonesOf(nodes: ZoneNode[], links: { source: string; target: string }[]): Zones {
	if (!nodes.some((n) => n.kind === 'zone_input' || n.kind === 'zone_output')) return NONE;
	const found = new Zones();
	const byId = new Map(nodes.map((n) => [n.id, n]));
	for (const n of nodes) {
		const other = n.kind === 'zone_input' && n.pair ? byId.get(n.pair) : undefined;
		if (other && other.type === n.pairType && !found.inputs.has(other.id)) found.inputs.set(other.id, n.id);
	}
	const zones = found.inputs;
	const outputs = (found.outputs = new Map([...zones].map(([o, i]) => [i, o])));

	// Each node's links out, and the pair's own: an Output depends on what its Input does.
	const ids = new Set([...byId.keys(), ...links.flatMap((l) => [l.source, l.target])]);
	const out = new Map<string, string[]>([...ids].map((id) => [id, []]));
	const into = new Map<string, number>([...ids].map((id) => [id, 0]));
	const link = (from: string, to: string) => {
		out.get(from)!.push(to);
		into.set(to, into.get(to)! + 1);
	};
	for (const l of links) link(l.source, l.target);
	for (const [o, i] of zones) link(i, o);

	// The zones each node depends on, in link order (Kahn).
	const EMPTY = new Set<string>();
	const depends = new Map<string, Set<string>>();
	const ready = [...ids].filter((id) => into.get(id) === 0);
	while (ready.length) {
		const id = ready.pop()!;
		let gives = depends.get(id) ?? EMPTY;
		if (outputs.has(id)) gives = new Set([...gives, outputs.get(id)!]);
		else if (zones.has(id)) gives = new Set([...gives].filter((z) => z !== id));
		for (const to of out.get(id)!) {
			if (gives.size) depends.set(to, new Set([...(depends.get(to) ?? []), ...gives]));
			into.set(to, into.get(to)! - 1);
			if (into.get(to) === 0) ready.push(to);
		}
	}

	// The zones around each zone, closed; zones each partly inside the other have none.
	const around = closed(new Map([...zones.keys()].map((o) => [o, new Set([...(depends.get(o) ?? [])].filter((z) => z !== o))])));
	for (const [o, outer] of around) if (outer.has(o)) outer.clear();
	found.around = around;

	for (const id of ids) {
		const kind = byId.get(id)?.kind;
		if (kind === 'group_output') continue; // never in a zone: a link from a body into it is invalid
		const ds = zones.has(id) ? around.get(id)! : outputs.has(id) ? around.get(outputs.get(id)!)! : (depends.get(id) ?? EMPTY);
		if (!ds.size) continue;
		let inner = '';
		for (const z of ds) if (!inner || around.get(z)!.size > around.get(inner)!.size) inner = z;
		// In two zones, neither inside the other: the engine names it, and it's drawn in neither.
		if ([...ds].some((z) => z !== inner && !around.get(inner)!.has(z))) continue;
		found.zone.set(id, inner);
	}
	return found;
}

/** `around` with the zones around each zone around a zone added, depth first on an explicit
    stack. A zone around itself keeps itself, for the caller to leave out. */
function closed(around: Map<string, Set<string>>): Map<string, Set<string>> {
	const done = new Set<string>();
	for (const start of around.keys()) {
		if (done.has(start)) continue;
		const stack: [string, string[]][] = [[start, [...around.get(start)!]]];
		const onStack = new Set([start]);
		while (stack.length) {
			const [zone, todo] = stack[stack.length - 1];
			const next = todo.pop();
			if (next === undefined) {
				stack.pop();
				onStack.delete(zone);
				done.add(zone);
				// Sound zones nest in a chain, so the innermost one around it has the rest around it.
				let inner: string | undefined;
				for (const z of around.get(zone)!) if (around.has(z) && (!inner || around.get(z)!.size > around.get(inner)!.size)) inner = z;
				if (inner) for (const z of around.get(inner)!) around.get(zone)!.add(z);
			} else if (onStack.has(next)) {
				around.get(zone)!.add(zone);
			} else if (!done.has(next) && around.has(next)) {
				onStack.add(next);
				stack.push([next, [...around.get(next)!]]);
			}
		}
	}
	return around;
}

type Point = { x: number; y: number };

/** The convex hull around `boxes`, each grown by `pad` with rounded corners, as a polygon going
    round: a zone's region. The hull of their corners first, then each corner left on it
    rounded, so a big zone sorts four points a node rather than one per step of every arc. */
export function hull(boxes: { x: number; y: number; w: number; h: number }[], pad: number): Point[] {
	const corners = boxes.flatMap((b) => [
		{ x: b.x, y: b.y },
		{ x: b.x + b.w, y: b.y },
		{ x: b.x + b.w, y: b.y + b.h },
		{ x: b.x, y: b.y + b.h }
	]);
	const ARC = 16;
	const round = convex(corners).flatMap((c) =>
		Array.from({ length: ARC }, (_, i) => {
			const a = (i / ARC) * 2 * Math.PI;
			return { x: c.x + pad * Math.cos(a), y: c.y + pad * Math.sin(a) };
		})
	);
	return convex(round);
}

/** The convex hull of `points`, going round (monotone chain). */
function convex(points: Point[]): Point[] {
	if (points.length < 3) return points;
	const pts = [...points].sort((a, b) => a.x - b.x || a.y - b.y);
	const cross = (o: Point, a: Point, b: Point) => (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x);
	const half = (list: Point[]) => {
		const out: Point[] = [];
		for (const p of list) {
			while (out.length >= 2 && cross(out[out.length - 2], out[out.length - 1], p) <= 0) out.pop();
			out.push(p);
		}
		out.pop();
		return out;
	};
	return [...half(pts), ...half(pts.reverse())];
}
