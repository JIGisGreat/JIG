/* Node registry, fetched from the engine. The engine is the source of truth for node types
   (docs/architecture/overview.md#the-engine-owns-node-types): nothing here knows about specific
   nodes. */

import type {
	MenuEntry,
	NodeDescriptor,
	Place,
	RegistryDescriptor,
	ResolvedSocket,
	TypeDescriptor
} from './types.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';

// How a node's sockets resolve is `sockets.ts`, exported from here too.
export {
	fieldMenu,
	folderInput,
	hasWidget,
	inputValue,
	interfaceInput,
	itemVirtual,
	menuOf,
	notUsedOn,
	resolveSockets,
	shownOptions,
	socketTip,
	unpickedFields,
	unusedByMenu,
	widgetHints
} from './sockets.ts';

export const VIRTUAL = '__virtual__';

/** Stand-in for unknown types, so a stale workflow still draws. */
const UNKNOWN_TYPE: TypeDescriptor = {
	id: 'unknown',
	label: 'Unknown',
	colour: '#ff0000',
	widget: null,
	default: null
};

/** The empty socket on Group Input/Output that creates a new interface socket
    (docs/graph/model.md#special-nodes). */
export const VIRTUAL_TYPE: TypeDescriptor = {
	id: VIRTUAL,
	label: '',
	colour: 'transparent',
	widget: null,
	default: null
};

export const registry = $state<{
	status: 'idle' | 'loading' | 'ready' | 'error';
	error: string | null;
	nodes: NodeDescriptor[];
	types: TypeDescriptor[];
	menu: MenuEntry[];
	places: Record<string, Place>;
	files: string;
	/** The workflow format version documents are saved in (WorkflowDoc's `version`). */
	workflowVersion: number;
}>({ status: 'idle', error: null, nodes: [], types: [], menu: [], places: {}, files: '', workflowVersion: 0 });

let nodeMap = new Map<string, NodeDescriptor>();
let typeMap = new Map<string, TypeDescriptor>();
let conversions = new Set<string>();

export async function loadRegistry(fetcher: typeof fetch = fetch): Promise<void> {
	registry.status = 'loading';
	registry.error = null;
	try {
		take(await read(fetcher));
		registry.status = 'ready';
	} catch (e) {
		registry.status = 'error';
		registry.error = e instanceof Error ? e.message : String(e);
	}
}

async function read(fetcher: typeof fetch): Promise<RegistryDescriptor> {
	const res = await fetcher('/api/nodes');
	if (!res.ok) throw new Error(`engine responded ${res.status}`);
	return res.json();
}

function take(data: RegistryDescriptor): void {
	nodeMap = new Map(data.nodes.map((n) => [n.id, n]));
	typeMap = new Map(data.types.map((t) => [t.id, t]));
	conversions = new Set(data.conversions.map(([a, b]) => `${a}>${b}`));
	registry.nodes = data.nodes;
	registry.types = data.types;
	registry.menu = data.menu;
	registry.places = data.places;
	registry.files = data.files ?? '';
	registry.workflowVersion = data.workflow_version;
}

/** The node types read again where the window is drawn already, its status left as it is: once
    the engine is back from a restart, which may have brought node packs or taken them away. One
    that fails keeps what was read before. */
export async function refreshRegistry(): Promise<void> {
	if (registry.status !== 'ready') return;
	try {
		take(await read(fetch));
	} catch {
		// The engine went away again: the next reconnect asks again.
	}
}

export function nodeDef(id: string): NodeDescriptor | undefined {
	return nodeMap.get(id);
}

/** The node something that isn't a node type is placed as (an agent, a file or a folder), with
    its parts' values in the inputs the engine names, or null when the engine places it as none. */
export function placedAs(kind: string, parts: Record<string, string>): { type: string; values: Record<string, string> } | null {
	const place = registry.places[kind];
	if (!place?.node || !nodeMap.has(place.node)) return null;
	const values: Record<string, string> = {};
	for (const [part, input] of Object.entries(place.inputs ?? {})) values[input] = parts[part] ?? '';
	return { type: place.node, values };
}

/** A Group Input or Group Output kind of node that declares its own sockets: Agent Input and
    Agent Output, which stand for a behaviour's fixed interface rather than the whole of it
    (docs/ai/agents/behaviours.md). The engine says the same (`compiler.fixed_sockets`). */
export function fixedSockets(def: NodeDescriptor | undefined): boolean {
	if (!def) return false;
	return (def.kind === 'group_input' && def.outputs.length > 0) || (def.kind === 'group_output' && def.inputs.length > 0);
}

/** Whether a node type belongs in this group's Add menu and Quick Menu: Agent Input and Agent
    Output only in a behaviour (docs/ai/agents/behaviours.md). */
export function offered(editor: { usage: string }, def: NodeDescriptor): boolean {
	if (fixedSockets(def)) return editor.usage === 'behaviour';
	return true;
}

/** The node types that are a behaviour's input and output. */
export const agentInputType = () => registry.nodes.find((n) => n.kind === 'group_input' && n.outputs.length);
export const agentOutputType = () => registry.nodes.find((n) => n.kind === 'group_output' && n.inputs.length);

/** Interface socket ids that belong to Agent Input and Agent Output: in a behaviour
    they're fixed, and Group Input doesn't show them. */
export function fixedIds(side: 'inputs' | 'outputs'): Set<string> {
	const def = side === 'inputs' ? agentInputType() : agentOutputType();
	return new Set((side === 'inputs' ? def?.outputs : def?.inputs)?.map((s) => s.id) ?? []);
}

/** A node's name as the engine sent it, translated in its type's context (`label_context`): for a
    run's events, which carry the English label and the type's id. */
export function nodeLabel(type: string | undefined, english: string | null | undefined): string | undefined {
	return t.node(english, undefined, type ? nodeDef(type)?.label_context : undefined);
}

/** A socket type's name as it's drawn, translated (docs/architecture/i18n/keys.md#keys). */
export function typeLabel(type: TypeDescriptor): string {
	return type === UNKNOWN_TYPE ? t('Unknown') : t.node(type.label);
}

/** What else the Add menu's search finds a node type by, shown as `label`: its English name too, as
    a tutorial names it, and the engine's search words. */
export function searchWords(def: NodeDescriptor, label: string): string | undefined {
	const english = def.zone ?? def.label;
	return [...(label === english ? [] : [english]), ...(def.search ?? [])].join(' ') || undefined;
}

/** A description the engine sent, as a tooltip or the Node tab shows it: translated, and the
    files folder filled in where it says `{files}` (docs/graph/nodes/input-widgets.md#paths). */
export function described(text: string | null | undefined): string | undefined {
	if (!text) return undefined;
	if (!text.includes('{files}')) return tip.node(text);
	const files = registry.files ? tip('the files folder ({path})', { path: registry.files }) : tip('the files folder');
	return tip.node(text, { files });
}

export function socketType(id: string | null | undefined): TypeDescriptor {
	if (id === VIRTUAL) return VIRTUAL_TYPE;
	return (id && typeMap.get(id)) || UNKNOWN_TYPE;
}

/** Whether a link from an output of type `from` may feed an input of type `to`. */
export function canConvert(from: string, to: string): boolean {
	return from === to || from === 'any' || to === 'any' || conversions.has(`${from}>${to}`);
}

/** How well an input of type `from` passes through to an output of type `to` on a muted
    node: same type 2, convertible 1, through `any` 0, unrelated -1. Mirrors the engine. */
export function internalLinkPriority(from: string, to: string): number {
	if (from === to) return 2;
	if (conversions.has(`${from}>${to}`)) return 1;
	return canConvert(from, to) ? 0 : -1;
}

/** A muted node's internal links (docs/graph/model.md#node-display): for each linked output, the
    input whose value it passes on, chosen as Blender does (best type match, a linked input over an
    unlinked one). The engine makes the same choice when it compiles. */
export function internalLinks(
	inputs: ResolvedSocket[],
	outputs: ResolvedSocket[],
	isLinked: (handle: string) => boolean
): [ResolvedSocket, ResolvedSocket][] {
	const pairs: [ResolvedSocket, ResolvedSocket][] = [];
	for (const out of outputs) {
		if (out.virtual || !isLinked(out.handle)) continue;
		let best: ResolvedSocket | undefined;
		let bestPriority = -1;
		let bestLinked = false;
		for (const inp of inputs) {
			if (inp.virtual) continue;
			const priority = internalLinkPriority(inp.type.id, out.type.id);
			if (priority < 0) continue;
			const linked = isLinked(inp.handle);
			if (priority > bestPriority || (linked && !bestLinked)) {
				best = inp;
				bestPriority = priority;
				bestLinked = linked;
			}
		}
		if (best) pairs.push([best, out]);
	}
	return pairs;
}

export const inHandle = (id: string) => `in:${id}`;
export const outHandle = (id: string) => `out:${id}`;

/** `in:foo` → `foo`. */
export function socketId(handle: string | null | undefined): string {
	return handle ? handle.slice(handle.indexOf(':') + 1) : '';
}
