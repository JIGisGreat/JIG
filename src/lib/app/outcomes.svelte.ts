/* Outcomes seen from anywhere (docs/editors/window/status-bar.md#system-notifications): a run or a
   chat's reply that finished or failed marks the tab of each other workspace showing its workflow
   or its chat, until that workspace is opened; a reply arriving in a chat that isn't on screen gets
   a toast under the tray, which lists it too (`tray/`); and either gets a desktop notification when
   they're on (`systemNotify`). View state only. Runs the user asked for count (from an editor, a
   chat or a task), not automations', which say so as their Notify setting asks, or dashboards' and
   widgets' data. */

import { untrack } from 'svelte';
import { toast } from '#lib/state/toast.svelte.ts';
import { onNotice, onRunEnded, type QueueRun } from './engine.svelte.ts';
import { activeWorkspace, layout, shownAreas, type AreaLeaf, type Workspace } from './layout.svelte.ts';
import { areasOnScreen, onPhone } from './phone/phone.svelte.ts';
import { onWall, wallAreas } from './wall/wall-mode.svelte.ts';
import { systemNotify } from './notifications.svelte.ts';
import { rpt } from '#lib/i18n/i18n.svelte.ts';
import { engineText } from './errors.ts';
import { askedBy, toldAsEnded } from './asked.ts';

/** Where something happens: a chat, or a workflow a node editor shows. */
export interface Place {
	chat?: string | null;
	workflow?: string | null;
}

/** A workspace shows the place in one of its areas. Read only, so it's safe while rendering. */
export function showsPlace(ws: Workspace, p: Place): boolean {
	return showsIn(shownAreas(ws), p);
}

/** The window shows the place now: the workspace in front, or on a phone the tab shown; on a
    wall display, the wall's area widgets. */
export function onScreen(p: Place): boolean {
	return showsIn(onWall() ? wallAreas() : areasOnScreen(), p);
}

function showsIn(areas: AreaLeaf[], p: Place): boolean {
	return areas.some((x) =>
		p.chat
			? x.type === 'chat' && (x.spaces.chat as { chat?: string | null } | undefined)?.chat === p.chat
			: !!p.workflow && x.type === 'node' && (x.spaces.node as { workflow?: string | null } | undefined)?.workflow === p.workflow
	);
}

export interface Outcome {
	run: string;
	workspace: string;
	ok: boolean;
	/** The chat's title or the workflow's name. */
	name: string;
}

export const outcomes = $state<{ list: Outcome[] }>({ list: [] });

/** A run the user asked for (`asked.ts`). */
export const asked = (r: QueueRun) => askedBy(r.source);

function ended(r: QueueRun): void {
	if (!asked(r)) return;
	const ok = r.status === 'succeeded';
	const chat = r.source?.kind === 'chat' ? r.source : null;
	const place: Place = chat ? { chat: chat.id } : { workflow: r.workflow.id };
	const name = chat ? chat.title : r.workflow.name;
	const marked = layout.workspaces
		.filter((ws) => ws.id !== layout.active && showsPlace(ws, place))
		.map((ws) => ({ run: r.id, workspace: ws.id, ok, name }));
	if (marked.length) outcomes.list = [...outcomes.list, ...marked];

	// A wall has nowhere to go to (docs/editors/dashboard/wall-display.md).
	const go = onWall() ? undefined : () => void goTo(place);
	if (chat) {
		const who = chat.agent?.name;
		const said = who
			? (ok ? rpt('{agent} replied in “{name}”', { agent: who, name }) : rpt('{agent}\'s reply in “{name}” failed', { agent: who, name }))
			: (ok ? rpt('The agent replied in “{name}”', { name }) : rpt('The agent\'s reply in “{name}” failed', { name }));
		if (!onScreen(place)) {
			const action = go && { label: rpt('Go to Chat'), onclick: go };
			if (ok) toast.success(said, 8000, action, true);
			else toast.error(said, 10000, action, true);
		}
		systemNotify(said, r.error ? engineText(r.error.message, r.error.said) : '', go);
	} else systemNotify(ok ? rpt('“{name}” finished', { name }) : rpt('“{name}” failed', { name }), r.error ? engineText(r.error.message, r.error.said) : '', r.workflow.id ? go : undefined);
}

/** Show the place: in the workspace showing it if there is one, else this one. A phone leaves
    the desktop's workspaces alone and shows it in a tab, and a wall display only in its own
    area widgets, with no workspace to go to. */
export async function goTo(p: Place): Promise<void> {
	const ws = onPhone() || onWall() ? undefined : [activeWorkspace(), ...layout.workspaces].find((w) => w && showsPlace(w, p));
	if (ws) layout.active = ws.id;
	if (p.chat) {
		const { showChat } = await import('#lib/editors/chat/chats.svelte.ts');
		await showChat(p.chat);
	} else if (p.workflow) {
		const { showWorkflow } = await import('#lib/graph/show-workflow.ts');
		await showWorkflow(p.workflow);
	}
}

onRunEnded(ended);
// What an automation asks to be told, as a toast in the window and a system notification; a
// task's failure is told by its run's end.
onNotice((e) => {
	if (!toldAsEnded(e)) systemNotify(e.message, '');
});

// Opening a workspace sees its outcomes.
$effect.root(() => {
	$effect(() => {
		const id = layout.active;
		untrack(() => {
			if (outcomes.list.some((o) => o.workspace === id)) outcomes.list = outcomes.list.filter((o) => o.workspace !== id);
		});
	});
});
