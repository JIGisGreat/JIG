/* What the editor keeps of a node in Svelte Flow's node `data`, and its sockets as drawn: the
   editor's own state beside the engine's descriptors (`types.ts`, which re-exports these). */

import type { InputDescriptor, MenuUsage, PanelDescriptor, TypeDescriptor } from './types.ts';

export interface NodeUI {
	/** Blender Ctrl+H: hide sockets without links. */
	hide_unused?: boolean;
	/** Blender H: collapse to the header. */
	collapsed?: boolean;
	/** Blender Shift+H: show what the node shows of its output (streamed text, Run to Here's
	    outputs, a Preview's value). Unset, a Preview node's shows and the others' are folded
	    (docs/editors/node-editor/nodes-and-links.md#output-previews). */
	preview?: boolean;
	/** Shown in the header instead of the node type's name (Blender's node label). */
	label?: string;
	/** Frames: background colour. Other nodes: header colour, instead of the category's. */
	colour?: string;
	/** Frames: size, kept while the frame is empty (one with nodes fits around them). */
	width?: number;
	height?: number;
	/** Preview nodes: this is the group's viewer, linked by Ctrl+Shift+click
	    (docs/graph/execution/running.md#previews-are-observers). */
	viewer?: boolean;
	/** A zone's Output: the pass whose values the editor shows, its Inspection Index
	    (docs/graph/zones/inspecting-and-editing.md#inspecting-a-pass). */
	inspect?: number;
	/** The panels opened, by id: the rest are folded, as Blender's start
	    (docs/graph/nodes/menus-and-panels.md#panels). */
	panels?: Record<string, boolean>;
}

export interface GraphNodeData extends Record<string, unknown> {
	/** Node type id, e.g. `math.math`. */
	type: string;
	/** Widget values of inputs, by input id. Missing entries fall back to the default. */
	values: Record<string, unknown>;
	/** Property values, by property id. */
	properties: Record<string, string>;
	ui: NodeUI;
	/** Item lists by list id (docs/graph/nodes/item-lists.md). */
	items?: Record<string, Item[]>;
	/** Group instances only: the referenced group definition. */
	group?: string;
	/** A zone's Input only: its Output's id (docs/graph/zones/README.md). */
	pair?: string;
	/** Muted: passes its inputs through instead of running (docs/graph/model.md#node-display). */
	mute?: boolean;
	/** The frame this node sits in. */
	parent?: string;
}

/** One entry of a node's item list. Its socket id is `id`. */
export interface Item {
	id: string;
	name: string;
	type: string;
}

/** A socket as drawn on a node, with its type resolved for the node's current properties. */
export interface ResolvedSocket {
	id: string;
	/** Svelte Flow handle id (`in:<id>` / `out:<id>`). */
	handle: string;
	/** Its name as the node has it: the engine's English, or the name the user gave it. */
	name: string;
	/** Its name as it's drawn: the engine's translated, the user's as it is
	    (docs/architecture/i18n/engine.md#what-isnt-translated). */
	label: string;
	type: TypeDescriptor;
	input?: InputDescriptor;
	/** The empty socket that creates a new socket when linked: on Group Input/Output it
	    adds an interface socket, on a node with an item list it adds an item. */
	virtual?: boolean;
	/** Item sockets and item-list virtual sockets: the list they belong to. */
	itemList?: string;
	/** Shown in the socket's tooltip, translated. */
	description?: string;
	/** An item list's empty socket: its list's hint, dimmed in place of a name. */
	hint?: string;
	/** The menu values that use it, from its `usage_by_menu` (`unusedByMenu`). */
	usage?: MenuUsage;
	/** The node's panel it's drawn in (docs/graph/nodes/menus-and-panels.md#panels). */
	panel?: string;
}

export interface InterfaceSocket {
	id: string;
	name: string;
	type: string;
	default?: unknown;
	/** The socket's tooltip; later what a model reads about a tool's parameters. */
	description?: string;
	/** The interface's panel it's drawn in (docs/graph/groups.md#panels). */
	panel?: string;
	/** An input a model using the workflow as a tool needn't fill, though its default is empty
	    (docs/ai/tools/workflows-as-tools.md). Set only when true. */
	optional?: boolean;
}

export interface GroupInterface {
	inputs: InterfaceSocket[];
	outputs: InterfaceSocket[];
	/** Folds of its sockets on the group's nodes, its toggle a Boolean input in it. */
	panels?: PanelDescriptor[];
}
