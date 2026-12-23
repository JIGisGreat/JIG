/* `GraphEditor`'s item lists (../editor.svelte.ts, docs/graph/nodes/item-lists.md): the items a new
   node starts with, adding, renaming, moving and removing them, and lists that follow a text. */

import { canConvert, inHandle, nodeDef, outHandle } from '../registry.svelte.ts';
import { uid } from '../convert.svelte.ts';
import type { Item, ItemsDescriptor, NodeDescriptor } from '../types.ts';
import { placeholders } from '#lib/utils/format_string.ts';
import { findPrompt } from '#lib/editors/assets/library.svelte.ts';
import { PROMPT_PREFIX, without } from './view.svelte.ts';
import { EditorGroups } from './groups.svelte.ts';

/** What an item list that follows a text input wants an item for (`followText`). */
type Followed = { name: string; type?: string; default?: unknown };

/** The variables of the prompt a Fill Prompt names, by key or id; null while it isn't one in
    the library. */
function promptVariables(key: string): Followed[] | null {
	const k = key.trim();
	return findPrompt(k.startsWith(PROMPT_PREFIX) ? k : PROMPT_PREFIX + k)?.variables ?? null;
}

/** Item lists (docs/graph/nodes/item-lists.md): a node's lists of sockets. */
export class EditorItems extends EditorGroups {
	/** The items a new node of a type starts with, each list's `start` as many or by name, as
	    its data's `items` (none when it has none). */
	protected startingItems(def: NodeDescriptor, properties: Record<string, unknown>): { items?: Record<string, Item[]> } {
		const items: Record<string, Item[]> = {};
		for (const list of def.items) {
			const start = list.start ?? 0;
			const names = typeof start === 'number' ? Array.from({ length: start }, () => list.item_name) : start;
			const typed = list.type_from && properties[list.type_from];
			const made: Item[] = [];
			for (const [i, name] of names.entries()) {
				made.push({
					id: uid('it'),
					name: list.numbered ? String(i) : this.uniqueItemName(made, name),
					type: typeof typed === 'string' ? typed : list.default_type
				});
			}
			if (made.length) items[list.id] = made;
		}
		return Object.keys(items).length ? { items } : {};
	}

	/** Item lists that follow a text input, made from its default (Format String's Format). */
	protected followDefaults(id: string, def: NodeDescriptor): void {
		for (const list of def.items) {
			const text = list.follows && def.inputs.find((i) => i.id === list.follows)?.default;
			if (typeof text === 'string') this.followText(id, list.follows!, text);
		}
	}

	itemsOf(nodeId: string, list: string): Item[] {
		return this.node(this.holder(nodeId, list))?.data.items?.[list] ?? [];
	}

	/** The node that keeps a list: a zone Input's paired list is its Output's
	    (docs/graph/zones/kinds.md#repeat), so it's changed there from either node. */
	private holder(nodeId: string, list: string): string {
		return (this.listDescriptor(nodeId, list)?.paired && this.pairOf(nodeId)) || nodeId;
	}

	/** The nodes a list's items are sockets on: the node, and a zone's other node when it shows
	    the same list. */
	private showing(nodeId: string, list: string): string[] {
		const other = this.pairOf(nodeId);
		const desc = other && this.listDescriptor(other, list);
		return desc && (desc.paired || this.listDescriptor(nodeId, list)?.paired) ? [nodeId, other] : [nodeId];
	}

	/** A numbered list's items are renamed to their places as they're added, moved and removed. */
	private setItems(nodeId: string, list: string, items: Item[]): void {
		const numbered = this.listDescriptor(nodeId, list)?.numbered;
		const next = numbered ? items.map((it, i) => ({ ...it, name: String(i) })) : items;
		this.updateData(this.holder(nodeId, list), (d) => ({ ...d, items: { ...d.items, [list]: next } }));
	}

	/** "Value", then "Value.001", … as Blender names items. */
	protected uniqueItemName(items: Item[], base: string, except?: string): string {
		const taken = new Set(items.filter((i) => i.id !== except).map((i) => i.name));
		const stem = base.trim().replace(/\.\d{3}$/, '') || 'Item';
		if (!taken.has(stem)) return stem;
		for (let i = 1; ; i++) {
			const name = `${stem}.${String(i).padStart(3, '0')}`;
			if (!taken.has(name)) return name;
		}
	}

	addItem(nodeId: string, list: string, type?: string, name?: string): Item | null {
		const desc = this.listDescriptor(nodeId, list);
		if (!desc) return null;
		const items = this.itemsOf(nodeId, list);
		// A list typed by a property takes its value, whatever the link that adds it gives.
		const typed = desc.type_from && this.node(nodeId)?.data.properties[desc.type_from];
		const item: Item = {
			id: uid('it'),
			name: this.uniqueItemName(items, name || desc.item_name),
			type: typed || (type && desc.types.includes(type) ? type : desc.default_type)
		};
		this.setItems(nodeId, list, [...items, item]);
		return item;
	}

	/** Pick a field of a field list (docs/graph/nodes/item-lists.md#field-lists): an item under the
	    field's id, at the end, its socket taking the field's default until it's set. */
	pickField(nodeId: string, list: string, field: string): void {
		const f = this.listDescriptor(nodeId, list)?.fields?.find((x) => x.id === field);
		const items = this.itemsOf(nodeId, list);
		if (!f || items.some((i) => i.id === field)) return;
		this.setItems(nodeId, list, [...items, { id: f.id, name: f.name, type: f.type ?? 'any' }]);
	}

	/** Rename or retype an item. Names stay unique within the list; a new type drops the
	    old widget value and links that no longer fit. */
	updateItem(nodeId: string, list: string, itemId: string, patch: Partial<Omit<Item, 'id'>>): void {
		const items = this.itemsOf(nodeId, list);
		const old = items.find((i) => i.id === itemId);
		if (!old) return;
		const next = { ...old, ...patch };
		if (patch.name !== undefined) next.name = this.uniqueItemName(items, patch.name, itemId);
		this.setItems(nodeId, list, items.map((i) => (i.id === itemId ? next : i)));
		if (patch.type !== undefined && patch.type !== old.type) {
			for (const id of this.showing(nodeId, list)) {
				this.updateData(id, (d) => ({ ...d, values: without(d.values, itemId) }));
				this.dropInvalidEdges(id);
			}
		}
	}

	moveItem(nodeId: string, list: string, itemId: string, by: -1 | 1): void {
		const items = [...this.itemsOf(nodeId, list)];
		const i = items.findIndex((it) => it.id === itemId);
		const j = i + by;
		if (i < 0 || j < 0 || j >= items.length) return;
		[items[i], items[j]] = [items[j], items[i]];
		this.setItems(nodeId, list, items);
	}

	removeItem(nodeId: string, list: string, itemId: string): void {
		this.setItems(nodeId, list, this.itemsOf(nodeId, list).filter((i) => i.id !== itemId));
		for (const id of this.showing(nodeId, list)) this.dropItemSockets(id, [itemId]);
		// A menu that had it chosen goes back to its first item.
		const menu = this.listDescriptor(nodeId, list)?.menu;
		if (menu && this.node(nodeId)?.data.values[menu] === itemId) {
			this.updateData(nodeId, (d) => ({ ...d, values: without(d.values, menu) }));
		}
	}

	/** The widget values and links of items that are gone, an output list's links out too. */
	private dropItemSockets(nodeId: string, ids: string[]): void {
		if (!ids.length) return;
		this.updateData(nodeId, (d) => ({ ...d, values: ids.reduce((v, k) => without(v, k), d.values) }));
		const into = new Set(ids.map(inHandle));
		const from = new Set(ids.map(outHandle));
		this.edges = this.edges.filter(
			(e) => !(e.target === nodeId && into.has(e.targetHandle ?? '')) && !(e.source === nodeId && from.has(e.sourceHandle ?? ''))
		);
	}

	/** Item lists that follow a text input (`follows`), kept as its text changes, in the same
	    undo step: an item for each of its `{placeholder}`s (Format String's Format, b753) or each
	    of the variables of the prompt it names (`reads: 'prompt'`, Fill Prompt's, 79e3), in
	    order. Items are matched by name, so links and values stay with their names wherever they
	    move. A name that changed in place keeps its item, so its link, by pairing the items whose
	    names are gone with the new names in order; the rest go. A prompt's variable gives its
	    item its type, and its default as the value. Text that can't be read yet (a `{` being
	    typed, a prompt not in the library) leaves them as they are, as does a linked input, whose
	    text isn't known here. */
	protected followText(nodeId: string, input: string, text: string): void {
		const n = this.node(nodeId);
		const lists = n ? nodeDef(n.data.type)?.items.filter((l) => l.follows === input) : undefined;
		if (!lists?.length || this.linksInto(nodeId, inHandle(input)).length) return;
		for (const list of lists) {
			const wanted: Followed[] | null | undefined =
				list.reads === 'prompt' ? promptVariables(text) : placeholders(text)?.map((name) => ({ name }));
			if (!wanted) continue;
			const names = wanted.map((w) => w.name);
			const items = this.itemsOf(nodeId, list.id);
			const byName = new Map(items.map((i) => [i.name, i]));
			const spare = items.filter((i) => !names.includes(i.name));
			const values: Record<string, unknown> = {};
			const next = wanted.map((w): Item => {
				const had = byName.get(w.name) ?? spare.shift();
				const type = w.type && list.types.includes(w.type) ? w.type : (had?.type ?? list.default_type);
				const item = { id: had?.id ?? uid('it'), name: w.name, type };
				if ((!had || had.type !== type) && w.default != null) values[item.id] = w.default;
				return item;
			});
			const same = next.length === items.length && next.every((it, i) => it.id === items[i].id && it.name === items[i].name && it.type === items[i].type);
			if (same) continue;
			const retyped = next.filter((it) => items.some((i) => i.id === it.id && i.type !== it.type)).map((it) => it.id);
			this.setItems(nodeId, list.id, next);
			this.dropItemSockets(nodeId, spare.map((i) => i.id));
			this.updateData(nodeId, (d) => ({ ...d, values: { ...retyped.reduce((v, k) => without(v, k), d.values), ...values } }));
			if (retyped.length) this.dropInvalidEdges(nodeId);
		}
	}

	listDescriptor(nodeId: string, list: string): ItemsDescriptor | undefined {
		const n = this.node(nodeId);
		return n ? nodeDef(n.data.type)?.items?.find((l) => l.id === list) : undefined;
	}

	/** The item type a link from an output of type `from` creates: the same type if the list
	    allows it, else the first allowed type it converts to. */
	protected itemTypeFor(desc: ItemsDescriptor, from: string): string | undefined {
		if (desc.types.includes(from)) return from;
		if (from === 'any') return desc.default_type;
		return desc.types.find((t) => canConvert(from, t));
	}

	/** The item type a link into an input of type `to` creates on an output list: the same
	    type if the list allows it, else the first allowed type that converts to it. */
	protected itemTypeTo(desc: ItemsDescriptor, to: string): string | undefined {
		if (desc.types.includes(to)) return to;
		if (to === 'any') return desc.default_type;
		return desc.types.find((t) => canConvert(t, to));
	}
}
