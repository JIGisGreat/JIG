/* What an area widget takes and gives on a dashboard (docs/editors/dashboard/apps.md):
   each editor type's descriptor, a few chosen values rather than its whole state. An input is set
   into the area's state for the editor and an output read from it, as the editor itself sets and
   reads them; an action is something a wire can ask it to do. Typed with socket types, addressed
   by id. Their names are in `editors.ts` (`sockets`), so this module has no runes and runs under
   `npm run test:editor`. The engine's twin, `engine/jig/editor_sockets.py`, has each id and type,
   which it checks wires against; its tests keep the two the same. A Dashboard's inputs depend on
   the dashboard it shows (its parameters), so its module gives them (`inputsShown`), as a group
   node's sockets come from its definition. */

import type { EditorType, Space } from './layout.svelte.ts';

export interface EditorInput {
	id: string;
	/** Its socket type. */
	type: string;
	/** Its name, for inputs that depend on what's shown; the rest are named in `editors.ts`. */
	name?: string;
	description?: string;
	default?: unknown;
	/** Set into the editor's state, as the editor itself would. */
	write: (space: Space, value: unknown) => void;
}

export interface EditorOutput {
	id: string;
	type: string;
	/** Read from the editor's state; `null` gives nothing. */
	read: (space: Space) => unknown;
}

export interface EditorSockets {
	inputs:  EditorInput[];
	outputs: EditorOutput[];
	/** What a wire can ask it to do, run by the editor shown (`offerActions`). */
	actions: { id: string }[];
}

const text = (v: unknown): string => (v == null ? '' : String(v));

/** Shows a folder as the File Browser's Go does: what was shown goes on Back, and nothing's selected. */
function goTo(s: Space, value: unknown) {
	const path = text(value).trim();
	if (!path || path === s.path) return;
	if (typeof s.path === 'string') s.back = [...((s.back as string[] | undefined) ?? []), s.path].slice(-50);
	s.forward = [];
	s.path = path;
	s.selected = [];
}

const selectedFile = (s: Space): string | null => (s.selected as string[] | undefined)?.[0] ?? null;

/** Shows a file as Show in File Browser does: its folder gone to, as Go goes, and it selected. */
function showFile(s: Space, value: unknown) {
	const path = text(value).trim();
	if (!path) return;
	const at = Math.max(path.lastIndexOf('/'), path.lastIndexOf('\\'));
	goTo(s, at > 0 ? path.slice(0, at) : path);
	s.selected = [path];
}

// ── Content ──────────────────────────────────────────────────────────────────

/** What an editor that shows content does with a value an input gives it, as its own Open shows
    one, by `<editor type>/<input id>`: given by the editor's module (`opensContent`), whose state
    has runes, so this one has none. */
const openers = new Map<string, (space: Space, value: unknown) => void>();

/** An editor type's module says how it shows what one of its inputs gives it. */
export function opensContent(type: EditorType, input: string, open: (space: Space, value: unknown) => void): void {
	openers.set(`${type}/${input}`, open);
}

/** An input that shows its value in the editor, as its Open would. Nothing shows nothing, but
    for text, where empty is a value too. */
const shows = (type: EditorType, input: string, empty = false) => (s: Space, value: unknown) => {
	if (value === null || value === undefined || (value === '' && !empty)) return;
	openers.get(`${type}/${input}`)?.(s, value);
};

/** Tasks' filter, its search and tag set as the filter's controls set them. */
const filtered = (key: 'query' | 'tag') => (s: Space, value: unknown) => {
	s.filter = { ...(s.filter as object | undefined), [key]: text(value) };
};

export const EDITOR_SOCKETS: Partial<Record<EditorType, EditorSockets>> = {
	files: {
		inputs:  [
			{ id: 'folder', type: 'string', write: goTo },
			{ id: 'show_file', type: 'string', write: showFile }
		],
		outputs: [
			{ id: 'folder', type: 'string', read: (s) => (s.path as string | null) ?? null },
			{ id: 'file', type: 'string', read: selectedFile }
		],
		actions: []
	},
	tasks: {
		inputs: [
			{ id: 'list', type: 'string', write: (s, v) => { if (text(v)) s.list = text(v); } },
			{ id: 'search', type: 'string', write: filtered('query') },
			{ id: 'tag', type: 'string', write: filtered('tag') }
		],
		outputs: [{ id: 'task', type: 'string', read: (s) => (s.selected as string | null) ?? null }],
		actions: []
	},
	chat: {
		inputs: [
			{ id: 'agent', type: 'string', write: (s, v) => { s.agent = text(v) || null; } },
			{ id: 'message', type: 'string', write: (s, v) => { s.draft = text(v); } }
		],
		outputs: [],
		actions: [{ id: 'send' }]
	},
	text: {
		inputs: [
			{ id: 'file', type: 'string', write: shows('text', 'file') },
			{ id: 'text', type: 'string', write: shows('text', 'text', true) }
		],
		outputs: [],
		actions: []
	},
	image: {
		inputs:  [{ id: 'image', type: 'image', write: shows('image', 'image') }],
		outputs: [],
		actions: []
	},
	video: {
		inputs:  [{ id: 'media', type: 'media', write: shows('video', 'media') }],
		outputs: [],
		actions: []
	},
	document: {
		inputs:  [{ id: 'file', type: 'string', write: shows('document', 'file') }],
		outputs: [],
		actions: []
	},
	spreadsheet: {
		inputs:  [{ id: 'file', type: 'string', write: shows('spreadsheet', 'file') }],
		outputs: [],
		actions: []
	},
	view3d: {
		inputs:  [{ id: 'geometry', type: 'geometry', write: shows('view3d', 'geometry') }],
		outputs: [],
		actions: []
	}
};

/** Inputs that depend on what an editor shows, by editor type. */
const shown: Partial<Record<EditorType, (space: Space) => EditorInput[]>> = {};

/** An editor type's module gives the inputs that depend on what it shows. */
export function inputsShown(type: EditorType, inputs: (space: Space) => EditorInput[]): void {
	shown[type] = inputs;
}

/** What an editor of `type` takes, showing what `space` says. */
export function editorInputs(type: EditorType, space: Space | undefined): EditorInput[] {
	const own = EDITOR_SOCKETS[type]?.inputs ?? [];
	const more = shown[type];
	return more ? [...own, ...more(space ?? {})] : own;
}

/** The editor's state for its type in an area's `spaces`, made empty if it has none yet: the
    editor fills in the rest when it's shown (`space()`). */
function spaceIn(spaces: Partial<Record<EditorType, Space>>, type: EditorType): Space {
	return (spaces[type] ??= {});
}

/** Set an input of an area's editor: false if its type has no such input. */
export function setInput(spaces: Partial<Record<EditorType, Space>>, type: EditorType, id: string, value: unknown): boolean {
	const input = editorInputs(type, spaces[type]).find((x) => x.id === id);
	if (!input) return false;
	input.write(spaceIn(spaces, type), value);
	return true;
}

/** An output of an area's editor, or null when it gives nothing (or has no such output). */
export function readOutput(spaces: Partial<Record<EditorType, Space>>, type: EditorType, id: string): unknown {
	const output = EDITOR_SOCKETS[type]?.outputs.find((x) => x.id === id);
	const space = spaces[type];
	return output && space ? output.read(space) : null;
}

// ── Actions ──────────────────────────────────────────────────────────────────

/** What each area's editor offers to do now, by area id. */
const offered = new Map<string, Record<string, () => void>>();

/** An editor offers its actions while it's shown in an area: call from an `$effect`, which the
    returned function ends. */
export function offerActions(area: string, actions: Record<string, () => void>): () => void {
	offered.set(area, actions);
	return () => {
		if (offered.get(area) === actions) offered.delete(area);
	};
}

/** Ask the editor of an area whose id ends with `suffix` to do something, once, though several
    areas show it: false if none is shown or it can't. */
export function runAreaAction(suffix: string, action: string): boolean {
	for (const [id, actions] of offered) {
		if (!id.endsWith(suffix) || !actions[action]) continue;
		actions[action]();
		return true;
	}
	return false;
}
