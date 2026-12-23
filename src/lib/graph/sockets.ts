/* A node's sockets, resolved from its type's descriptor and the node's data: a group instance's
   from its group's interface, item lists' an item each, each input's widget and value, and which
   inputs its menus' values leave unused (docs/graph/nodes/README.md). */

import type {
	GraphNodeData,
	GroupInterface,
	InputDescriptor,
	InterfaceSocket,
	Item,
	ItemsDescriptor,
	NodeDescriptor,
	Option,
	OutputDescriptor,
	WidgetHints,
	ResolvedSocket,
	TypeDescriptor
} from './types.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { MODEL_KINDS, NUMBER_LIMITS } from './types.ts';
import { described, fixedIds, fixedSockets, inHandle, nodeDef, outHandle, socketType, typeLabel, VIRTUAL, VIRTUAL_TYPE } from './registry.svelte.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';

/** A socket the engine declared, its name and description as they're drawn: translated. */
const declared = (s: { name: string; context?: string; description?: string }) => ({ name: s.name, label: t.node(s.name, undefined, s.context), description: described(s.description) });

/** A declared socket named as its menu's value names it (`names_by_menu`), the menu's value as
    set on the node, linked or not (docs/graph/nodes/menus-and-panels.md#names-a-menu-gives). */
function namedByMenu(def: NodeDescriptor, data: GraphNodeData, s: InputDescriptor | OutputDescriptor) {
	const by = s.names_by_menu;
	if (!by) return declared(s);
	const prop = def.properties.find((p) => p.id === by.menu);
	const menu = prop ? undefined : def.inputs.find((i) => i.id === by.menu);
	const value = String(prop ? (data.properties[prop.id] ?? prop.default) : (data.values[by.menu] ?? menu?.default ?? ''));
	return declared({ ...s, name: by.names[value] ?? s.name });
}

/** A menu's options the engine declared, their labels translated. */
export const shownOptions = (options: Option[]): Option[] => options.map((o) => ({ ...o, label: t.node(o.label, undefined, o.context) }));

/** An input the engine declared, its options' labels translated. */
function shownInput(i: InputDescriptor): InputDescriptor {
	return i.options ? { ...i, options: shownOptions(i.options) } : i;
}

/** A node's declared input drawn on its own, beside no node: a model profile's options are the
    Chat and Agent nodes' (docs/ai/models/nodes.md#model-profiles). */
export function declaredInput(i: InputDescriptor): ResolvedSocket {
	return { id: i.id, handle: inHandle(i.id), ...declared(i), type: socketType(i.type), input: shownInput(i) };
}

function interfaceSockets(
	sockets: InterfaceSocket[],
	handle: (id: string) => string
): ResolvedSocket[] {
	return [
		...sockets.map((s) => ({ id: s.id, handle: handle(s.id), name: s.name, label: s.name, type: socketType(s.type), description: s.description, panel: s.panel })),
		{ id: VIRTUAL, handle: handle(VIRTUAL), name: '', label: '', type: VIRTUAL_TYPE, virtual: true }
	];
}

/** A group's interface input as a socket with a widget, as on an instance of the group: the
    interface default is its default. Also used where a workflow's inputs are set outside a graph
    (an automation's inputs, docs/editors/automations.md). */
export function interfaceInput(s: InterfaceSocket, hints: WidgetHints = {}): ResolvedSocket {
	const type = socketType(s.type);
	return {
		id: s.id,
		handle: inHandle(s.id),
		name: s.name,
		label: s.name,
		type,
		description: s.description,
		panel: s.panel,
		input: {
			id: s.id,
			name: s.name,
			type: s.type,
			default: s.default ?? type.default,
			...widgetHints(type, hints)
		}
	};
}

/** Sockets of a group instance: its definition's interface. Inputs carry an input
    descriptor so they get widgets, with the interface default as their default. */
function instanceSockets(
	gi: GroupInterface,
	hints: (socket: string) => WidgetHints
): { inputs: ResolvedSocket[]; outputs: ResolvedSocket[] } {
	return {
		inputs: gi.inputs.map((s) => interfaceInput(s, hints(s.id))),
		outputs: gi.outputs.map((s) => ({
			id: s.id,
			handle: outHandle(s.id),
			name: s.name,
			label: s.name,
			type: socketType(s.type),
			description: s.description,
			panel: s.panel
		}))
	};
}

/** A node's sockets with types resolved against its current property values.
    `iface` is the interface of the group the node sits in; `groupIface` looks up the
    interface of a group definition, and `hints` how its inputs' widgets look (taken from
    what they're linked to inside it), for group instance nodes. */
export function resolveSockets(
	data: GraphNodeData,
	iface: GroupInterface,
	groupIface: (id: string) => GroupInterface | undefined = () => undefined,
	hints: (group: string, socket: string) => WidgetHints = () => ({})
): { inputs: ResolvedSocket[]; outputs: ResolvedSocket[] } {
	const def = nodeDef(data.type);
	if (!def) return { inputs: [], outputs: [] };
	if (def.kind === 'group') {
		const gid = data.group;
		const gi = gid ? groupIface(gid) : undefined;
		return gi ? instanceSockets(gi, (s) => hints(gid!, s)) : { inputs: [], outputs: [] };
	}

	const typeOf = (s: { type: string | null; type_from?: string }) => {
		if (!s.type_from) return socketType(s.type);
		const prop = def.properties.find((p) => p.id === s.type_from);
		return socketType(data.properties[s.type_from] ?? prop?.default);
	};

	// Agent Input and Agent Output have their own sockets, which are the behaviour's
	// fixed interface; the Group Input and Group Output beside them have the rest.
	const fixed = fixedSockets(def);
	const inputs: ResolvedSocket[] =
		def.kind === 'group_output' && !fixed
			? interfaceSockets(ownSockets(iface, 'outputs'), inHandle)
			: fixed
				? def.inputs.map((i) => ({ id: i.id, handle: inHandle(i.id), ...declared(i), type: socketType(i.type) }))
				: def.inputs.map((i) => ({
					id: i.id,
					handle: inHandle(i.id),
					...namedByMenu(def, data, i),
					type: typeOf(i),
					input: offeredByMenu(def, kindByMenu(def, menuOf(def, shownInput(i), data.items), data), data),
					usage: i.usage_by_menu,
					panel: i.panel
				}));
	const listed: ResolvedSocket[] = [];
	for (const list of def.items ?? []) {
		const type = list.type_from ? typeOf({ type: null, type_from: list.type_from }) : undefined;
		const its = data.items?.[list.id] ?? [];
		(list.output ? listed : inputs).push(...itemSockets(list, its, type));
		if (list.carries || list.gathers) listed.push(...zoneOutputs(list, its));
	}

	const outputs: ResolvedSocket[] =
		def.kind === 'group_input' && !fixed
			? interfaceSockets(ownSockets(iface, 'inputs'), outHandle)
			: def.outputs.map((o) => ({
					id: o.id,
					handle: outHandle(o.id),
					...namedByMenu(def, data, o),
					type: typeOf(o),
					usage: o.usage_by_menu
				}));
	outputs.push(...listed);

	return { inputs, outputs };
}

/** An input as its node has it: an enum input that's a menu of the node's items has them as
    its options, saved by id and shown by name, the first by default
    (docs/graph/nodes/item-lists.md#items-as-a-menu). */
export function menuOf(def: NodeDescriptor, input: InputDescriptor, items: Record<string, Item[]> | undefined): InputDescriptor {
	const list = def.items?.find((l) => l.menu === input.id);
	if (!list) return input;
	const its = items?.[list.id] ?? [];
	return { ...input, options: its.map((it) => ({ value: it.id, label: it.name })), default: its[0]?.id ?? '', menu_of: list.id };
}

/** A model input whose kind is a menu's value, with that value as its subtype, so its picker
    offers that kind's models; empty (every kind) for a value that isn't one
    (docs/graph/nodes/menus-and-panels.md#a-model-kind-from-a-menu). */
function kindByMenu(def: NodeDescriptor, input: InputDescriptor, data: GraphNodeData): InputDescriptor {
	const menu = input.subtype_by_menu && def.inputs.find((i) => i.id === input.subtype_by_menu);
	if (!menu) return input;
	const value = String(data.values[menu.id] ?? menu.default ?? '');
	const kind = MODEL_KINDS.find((k) => k === value);
	return { ...input, subtype: kind };
}

/** The options an enum input offers for its menu's value as set on the node
    (docs/graph/nodes/menus-and-panels.md#options-a-menu-offers), every one for a value the mapping
    leaves out. */
export function offeredOptions(input: Pick<InputDescriptor, 'options' | 'options_by_menu'>, menuValue: string): Option[] | undefined {
	const only = input.options_by_menu?.options[menuValue];
	return only ? input.options?.filter((o) => only.includes(o.value)) : input.options;
}

/** A menu's value as set on the node: a property's, or an enum input's. */
export function menuValue(def: NodeDescriptor, menu: string, properties: Record<string, string> | undefined, values: Record<string, unknown> | undefined): string {
	const prop = def.properties.find((p) => p.id === menu);
	if (prop) return properties?.[menu] ?? prop.default;
	return String(values?.[menu] ?? def.inputs.find((i) => i.id === menu)?.default ?? '');
}

/** An enum input with only the options its menu's value offers, its default the first of them
    when its own isn't one, as the node takes a value not offered. */
function offeredByMenu(def: NodeDescriptor, input: InputDescriptor, data: GraphNodeData): InputDescriptor {
	const by = input.options_by_menu;
	if (!by) return input;
	const options = offeredOptions(input, menuValue(def, by.menu, data.properties, data.values));
	if (!options?.length || options === input.options) return input;
	return { ...input, options, default: options.some((o) => o.value === input.default) ? input.default : options[0].value };
}

/** What a Group Input or Group Output shows: that side of the interface, less a behaviour's
    fixed sockets, which are Agent Input's and Agent Output's. */
function ownSockets(iface: GroupInterface, side: 'inputs' | 'outputs'): InterfaceSocket[] {
	const fixed = fixedIds(side);
	return fixed.size ? iface[side].filter((s) => !fixed.has(s.id)) : iface[side];
}

/** The hints that apply to an interface socket of this type. A Menu always gets an options
    list (empty until it's linked to a menu), so its widget can say so. */
export function widgetHints(type: TypeDescriptor, hints: WidgetHints): WidgetHints {
	if (type.widget === 'enum') return { options: shownOptions(hints.options ?? []) };
	if (type.widget === 'number') return Object.fromEntries(NUMBER_LIMITS.filter((l) => hints[l] != null).map((l) => [l, hints[l]]));
	if (type.id === 'model') return hints.subtype ? { subtype: hints.subtype } : {};
	if (type.widget === 'list') return hints.fields?.length ? { fields: hints.fields } : {};
	if (type.id !== 'string') return {};
	return {
		...(hints.suggest ? { suggest: hints.suggest } : {}),
		...(hints.multiline ? { multiline: true } : {}),
		...(hints.subtype ? { subtype: hints.subtype } : {}),
		...(hints.picture ? { picture: hints.picture } : {})
	};
}

/** A zone's items as its outputs, each with its input's id: a carried item of its own type, a
    gathered one the JSON list of each pass's values (docs/graph/zones/README.md). A zone Input's
    paired items are its Output's, given in `data` by the editor (`pairedData`). */
function zoneOutputs(list: ItemsDescriptor, items: Item[]): ResolvedSocket[] {
	return items.map((it) => ({
		id: it.id,
		handle: outHandle(it.id),
		name: it.name,
		label: it.name,
		type: socketType(list.gathers ? (it.type === 'image' ? 'image' : 'json') : it.type),
		itemList: list.id
	}));
}

/** Virtual socket id for an item list: linking onto it adds an item
    (docs/graph/nodes/item-lists.md). */
export const itemVirtual = (list: string) => `${VIRTUAL}:${list}`;

/** An item list's sockets. `typed` is the type every item has when a property sets it. An
    output list's are output sockets, with no widgets (docs/graph/nodes/item-lists.md#output-items).
    */
function itemSockets(list: ItemsDescriptor, items: Item[], typed?: TypeDescriptor): ResolvedSocket[] {
	if (list.output) {
		return [
			...items.map((it): ResolvedSocket => ({ id: it.id, handle: outHandle(it.id), name: it.name, label: it.name, type: typed ?? socketType(it.type), itemList: list.id })),
			{ id: itemVirtual(list.id), handle: outHandle(itemVirtual(list.id)), name: '', label: '', type: VIRTUAL_TYPE, virtual: true, itemList: list.id, hint: t.node(list.hint) }
		];
	}
	// A field list's items are its fields, each with the field's own widget and no empty socket
	// to link onto: what a link would pick isn't known (docs/graph/nodes/item-lists.md#field-lists).
	if (list.fields) {
		const fields = list.fields;
		return items.flatMap((it) => {
			const f = fields.find((x) => x.id === it.id);
			if (!f) return [];
			return [{ id: f.id, handle: inHandle(f.id), ...declared(f), type: socketType(f.type), itemList: list.id, input: shownInput(f), panel: list.panel }];
		});
	}
	const sockets = items.map((it, i): ResolvedSocket => {
		const type = typed ?? socketType(it.type);
		// A numbered list's items are named by their place, however they were saved.
		const name = list.numbered ? String(i) : it.name;
		return {
			id: it.id,
			handle: inHandle(it.id),
			name,
			label: name,
			type,
			itemList: list.id,
			input: { id: it.id, name, type: type.id, default: type.default },
			panel: list.panel
		};
	});
	// A numbered list or a menu's items are added to with Add Item, on the node and in the Node
	// tab: they have no empty socket to link onto, as Blender's Index Switch and Menu Switch
	// have none.
	if (list.numbered || list.menu) return sockets;
	return [
		...sockets,
		{
			id: itemVirtual(list.id),
			handle: inHandle(itemVirtual(list.id)),
			name: '',
			label: '',
			type: VIRTUAL_TYPE,
			virtual: true,
			itemList: list.id,
			hint: t.node(list.hint),
			panel: list.panel
		}
	];
}

/** A field list's fields not picked yet, which its Add menus offer, on the node and in the
    sidebar (docs/graph/nodes/item-lists.md#field-lists). */
export function unpickedFields(data: GraphNodeData, list: ItemsDescriptor): InputDescriptor[] {
	const picked = new Set((data.items?.[list.id] ?? []).map((i) => i.id));
	return (list.fields ?? []).filter((f) => !picked.has(f.id));
}

/** Why a setting the connections in `uses` send goes unused on connection `on`,
    `Anthropic doesn't use Temperature`; null when it's used or `on` isn't known. `setting` is
    its name as it's drawn. */
export function notUsedOn(on: { kind: string; label: string } | undefined, uses: string[] | undefined, setting: string): string | null {
	return on && uses && !uses.includes(on.kind) ? tip("{connection} doesn't use {setting}", { connection: on.label, setting }) : null;
}

/** The Add menu of a field list's + button, its unpicked fields, each calling `pick` with its id.
    With the connection the node's model is `on`, the fields it doesn't send come last, under its
    name, still offered as the model may change
    (docs/graph/nodes/menus-and-panels.md#inputs-a-connection-uses). */
export function fieldMenu(
	data: GraphNodeData,
	list: ItemsDescriptor,
	pick: (field: string) => void,
	on?: { kind: string; label: string }
): MenuButtonItem[] {
	const fields = unpickedFields(data, list);
	const why = (f: InputDescriptor) => notUsedOn(on, f.connections, t.node(f.name, undefined, f.context));
	const item = (f: InputDescriptor): MenuButtonItem => ({ id: f.id, label: t.node(f.name, undefined, f.context), description: described(f.description), onclick: () => pick(f.id) });
	const unused = fields.filter(why).map((f, i) => ({
		...item(f),
		description: tip('{description}\nNot used: {why}', { description: described(f.description) ?? '', why: why(f) }),
		section: i === 0 ? t("{connection} doesn't use", { connection: on?.label }) : undefined,
		section_line: true
	}));
	return [...fields.filter((f) => !why(f)).map(item), ...unused];
}

/** The value an unconnected input currently holds (its widget value, else its default). */
export function inputValue(data: GraphNodeData, socket: ResolvedSocket): unknown {
	if (socket.id in data.values) return shownValue(socket.input, data.values[socket.id]);
	const d = socket.input?.default;
	return d === null || d === undefined ? socket.type.default : d;
}

/** A value as its widget shows it: one its menu doesn't offer is the first it does, as the node
    takes it (docs/graph/nodes/menus-and-panels.md#options-a-menu-offers). */
export function shownValue(input: InputDescriptor | undefined, value: unknown): unknown {
	if (!input?.options_by_menu || !input.options?.length) return value;
	return input.options.some((o) => o.value === value) ? value : input.options[0].value;
}

/** Whether a socket goes unused for its menu's value, as Blender's `usage_by_menu`
    (docs/graph/nodes/menus-and-panels.md#inputs-a-menu-uses), and is hidden. The menu is an enum
    input or a property. Never while the menu is linked, as it could be any value, nor while the
    socket is, so its link stays attached. */
export function unusedByMenu(
	data: GraphNodeData,
	socket: ResolvedSocket,
	inputs: ResolvedSocket[],
	linked: (handle: string) => boolean
): boolean {
	const usage = socket.usage;
	if (!usage || linked(socket.handle)) return false;
	const prop = nodeDef(data.type)?.properties.find((p) => p.id === usage.menu);
	if (prop) return !usage.values.includes(data.properties[prop.id] ?? prop.default);
	const menu = inputs.find((s) => s.id === usage.menu);
	if (!menu || linked(menu.handle)) return false;
	return !usage.values.includes(String(inputValue(data, menu)));
}

/** Whether an input has a widget to show while it's unlinked: a real input (a Group Output's or
    Agent Output's sockets have nowhere to keep a value) whose type has one, neither hidden nor a
    multi-input. */
export function hasWidget(socket: ResolvedSocket): boolean {
	return !!socket.input && !!socket.type.widget && !socket.input.hide_value && !socket.input.multi;
}

/** A socket's tooltip, on its whole row in a node (the socket, its field or its name, as Blender
    shows it over an input's field and an output's name) and over its field in the Node tab. A
    control in the row with its own shows that. */
export function socketTip(s: ResolvedSocket, side: 'in' | 'out'): string {
	if (s.virtual) return side === 'in' ? tip('Link here to add an input') : tip('Link from here to add an output');
	const named = tip('{socket} ({type})', { socket: s.label, type: typeLabel(s.type) });
	return s.description ? `${named}\n${s.description}` : named;
}

/** A file path input's Folder input on the same node (`input.folder`), which a picked file fills too. */
export function folderInput(socket: ResolvedSocket, inputs: ResolvedSocket[]): ResolvedSocket | undefined {
	const folder = socket.input?.folder;
	return folder ? inputs.find((i) => i.id === folder) : undefined;
}
