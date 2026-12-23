/* `GraphEditor`'s links (../editor.svelte.ts): which links may be made, a new link's sockets and
   items (an interface socket, ./interface.svelte.ts, for a group's empty socket), and
   multi-input sockets' order. */

import { tick } from 'svelte';
import type { Connection, Edge } from '@xyflow/svelte';
import { canConvert, inHandle, inputValue, outHandle, typeLabel } from '../registry.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';
import { type GraphEdge, uid } from '../convert.svelte.ts';
import { dropAt, pillElement, pointer, renumber } from '../multi-input.ts';
import { EditorInterface } from './interface.svelte.ts';

/** Links, which a link to a group's empty socket adds an interface socket for. */
export class EditorLinks extends EditorInterface {
	// ── Links ────────────────────────────────────────────────────────────────

	/** Would linking `from` → `to` close a loop? Walks downstream from `to` with a stack. */
	private createsCycle(from: string, to: string): boolean {
		const stack = [to];
		const seen = new Set<string>();
		while (stack.length) {
			const id = stack.pop()!;
			if (id === from) return true;
			if (seen.has(id)) continue;
			seen.add(id);
			for (const e of this.edges) if (e.source === id) stack.push(e.target);
		}
		return false;
	}

	// Asked of every socket the pointer passes while a link is dragged, so it says only whether;
	// the words are made when they're shown.
	isValidConnection = (c: Connection | Edge): boolean => this.why(c) === null;

	/** Why a link may not be made, said for the status bar when one is let go on a socket, or null
	    when it may (Blender says nothing; JIG says what was wrong). */
	refusal = (c: Connection | Edge): string | null => this.why(c)?.() ?? null;

	private why = (c: Connection | Edge): (() => string) | null => {
		if (c.source === c.target) return () => t("A node can't be linked to itself.");
		const out = this.socket(c.source, c.sourceHandle);
		const inp = this.socket(c.target, c.targetHandle);
		if (!out || !inp || !c.sourceHandle?.startsWith('out:') || !c.targetHandle?.startsWith('in:')) return () => t('A link goes from an output to an input.');
		const nope = () => t("{from} can't be linked to {to}: they're different types and there's no conversion.", { from: typeLabel(out.type), to: typeLabel(inp.type) });
		const untyped = () => t('Link the empty socket to a socket that has a type.');
		if (out.virtual && inp.virtual) return untyped;
		const target = this.node(c.target);
		if (out.itemList && out.virtual) {
			const desc = this.listDescriptor(c.source, out.itemList);
			if (inp.virtual || !desc || !this.itemTypeTo(desc, inp.type.id)) return nope;
		} else if (target && this.kindOf(target) === 'reroute') {
			// A reroute takes any type; links after it that no longer fit go (see beforeConnect).
			if (out.virtual) return untyped;
		} else if (inp.itemList && inp.virtual) {
			const desc = this.listDescriptor(c.target, inp.itemList);
			if (out.virtual || !desc || !this.itemTypeFor(desc, out.type.id)) return nope;
		} else if (!out.virtual && !inp.virtual && !canConvert(out.type.id, inp.type.id)) return nope;
		return this.createsCycle(c.source, c.target) ? () => t('That link would make a loop: a node would depend on itself.') : null;
	};

	/** Runs before Svelte Flow adds a link. Handles virtual sockets and the one-link-per-input rule. */
	beforeConnect = (c: Connection): GraphEdge | null => {
		const out = this.socket(c.source, c.sourceHandle);
		const inp = this.socket(c.target, c.targetHandle);
		if (!out || !inp) return null;
		let { sourceHandle, targetHandle } = c;
		const materialized = inp.virtual || out.virtual;

		if (inp.virtual && inp.itemList) {
			const desc = this.listDescriptor(c.target, inp.itemList);
			const item = desc && this.addItem(c.target, inp.itemList, this.itemTypeFor(desc, out.type.id), out.name);
			if (!item) return null;
			targetHandle = inHandle(item.id);
		} else if (inp.virtual) {
			targetHandle = inHandle(this.addInterfaceSocket('outputs', out.type.id, out.name).id);
		}
		if (out.virtual && out.itemList) {
			const desc = this.listDescriptor(c.source, out.itemList);
			const item = desc && this.addItem(c.source, out.itemList, this.itemTypeTo(desc, inp.type.id), inp.name);
			if (!item) return null;
			sourceHandle = outHandle(item.id);
		} else if (out.virtual) {
			const sock = this.addInterfaceSocket('inputs', inp.type.id, inp.name);
			// The new input starts with the value the socket had, as in Blender.
			const target = this.node(c.target);
			if (target && inp.input) sock.default = $state.snapshot(inputValue(target.data, inp));
			sourceHandle = outHandle(sock.id);
		}

		if (inp.input?.multi && targetHandle && !materialized) {
			this.placeLink({ ...c, sourceHandle, targetHandle });
			return null;
		}

		// An input takes at most one link: the new one replaces the old.
		this.edges = this.edges.filter((e) => !(e.target === c.target && e.targetHandle === targetHandle));
		const edge: GraphEdge = { id: uid('l'), type: 'socket', source: c.source, target: c.target, sourceHandle, targetHandle };
		const target = this.node(c.target);
		if (target && this.kindOf(target) === 'reroute') tick().then(() => this.dropInvalidEdges());
		if (!materialized) return edge;

		// The new interface socket's handle doesn't exist until the node re-renders and
		// Svelte Flow measures it, so add the link a frame later.
		tick().then(() => requestAnimationFrame(() => (this.edges = [...this.edges, edge])));
		return null;
	};

	/** Add a link as if the user drew it (same rules as `beforeConnect`). */
	connect(c: Connection): void {
		const edge = this.beforeConnect(c);
		if (edge) this.edges = [...this.edges, edge];
	}

	removeEdges(ids: Iterable<string>): void {
		const drop = new Set(ids);
		if (!drop.size) return;
		const gone = this.edges.filter((e) => drop.has(e.id));
		// The links below a removed one in a multi-input socket move up.
		this.edges = renumber(
			this.edges.filter((e) => !drop.has(e.id)),
			gone.filter((e) => e.targetHandle && this.isMulti(e.target, e.targetHandle)).map((e) => [e.target, e.targetHandle!])
		);
	}

	/** Add a link to a multi-input socket where it was dropped: in the gap between links nearest
	    the pointer (`multi-input.ts`). Svelte Flow would refuse a second link from the same output,
	    so the link is added here rather than returned to it. */
	private placeLink(c: Connection): void {
		const handle = c.targetHandle!;
		const slots = this.linksInto(c.target, handle);
		const el = pillElement(c.target, handle, pointer.x, pointer.y);
		const at = el ? dropAt(el.getBoundingClientRect(), slots.length, pointer.x, pointer.y).insert : slots.length;
		const list = [...slots];
		const edge: GraphEdge = {
			id: uid('l'),
			type: 'socket',
			source: c.source,
			target: c.target,
			sourceHandle: c.sourceHandle,
			targetHandle: handle
		};
		list.splice(at, 0, edge);
		const place = new Map(list.map((e, k) => [e.id, k]));
		const others = this.edges.filter((e) => !(e.target === c.target && e.targetHandle === handle));
		this.edges = [...others, ...list.map((e) => ({ ...e, data: { ...e.data, order: place.get(e.id) } }))];
	}

	/** Move a link of a multi-input socket up (-1) or down (+1) in its order. */
	moveLink(edgeId: string, by: number): void {
		const edge = this.edges.find((e) => e.id === edgeId);
		if (this.readonly || !edge?.targetHandle) return;
		const list = this.linksInto(edge.target, edge.targetHandle);
		const from = list.indexOf(edge);
		const to = from + by;
		if (from < 0 || to < 0 || to >= list.length) return;
		list.splice(to, 0, ...list.splice(from, 1));
		const place = new Map(list.map((e, k) => [e.id, k]));
		this.edges = this.edges.map((e) => (place.has(e.id) ? { ...e, data: { ...e.data, order: place.get(e.id) } } : e));
	}
}
