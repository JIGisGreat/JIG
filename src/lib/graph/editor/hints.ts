/* What a group's links say, read from the live group or its document JSON: the nodes and links
   of a group, and the widget hints an interface input takes from the inputs it feeds. */

import { menuOf, nodeDef, socketId } from '../registry.svelte.ts';
import { NUMBER_LIMITS, type WidgetHints } from '../types.ts';
import type { GraphDoc } from '../editor.svelte.ts';

/** Nodes and links of a group: live if it's shown, document JSON otherwise. */
export function graphOf(doc: GraphDoc, gid: string) {
	const live = doc.live.get(gid);
	if (live) {
		return {
			nodes: live.nodes.map((n) => ({ id: n.id, type: n.data.type, group: n.data.group, items: n.data.items })),
			links: live.edges.map((e) => [
				[e.source, socketId(e.sourceHandle)],
				[e.target, socketId(e.targetHandle)]
			])
		};
	}
	const g = doc.groups[gid];
	return g && { nodes: g.nodes, links: g.links.map((l) => [l.from, l.to]) };
}

/** How an interface input's widget looks, from the inputs it's linked to inside the
    group: a Menu's options (as in Blender), a text input's suggestion source, multi-line
    text, a path, a number's limits. The first linked input to offer each wins. Follows nested
    group instances with a stack, not recursion. */
export function widgetHints(doc: GraphDoc, groupId: string, socket: string): WidgetHints {
	const hints: WidgetHints = {};
	const stack: [string, string][] = [[groupId, socket]];
	const seen = new Set<string>();
	while (stack.length) {
		const [gid, sid] = stack.pop()!;
		const key = `${gid}|${sid}`;
		if (seen.has(key)) continue;
		seen.add(key);
		const g = graphOf(doc, gid);
		if (!g) continue;
		// Outputs carrying this socket: the Group Input copies', then reroutes' after them.
		const sources: [string, string][] = g.nodes
			.filter((n) => nodeDef(n.type)?.kind === 'group_input')
			.map((n) => [n.id, sid]);
		const rerouted = new Set<string>();
		while (sources.length) {
			const [node, socket] = sources.shift()!;
			for (const [from, to] of g.links) {
				if (from[0] !== node || from[1] !== socket) continue;
				const target = g.nodes.find((n) => n.id === to[0]);
				const def = target && nodeDef(target.type);
				if (!def) continue;
				if (def.kind === 'reroute') {
					if (!rerouted.has(target.id)) sources.push([target.id, def.outputs[0]?.id]);
					rerouted.add(target.id);
				} else if (def.kind === 'group' && target.group) {
					stack.push([target.group, to[1]]);
				} else {
					const declared = def.inputs.find((i) => i.id === to[1]);
					const input = declared && menuOf(def, declared, target.items);
					if (input?.options?.length) hints.options ??= input.options;
					if (input?.suggest) hints.suggest ??= input.suggest;
					if (input?.subtype && !hints.subtype) {
						hints.subtype = input.subtype;
						if (input.picture) hints.picture = input.picture;
					}
					if (input?.multiline) hints.multiline = true;
					for (const l of NUMBER_LIMITS) if (input?.[l] != null) hints[l] ??= input[l];
				}
			}
		}
	}
	return hints;
}
