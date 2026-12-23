/* The engine's terminal sessions (docs/editors/terminal.md), shared by every Terminal area. A
   session is a shell in the engine, or a container's console (a process run in it through
   Docker's API): it keeps running while no area shows it and after a reload, and areas connect
   to either over `/api/terminals/<id>`. */

import { api } from '#lib/graph/workflow.svelte.ts';
import { onDataChange, report } from '#lib/app/engine.svelte.ts';
import { message, type EngineMessage } from '#lib/app/errors.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { layout, shownAreas, space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { opener } from '../files/files.svelte.ts';
import { editorArea } from '#lib/app/open-editor.svelte.ts';

export interface Session {
	id: string;
	name: string;
	/** A shell on the engine's computer, or a console in a container. */
	kind: 'terminal' | 'container';
	/** Where it started: on the engine's computer, or in the container (empty: the image's own). */
	folder: string;
	/** The shell's working folder now (it follows `cd`); a console's is where it started. */
	cwd: string;
	/** The shell's name: bash, zsh…, or a console's program ("shell" for bash or sh). */
	shell: string;
	pid: number | null;
	running: boolean;
	exit_code: number | null;
	created: string;
	/** A console's: its container, the command asked for (empty: a shell), its user, and
	    whether the container stopped under it. */
	container?: { id: string; name: string };
	command?: string;
	user?: string;
	stopped?: boolean;
}

/** The folder a new shell beside `s` starts in: its own, unless it's a container's. */
export const hostFolder = (s: Session | undefined) => (s && s.kind !== 'container' ? s.cwd : '');

/** What an area's terminal view offers its header and menus. */
export interface TerminalControls {
	copy: () => void;
	paste: () => void;
	selectAll: () => void;
	clear: () => void;
	focus: () => void;
	hasSelection: () => boolean;
}

export interface TerminalSpace extends Record<string, unknown> {
	/** The session shown, or null. */
	session: string | null;
}

export const terminals = $state<{
	list: Session[];
	/** False when the engine won't open shells, with `why`. */
	available: boolean;
	why: string | null;
	/** `why` as its message (docs/architecture/i18n/engine.md#the-engines-messages). */
	why_said: EngineMessage | null;
	loaded: boolean;
}>({ list: [], available: true, why: null, why_said: null, loaded: false });

export const terminalSpace = (area: AreaLeaf) => space<TerminalSpace>(area, 'terminal', () => ({ session: null }));

export const findSession = (id: string | null | undefined) => terminals.list.find((s) => s.id === id);

let loading: Promise<void> | null = null;

export function loadTerminals(): Promise<void> {
	loading ??= api<{ terminals: Session[]; available: boolean; why: string | null; why_said: EngineMessage | null }>('/api/terminals')
		.then((r) => {
			terminals.list = r.terminals;
			terminals.available = r.available;
			terminals.why = r.why;
			terminals.why_said = r.why_said;
			terminals.loaded = true;
		})
		.catch((e) => report('error', rpt("Couldn't list terminals: {error}", { error: message(e) })))
		.finally(() => (loading = null));
	return loading;
}

onDataChange((c) => {
	if (c.what === 'terminals' || c.what === '*') void loadTerminals();
});

/** Start a shell, in `folder` or the files folder. */
export async function newSession(folder = '', cols = 80, rows = 24): Promise<Session | null> {
	try {
		const s = await api<Session>('/api/terminals', { method: 'POST', body: JSON.stringify({ folder, cols, rows }) });
		if (!findSession(s.id)) terminals.list = [...terminals.list, s];
		return s;
	} catch (e) {
		report('error', rpt("Couldn't open a terminal: {error}", { error: message(e) }));
		return null;
	}
}

/** A console in a running container: `command` there, or a shell (bash where it has it, else
    sh), as a Terminal session. */
export async function newConsole(container: string, command = '', cols = 80, rows = 24): Promise<Session | null> {
	try {
		const s = await api<Session>(`/api/containers/containers/${encodeURIComponent(container)}/console`, { method: 'POST', body: JSON.stringify({ command, cols, rows }) });
		if (!findSession(s.id)) terminals.list = [...terminals.list, s];
		return s;
	} catch (e) {
		report('error', rpt("Couldn't open a console: {error}", { error: message(e) }));
		return null;
	}
}

/** End a session's shell and forget it. Areas showing it move to a neighbour. */
export async function closeSession(id: string): Promise<void> {
	const at = terminals.list.findIndex((s) => s.id === id);
	try {
		await api(`/api/terminals/${encodeURIComponent(id)}`, { method: 'DELETE' });
	} catch (e) {
		report('error', rpt("Couldn't close the terminal: {error}", { error: message(e) }));
		return;
	}
	terminals.list = terminals.list.filter((s) => s.id !== id);
	const next = terminals.list[Math.min(at, terminals.list.length - 1)] ?? null;
	for (const ws of layout.workspaces) {
		for (const a of shownAreas(ws)) {
			if (!a.spaces.terminal) continue;
			const s = terminalSpace(a);
			if (s.session === id) s.session = next?.id ?? null;
		}
	}
}

/** A session's details changed (its folder, or it ended): keep the shared list current. */
export function updateSession(id: string, patch: Partial<Session>): void {
	const s = findSession(id);
	if (s) Object.assign(s, patch);
}

/** Open a new session in a folder, in a Terminal of this workspace: the one used last, else the
    first, else one opened as Preferences › Interface says. From the File Browser's Open Terminal
    Here. */
export async function openTerminalIn(folder: string): Promise<void> {
	const target = await editorArea('terminal', layout.lastTerminal);
	if (!target) return;
	const s = await newSession(folder);
	if (s) terminalSpace(target).session = s.id;
}

/** Console: a new console in a container, in the Terminal of this workspace used last, as
    `openTerminalIn` opens one. From the Containers editor. The console first, so a Terminal
    opened for it shows it rather than starting a shell of its own. */
export async function openConsoleIn(container: string): Promise<void> {
	const s = await newConsole(container);
	if (!s) return;
	const target = await editorArea('terminal', layout.lastTerminal);
	if (target) terminalSpace(target).session = s.id;
}

opener.terminal = openTerminalIn;
