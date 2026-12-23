/* The Task editor's area state and what it shows (docs/editors/task.md), re-exported by
   ./tasks.svelte.ts. */

import { layout, space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { areasOf, takeArea } from '#lib/app/open-editor.svelte.ts';
import { findTask, type Task } from './tasks.svelte.ts';

/** A Task editor's area state (docs/editors/task.md). */
export interface TaskSpace extends Record<string, unknown> {
	/** Keep `task` here rather than follow the active task (Blender's pin). */
	pinned:  boolean;
	task:    string | null;
	sidebar: boolean;
	/** Its sections that are closed: `notes`, `subtasks`, `work`, `history`. */
	closed:  string[];
}

export const taskSpace = (area: AreaLeaf) => space<TaskSpace>(area, 'task', () => ({ pinned: false, task: null, sidebar: true, closed: [] }));

/** Opens or closes one of a Task editor's sections. */
export function setSection(sp: TaskSpace, name: string, open: boolean): void {
	sp.closed = open ? sp.closed.filter((x) => x !== name) : [...sp.closed, name];
}

/** The task a Task editor shows: its own when pinned, else the active one. */
export function taskShown(area: AreaLeaf): Task | undefined {
	const sp = taskSpace(area);
	return findTask(sp.pinned ? sp.task : layout.activeTask);
}

/** Show a task in a Task editor (double-clicking it): it becomes the active task, which this
    workspace's Task editors show unless they keep another; with none to show it, a pop-up opens,
    since the user was browsing a list (docs/editors/task.md#opening-it). */
export async function showTask(id: string): Promise<void> {
	layout.activeTask = id;
	if (areasOf('task').some((a) => taskShown(a)?.id === id)) return;
	await takeArea('task', 'popup');
}
