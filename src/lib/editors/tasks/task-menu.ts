/* A task's right-click items, as the Tasks list offers them and the Task editor's browser does
   too (docs/editors/tasks.md): Status, Run, Open, Add Subtask, nesting, Move to List, Rename,
   Icon, Delete. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { collectionItems } from '#lib/app/collections.svelte.ts';
import { showWorkflow } from '#lib/graph/show-workflow.ts';
import { canRun, runTask, setStatus, showTask, siblingBefore, statusesFor, tasks, updateTask, type Task } from './tasks.svelte.ts';

/** The Status menu of a task: its list's statuses. */
export const statusItems = (tk: Task | undefined): MenuButtonItem[] =>
	(tk ? statusesFor([tk]) : []).map((s) => ({ id: s.key, label: s.label, icon: s.icon, checked: tk?.status === s.id, onclick: () => tk && void setStatus(tk, s.id) }));

/** A task's items. What changes the offering editor's view is its own (`on`), and an item is
    left out where it has none: the Task editor's browser shows the task already, renames in the
    header and has no rows to nest. */
export function taskItems(
	tk: Task | undefined,
	on: { remove: (tk: Task) => void; rename?: (tk: Task) => void; addSubtask?: (tk: Task) => void; indent?: (tk: Task) => void; outdent?: (tk: Task) => void; icon?: (tk: Task) => void; show?: boolean }
): MenuButtonItem[] {
	const agent = !tk?.run?.workflow && canRun(tk);
	return [
		{
			id: 'status', label: t('Status'), icon: 'lucide:circle-dot', disabled: !tk,
			children: statusItems(tk)
		},
		{
			id: 'run', label: tk?.target?.name ? t('Run “{name}”', { name: tk.target.name }) : t('Run'), icon: 'lucide:play', disabled: !canRun(tk),
			description: agent ? tip('Send it to its agent; the reply goes to a chat') : tip('Run the workflow that does it'),
			onclick: () => tk && void runTask(tk.id)
		},
		...(on.show === false || onWall() ? [] : [{ id: 'show', label: t('Open in Task Editor'), icon: 'lucide:square-check-big', keys: t('Double-click', null, 'key'), disabled: !tk, description: tip('Its notes, subtasks, chats, runs and history'), onclick: () => tk && void showTask(tk.id) }]),
		...(onWall() ? [] : [{ id: 'open', label: t('Open Workflow'), icon: 'lucide:external-link', disabled: !tk?.target?.workflow, onclick: () => tk?.target?.workflow && void showWorkflow(tk.target.workflow.id) }]),
		...(on.addSubtask ? [{ id: 'subtask', label: t('Add Subtask'), icon: 'lucide:list-plus', separator: true, disabled: !tk, onclick: () => tk && on.addSubtask?.(tk) }] : []),
		...(on.indent ? [{ id: 'indent', label: t('Make Subtask of Task Above'), icon: 'lucide:indent-increase', keys: t('Tab', null, 'key'), disabled: !tk || !siblingBefore(tk), onclick: () => tk && on.indent?.(tk) }] : []),
		...(on.outdent ? [{ id: 'outdent', label: t('Move Out of Parent'), icon: 'lucide:indent-decrease', keys: t('Shift Tab', null, 'key'), disabled: !tk?.parent, onclick: () => tk && on.outdent?.(tk) }] : []),
		{
			id: 'move', label: t('Move to List'), icon: 'lucide:folder-input', separator: !on.addSubtask, disabled: !tk || tasks.lists.length < 2,
			children: tasks.lists.filter((l) => l.id !== tk?.list).map((l) => ({ id: l.id, label: l.name, onclick: () => tk && void updateTask(tk.id, { list: l.id }, t('Move Task')) }))
		},
		...(tk ? collectionItems([`task:${tk.id}`], []) : []),
		...(on.rename ? [{ id: 'rename', label: t('Rename'), icon: 'lucide:pencil', keys: t('F2', null, 'key'), separator: true, disabled: !tk, onclick: () => tk && on.rename?.(tk) }] : []),
		...(on.icon ? [{ id: 'icon', label: t('Icon…'), icon: 'lucide:smile-plus', disabled: !tk, onclick: () => tk && on.icon?.(tk) }] : []),
		{ id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', keys: t('X', null, 'key'), separator: !on.rename, disabled: !tk, description: tip('With its subtasks'), onclick: () => tk && on.remove(tk) }
	];
}
