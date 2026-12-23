/* Tool calls waiting for the user's answer (docs/ai/tools/approving.md), shown in
   the chat, Notifications and the queue pop-over: each new one a toast, unless its chat is on
   screen, and finding where one is asked. */

import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { toolLabel } from './tool-label.ts';
import { engine, engineCall, onDataChange } from '#lib/app/engine.svelte.ts';
import { activeWorkspace, layout, shownAreas, type Workspace } from '#lib/app/layout.svelte.ts';
import { openNotifications, systemNotify } from '#lib/app/notifications.svelte.ts';
import { onScreen, showsPlace } from '#lib/app/outcomes.svelte.ts';
import { onPhone } from '#lib/app/phone/phone.svelte.ts';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import { toast } from '#lib/state/toast.svelte.ts';
import { showChat } from './chats.svelte.ts';
import type { Answer, ApprovalInfo } from './types.ts';

export const approvals = $state<{ list: ApprovalInfo[] }>({ list: [] });

// Questions already announced, so each one is a toast once. Those waiting when the editor
// opens aren't: the status bar's badge shows them.
const announced = new Set<string>();
// Questions a toast has offered Review for: once each, when it's asked away from its chat or
// its chat is left while it waits.
const toasted = new Set<string>();
let firstLoad = true;

export async function loadApprovals(): Promise<void> {
	try {
		const res = await fetch('/api/approvals');
		if (!res.ok) return;
		approvals.list = ((await res.json()) as { approvals: ApprovalInfo[] }).approvals;
		for (const a of approvals.list) {
			if (!announced.has(a.id) && !firstLoad) announce(a);
			announced.add(a.id);
		}
		firstLoad = false;
	} catch {
		/* the engine is away */
	}
}

/** A toast for a new question, unless its chat is on screen, where it's asked already. A wall
    display has no Notifications to review it in, or window to go to. */
function announce(a: ApprovalInfo): void {
	systemNotify(asking(a), rpt('It waits for your answer'), onWall() ? undefined : () => void goToApproval(a), true);
	if (a.chat && chatShown(a.chat)) return;
	offerReview(a);
}

function asking(a: ApprovalInfo): string {
	const tool = toolLabel(a.tool);
	return a.source.kind === 'mcp' ? rpt('{client} wants to use {tool} through MCP', { client: a.source.client ?? '', tool })
		: a.agent ? rpt('{agent} wants to use {tool}', { agent: a.agent.name, tool }) : rpt('An agent wants to use {tool}', { tool });
}

function offerReview(a: ApprovalInfo): void {
	if (toasted.has(a.id)) return;
	toasted.add(a.id);
	toast.warning(asking(a), 10000, onWall() ? undefined : { label: t('Review'), onclick: openNotifications });
}

/** A chat an area stopped showing (another chat, another workspace, the area gone): its
    questions still waiting are offered for Review once it's off screen
    (docs/editors/chat/composer.md), as one asked away from it would have been. */
export function leftChat(id: string | null): void {
	if (!id || chatShown(id)) return;
	for (const a of approvals.list) if (a.chat === id) offerReview(a);
}

/** The workflow whose run asks, for a question that isn't in a chat. */
export function approvalWorkflow(a: ApprovalInfo): string | null {
	// An MCP client's call runs a workflow made for it, which isn't saved.
	if (a.chat || a.source.kind === 'mcp') return null;
	return engine.queue.find((r) => r.id === a.run)?.workflow.id ?? null;
}

/** The areas of a workspace that show where a question is asked: its chat, or the workflow
    whose run asks. Read only (no `space()`), so it's safe while rendering. */
const showsApproval = (ws: Workspace, a: ApprovalInfo): boolean => showsPlace(ws, { chat: a.chat, workflow: approvalWorkflow(a) });

/** The chat is on screen: in an area of the workspace in front, or on a phone in the tab shown. */
export function chatShown(id: string): boolean {
	return onScreen({ chat: id });
}

/** The questions a workspace shows the place of, for its tab's mark. */
export function approvalsIn(ws: Workspace): ApprovalInfo[] {
	return approvals.list.filter((a) => showsApproval(ws, a));
}

/** Go to where a question is asked: the workspace showing it if there is one, else this one,
    showing its chat or its workflow there. A phone leaves the desktop's workspaces alone and
    shows it in a tab (docs/editors/window/phone.md), and a wall display only in its own
    area widgets (docs/editors/dashboard/wall-display.md). */
export async function goToApproval(a: ApprovalInfo): Promise<void> {
	if (!onPhone() && !onWall()) {
		const kind = a.chat ? 'chat' : 'node';
		const ws =
			[activeWorkspace(), ...layout.workspaces].find((w) => w && showsApproval(w, a)) ??
			[activeWorkspace(), ...layout.workspaces].find((w) => w && shownAreas(w).some((x) => x.type === kind));
		if (ws) layout.active = ws.id;
	}
	if (a.chat) await showChat(a.chat);
	else {
		const wf = approvalWorkflow(a);
		const { showWorkflow } = await import('#lib/graph/show-workflow.ts');
		if (wf) await showWorkflow(wf);
	}
}

export async function answer(a: ApprovalInfo, how: Answer): Promise<void> {
	approvals.list = approvals.list.filter((x) => x.id !== a.id);
	await engineCall('POST', `/api/approvals/${a.id}`, { answer: how });
	void loadApprovals();
}

onDataChange((c) => {
	if (c.what === 'approvals' || c.what === '*') void loadApprovals();
});

void loadApprovals();
