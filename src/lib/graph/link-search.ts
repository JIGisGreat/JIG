/* Blender's link-drag search: a link dropped in empty space offers every node with a socket it
   fits, "Math ▸ Value", by the Add menu's menus and searchable as it is
   (docs/editors/node-editor/editing.md#placing-nodes). Picking one adds the node and links that
   socket. */

import type { PopupMenuItem } from '#lib/components/PopupMenu.svelte';
import { findAsset, findPrompt } from '#lib/editors/assets/library.svelte.ts';
import { assetLibraries, isLibraryKey } from '#lib/editors/assets/asset-libraries.svelte.ts';
import { AGENT_PREFIX, addItems } from './add-items.ts';
import { PROMPT_PREFIX, type GraphEditor } from './editor.svelte.ts';
import { canConvert, nodeDef, placedAs, resolveSockets, unusedByMenu } from './registry.svelte.ts';
import type { GraphNodeData, GroupInterface, ResolvedSocket } from './types.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

/** The socket a link was dragged from: an output (`source`) or an input (`target`). */
export interface LinkFrom {
	nodeId: string;
	handle: string;
	side: 'source' | 'target';
}

/** What an item adds (an Add menu id) and the handle of its socket to link. */
export interface LinkPick {
	add: string;
	handle: string;
}

/** The Add menu's menus, each item one socket of a node that fits, keyed in `picks`. */
export function linkItems(editor: GraphEditor, from: LinkFrom): { items: PopupMenuItem[]; picks: Map<string, LinkPick> } {
	const picks = new Map<string, LinkPick>();
	const at = editor.socket(from.nodeId, from.handle);
	if (!at || editor.readonly) return { items: [], picks };
	const outputs = editor.nodes.filter((n) => editor.kindOf(n) === 'group_output').map((n) => n.data.type);

	// The Add menu's lines stay where something follows them.
	const fit = (entries: PopupMenuItem[]): PopupMenuItem[] => {
		const out: PopupMenuItem[] = [];
		let line = false;
		for (const entry of entries) {
			line ||= !!entry.separator;
			if (entry.children) {
				const children = fit(entry.children);
				if (!children.length) continue;
				out.push({ ...entry, separator: line && out.length > 0, children });
				line = false;
				continue;
			}
			if (outputs.includes(entry.id)) continue; // one Group Output
			const node = probeNode(editor, entry.id);
			if (!node) continue;
			const sockets = resolveSockets(node.data, editor.iface, node.iface, editor.widgetHints);
			// Not inputs hidden on the new node, which its menus' values don't use.
			const fitting =
				from.side === 'source'
					? sockets.inputs.filter((s) => takes(at, s, node.data) && !unusedByMenu(node.data, s, sockets.inputs, () => false))
					: sockets.outputs.filter((s) => gives(s, at, node.data));
			for (const s of fitting) {
				const id = `${entry.id}|${s.handle}`;
				picks.set(id, { add: entry.id, handle: s.handle });
				out.push({
					id,
					label: `${entry.label} ▸ ${socketName(s, node.data)}`,
					description: s.description ?? entry.description,
					keywords: [entry.keywords, s.name !== s.label ? s.name : ''].filter(Boolean).join(' ') || undefined,
					icon: entry.icon,
					separator: line && out.length > 0
				});
				line = false;
			}
		}
		return out;
	};
	return { items: fit(addItems(editor)), picks };
}

/** A new node's data for an Add menu id, as it would be added, with what resolves its group: what
    link-drag search fits a link to, and the Add menu's details show. */
export function probeNode(editor: GraphEditor, id: string): { data: GraphNodeData; iface: (g: string) => GroupInterface | undefined } | null {
	if (id.startsWith('group:') || id.startsWith('asset:')) {
		const type = editor.findKind('group');
		const key = id.slice(id.indexOf(':') + 1);
		let gid = key;
		let iface: GroupInterface | undefined;
		if (id.startsWith('group:')) iface = editor.groupIface(key);
		else if (key.startsWith(PROMPT_PREFIX)) iface = findPrompt(key)?.interface;
		else if (isLibraryKey(key)) iface = assetLibraries.items.find((i) => i.key === key)?.interface;
		else {
			const asset = findAsset(key);
			// One of this workflow's own groups is added as a local instance (`addAsset`).
			const local = asset?.workflow.id === editor.doc.workflowId;
			gid = local ? asset!.group : key;
			iface = local ? editor.groupIface(gid) : asset?.interface;
		}
		if (!type || !iface) return null;
		const found = iface;
		return { data: { type, group: gid, values: {}, properties: {}, ui: {} }, iface: (g) => (g === gid ? found : editor.groupIface(g)) };
	}
	// An agent is the node the engine places one as, with it picked.
	const agent = id.startsWith(AGENT_PREFIX) ? placedAs('agent', { key: id.slice(AGENT_PREFIX.length) }) : null;
	const type = agent?.type ?? id;
	const def = nodeDef(type);
	if (!def) return null;
	const properties = Object.fromEntries(def.properties.map((p) => [p.id, p.default]));
	const values = agent?.values ?? {};
	return { data: { type, values, properties, ui: {} }, iface: editor.groupIface };
}

/** An input of the new node that takes a link from output `out`. An item list's empty socket
    takes what one of its item types does, and adds the item. */
function takes(out: ResolvedSocket, inp: ResolvedSocket, data: GraphNodeData): boolean {
	if (inp.virtual) {
		if (!inp.itemList || out.virtual) return false;
		const list = nodeDef(data.type)?.items?.find((l) => l.id === inp.itemList);
		return !!list && (out.type.id === 'any' || list.types.some((t) => canConvert(out.type.id, t)));
	}
	return out.virtual || canConvert(out.type.id, inp.type.id);
}

/** An output of the new node that gives input `inp` a link. An output list's empty socket gives
    what one of its item types does, and adds the item. */
function gives(out: ResolvedSocket, inp: ResolvedSocket, data: GraphNodeData): boolean {
	if (out.virtual) {
		if (!out.itemList || inp.virtual) return false;
		const list = nodeDef(data.type)?.items?.find((l) => l.id === out.itemList);
		return !!list && (inp.type.id === 'any' || list.types.some((t) => canConvert(t, inp.type.id)));
	}
	return inp.virtual || canConvert(out.type.id, inp.type.id);
}

function socketName(s: ResolvedSocket, data: GraphNodeData): string {
	if (s.virtual && s.itemList) return t.node(nodeDef(data.type)?.items?.find((l) => l.id === s.itemList)?.name) ?? t('New');
	return s.label;
}
