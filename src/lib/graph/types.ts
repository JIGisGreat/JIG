/* Shapes served by the engine at GET /api/nodes. Mirrors engine/jig/registry/descriptors.py. */

import type { EngineList, EngineMessage } from '#lib/app/errors.ts';
import type { ListItemField } from './list-items.ts';

/** `tools` and `skills` are pickers of what an agent can use (docs/ai/tools/choosing-tools.md). */
/** `vector` is a field per number, as many as the type's default has (docs/nodes/math.md#vectors). */
/** `model` is the model picker (docs/ai/models/connections.md#the-model-value). */
/** `list` adds, removes and moves a List's items (docs/graph/model.md#sockets-and-types). */
export type WidgetKind = 'number' | 'toggle' | 'text' | 'enum' | 'colour' | 'vector' | 'curve' | 'tools' | 'skills' | 'model' | 'marks' | 'list';

/** What a model is for: what a model input's picker offers. */
export const MODEL_KINDS = ['chat', 'embedding', 'vision', 'image'] as const;
export type ModelKind = (typeof MODEL_KINDS)[number];
/** What Default Models keeps: the model kinds' defaults, speech, the Whisper file dictation
    hears with (docs/editors/window/status-bar.md#dictation), and voice, the Phonon file replies are
    read aloud by (docs/editors/chat/composer.md#reading-aloud). */
export type DefaultKind = ModelKind | 'speech' | 'voice' | 'text_encoder' | 'vae';

export interface TypeDescriptor {
	id: string;
	label: string;
	colour: string;
	widget: WidgetKind | null;
	default: unknown;
}

export interface Option {
	value: string;
	label: string;
	/** Its label's context for translation, given one (docs/architecture/i18n/keys.md#keys). */
	context?: string;
}

export interface PropertyDescriptor {
	id: string;
	name: string;
	context?: string;
	description?: string;
	options: Option[];
	default: string;
}

interface SocketBase {
	id: string;
	name: string;
	context?: string; // its name's, as an option's
	description?: string;
	/** Fixed type id, or null when the type comes from a property (`type_from`). */
	type: string | null;
	type_from?: string;
}

export interface InputDescriptor extends SocketBase {
	default: unknown;
	min?: number;
	max?: number;
	soft_min?: number;
	soft_max?: number;
	step?: number;
	options?: Option[];
	multiline?: boolean;
	hide_value?: boolean;
	/** A hint shown in the empty text widget, not a value (Load File's `notes.txt`). */
	placeholder?: string;
	/** Suggestion source id (docs/graph/nodes/input-widgets.md#suggested-values): the text widget
	    offers values from it. */
	suggest?: string;
	/** Another input of the node whose value the source is given while it isn't linked: the
	    Profile menu's Model, so it offers the profiles for that model. */
	suggest_by?: string;
	/** An image loader's folder whose default an empty value loads, shown as a model field's
	    default is (docs/ai/models/connections.md#the-model-value). */
	uses_default?: string;
	/** A path, as Blender's `FILE_PATH` and `DIR_PATH` string subtypes: the widget has a button
	    that picks one in the file dialog (docs/graph/nodes/input-widgets.md#paths). A `date` has a
	    calendar button (docs/graph/nodes/input-widgets.md#dates). A `factor`, `percentage` or `pixel`
	    number is drawn as a slider (docs/graph/nodes/input-widgets.md#factors). A `model`'s is the
	    kind of model its picker offers (docs/ai/models/connections.md#the-model-value). */
	subtype?: 'file_path' | 'dir_path' | 'date' | 'factor' | 'percentage' | 'pixel' | ModelKind | 'rgb';
	/** The `dir_path` input a picked file's folder goes into, this one getting its name. */
	folder?: string;
	/** A `file_path` that takes a picture: its dialog offers the image resources too, and lists
	    the pictures a place shows or any JIG reads (docs/graph/nodes/input-widgets.md#paths). */
	picture?: 'shown' | 'any';
	/** Used only for these values of the node's enum input or property `menu`, as Blender's
	    `usage_by_menu`: hidden for the others
	    (docs/graph/nodes/menus-and-panels.md#inputs-a-menu-uses). */
	usage_by_menu?: MenuUsage;
	/** Named for these values of the node's enum input or property `menu`, its own name for the
	    rest, as Blender renames Separate Colour's sockets
	    (docs/graph/nodes/menus-and-panels.md#names-a-menu-gives). */
	names_by_menu?: MenuNames;
	/** Only some of its options for some values of the node's enum input or property `menu`,
	    every one for the rest, as Blender's Compare offers String only Equal and Not Equal
	    (docs/graph/nodes/menus-and-panels.md#options-a-menu-offers). */
	options_by_menu?: { menu: string; options: Record<string, string[]> };
	/** A model input whose kind is this enum input's value: the editor sets its `subtype` to it
	    (docs/graph/nodes/menus-and-panels.md#a-model-kind-from-a-menu). */
	subtype_by_menu?: string;
	/** The kinds of connection that send it, a model call's setting: dimmed while the node's
	    model is another's (docs/graph/nodes/menus-and-panels.md#inputs-a-connection-uses). */
	connections?: string[];
	/** Takes any number of links, in order, and has no widget
	    (docs/graph/nodes/special-sockets.md#multi-input-sockets). */
	multi?: boolean;
	/** Set by the editor on a menu of the node's items: the item list it's of
	    (docs/graph/nodes/item-lists.md#items-as-a-menu). */
	menu_of?: string;
	/** Takes a field as well as one value (docs/graph/fields.md#where-a-field-goes). */
	field?: boolean;
	/** The geometry input its field is worked out on, so it never makes the node's outputs
	    fields: Sample Index's Value (docs/graph/fields.md#sampling). */
	field_on?: string;
	/** The id of the node's panel it's drawn in (docs/graph/nodes/menus-and-panels.md#panels). */
	panel?: string;
	/** A List's items' fields, a layout's List parameter's
	    (docs/editors/layout-editor/interface-and-bindings.md#list-parameters); none, a list of text.
	    */
	fields?: ListItemField[];
}

/** A fold of a node's sockets, as Blender's panels (docs/graph/nodes/menus-and-panels.md#panels):
    its sockets name it in `panel`, and `toggle` is one of its inputs, drawn in its header. A
    group's interface has them too (docs/graph/groups.md#panels). */
export interface PanelDescriptor {
	id: string;
	name: string;
	description?: string;
	toggle?: string;
}

/** How an interface input's widget looks, taken from the inputs it's linked to inside the group
    (docs/graph/model.md#special-nodes): a menu's options, a suggestion source, multi-line text,
    a path, a number's limits. */
export type WidgetHints = Pick<InputDescriptor, 'options' | 'suggest' | 'multiline' | 'subtype' | 'picture' | 'connections' | 'fields' | NumberLimit>;

/** A number input's limits, which an interface input linked to it takes as hints. */
export const NUMBER_LIMITS = ['min', 'max', 'soft_min', 'soft_max', 'step'] as const;
export type NumberLimit = (typeof NUMBER_LIMITS)[number];

/** A user-edited list of input sockets (docs/graph/nodes/item-lists.md), or of output sockets
    (`output`, docs/graph/nodes/item-lists.md#output-items). */
export interface ItemsDescriptor {
	id: string;
	name: string;
	description?: string;
	types: string[];
	default_type: string;
	/** Base name for new items ("Value", "Value.001", …). */
	item_name: string;
	/** A text input the items follow, one each: its `{placeholder}`s (Format String's Format), or
	    with `reads: 'prompt'` the variables of the prompt whose key it holds (Fill Prompt's). */
	follows?: string;
	reads?: 'placeholders' | 'prompt';
	/** The fields its items are picked from, each an input with its own widget; an item is one
	    of them, under the field's id (docs/graph/nodes/item-lists.md#field-lists). */
	fields?: InputDescriptor[];
	/** A property every item takes its type from; `types` are its options
	    (docs/graph/nodes/item-lists.md#numbered-items). */
	type_from?: string;
	/** Items named by their place, 0, 1, 2…, added with a button on the node rather than an
	    empty socket, as Blender's Index Switch. */
	numbered?: boolean;
	/** An enum input whose options are the items' names, in order, as Blender's Menu Switch
	    (docs/graph/nodes/item-lists.md#items-as-a-menu). */
	menu?: string;
	/** Dimmed beside the empty socket, saying what linking there adds. */
	hint?: string;
	/** How many items a new node has, or their names. */
	start?: number | string[];
	/** The items are output sockets, after the node's declared outputs, as Blender's Separate
	    Bundle's. */
	output?: boolean;
	/** A zone's items, each an input and an output of the same id (docs/graph/zones/README.md):
	    carried from pass to pass with its type (Repeat's state), or gathered from each pass into a
	    JSON list (For Each's results). */
	carries?: boolean;
	gathers?: boolean;
	/** Kept on the zone's Output, which this zone Input shows: its pair's list of the same id. */
	paired?: boolean;
	/** The node's panel its items and its Add row are drawn in
	 * (docs/graph/nodes/menus-and-panels.md#panels). */
	panel?: string;
}

export interface Suggestion {
	value: string;
	label: string;
	detail?: string;
	/** A heading the suggestion is listed under (Projects, Collections). */
	group?: string;
	/** `label`, `detail` and `group` as their messages, when they're the engine's words
	    (docs/architecture/i18n/engine.md#the-engines-messages). */
	label_said?: EngineMessage;
	detail_said?: EngineMessage | EngineList;
	group_said?: EngineMessage;
	/** `label` and `detail` are the nodes' own text (a node's name, a category), translated as
	    theirs are. */
	node?: boolean;
}

export interface MenuUsage {
	menu: string;
	values: string[];
}

export interface MenuNames {
	menu: string;
	names: Record<string, string>;
}

export interface OutputDescriptor extends SocketBase {
	/** Given only for these values of an enum input or property, as an input's `usage_by_menu`. */
	usage_by_menu?: MenuUsage;
	/** Named by a menu's value, as an input's `names_by_menu`. */
	names_by_menu?: MenuNames;
	/** A field always (`source`), or when the node's field inputs are given one (`dependent`)
	    (docs/graph/fields.md#where-a-field-goes). */
	field?: 'source' | 'dependent';
}

/** `reroute` and `frame` are layout nodes: neither runs (docs/graph/model.md#special-nodes). */
export type NodeKind =
	| 'node'
	| 'group_input'
	| 'group_output'
	| 'group'
	| 'preview'
	| 'reroute'
	| 'frame'
	| 'zone_input'
	| 'zone_output';

export interface NodeDescriptor {
	id: string;
	label: string;
	label_context?: string; // its label's, as a socket's name's
	category: string;
	description: string | null;
	version: number;
	kind: NodeKind;
	properties: PropertyDescriptor[];
	inputs: InputDescriptor[];
	outputs: OutputDescriptor[];
	items: ItemsDescriptor[];
	/** What the node changes outside the run ("Writes a file"), if anything
	    (docs/graph/nodes/writing-nodes.md#shape). */
	side_effects?: string;
	/** Iconify name for the header; unset uses the category's (`icons.ts`). */
	icon?: string;
	/** Usually takes seconds or more (a model call). */
	slow?: boolean;
	/** False when live runs hold it though it has no side effects: it's seen or heard as it
	    runs (Play Sound, Notify; docs/graph/execution/caching-and-live-runs.md#live-runs). */
	live?: boolean;
	/** Other words the Add menu's search finds it by ("exists"). */
	search?: string[];
	/** A zone node's other node type: an Input's Output, an Output's Input
	 * (docs/graph/zones/README.md). */
	pair?: string;
	/** A zone Input's name for the zone ("Repeat Zone"): the Add menu lists it so, placing both. */
	zone?: string;
	/** A zone Output whose state is kept between runs: the sidebar shows and resets it. */
	keeps?: boolean;
	/** Kept so what was made with it runs, but offered nowhere: another node does it now. */
	legacy?: boolean;
	/** Folds of its inputs, in the order drawn (docs/graph/nodes/menus-and-panels.md#panels). */
	panels?: PanelDescriptor[];
}

/** An Add menu entry: a node type id, a submenu, or `null`, a line before what follows
    (`engine/jig/nodes/menu.py`). */
export type MenuEntry = string | { label: string; items: MenuEntry[] } | null;

/** How the Add menu and drops place something that isn't a node type, by kind
    (`PLACES` in `engine/jig/nodes/menu.py`). */
export interface Place {
	/** The menu, by path, that lists one in no catalogue besides Unassigned. */
	menu: string[];
	/** The node it's placed as, and the input each of its parts goes in; with none, a group. */
	node?: string;
	inputs?: Record<string, string>;
}

export interface RegistryDescriptor {
	types: TypeDescriptor[];
	conversions: [string, string][];
	nodes: NodeDescriptor[];
	/** The Add menu's layout, every node in it. */
	menu: MenuEntry[];
	/** By kind: `agent`, `file`, `folder`, and the group assets' `workflow`, `behaviour`, `prompt`. */
	places: Record<string, Place>;
	/** The files folder's path, filled into descriptions where they say `{files}`; empty when the
	    engine has none. */
	files: string;
	/** The workflow format version the editor writes documents in, the engine's latest. */
	workflow_version: number;
}

/* What the editor keeps of a node in Svelte Flow's `data`, and a socket as drawn, are in their own
   module. */
export type * from './node-state.ts';

/* The workflow document (docs/graph/model.md#workflow-document) is in its own module. */
export type * from './document.ts';
