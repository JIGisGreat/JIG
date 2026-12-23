/* A task's or an event's links (docs/editors/tasks.md#sidebar): what each is called and where it
   opens, the Tasks editor's sidebar's and the Event editor's. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { chatTitle, showChat } from '#lib/editors/chat/chats.svelte.ts';
import { baseName, openInTextEditor } from '#lib/editors/files/files.svelte.ts';
import { showWorkflow } from '#lib/graph/show-workflow.ts';
import { workflows } from '#lib/graph/workflow.svelte.ts';
import { findTask, type TaskLink } from './tasks.svelte.ts';

/** A workflow link names its workflow by link key (lib:<workflow>:<group>), or by id. */
const workflowOf = (target: string) => (target.startsWith('lib:') ? target.split(':')[1] : target);

export function linkLabel(l: TaskLink): string {
	if (l.label) return l.label;
	if (l.kind === 'task') return findTask(l.target)?.title ?? t('A deleted task');
	if (l.kind === 'workflow') return workflows.saved.find((w) => w.id === workflowOf(l.target))?.name ?? l.target;
	if (l.kind === 'file') return baseName(l.target);
	if (l.kind === 'chat') return chatTitle(l.target);
	return l.target;
}

/** Open what a link names in a suitable editor; a task through `task`, which shows it. */
export function openLink(l: TaskLink, task: (id: string) => void): void {
	if (l.kind === 'workflow') void showWorkflow(workflowOf(l.target));
	else if (l.kind === 'task') task(l.target);
	else if (l.kind === 'file') void openInTextEditor(l.target);
	else if (l.kind === 'chat') void showChat(l.target);
	else if (l.kind === 'url') window.open(l.target, '_blank', 'noopener');
}
