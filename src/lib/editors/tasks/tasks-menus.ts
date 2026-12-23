/* The Tasks editor's menus and keys: Task (and a task's right-click), List, View, and the area's
   shortcuts, for one TasksView. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { areaMenu } from '#lib/app/area-menu.ts';
import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
import { filtersItem, setView } from '#lib/app/interface.svelte.ts';
import { layout } from '#lib/app/layout.svelte.ts';
import { typing } from '#lib/app/undo.svelte.ts';
import { collectionItems } from '#lib/app/collections.svelte.ts';
import { taskItems } from './task-menu.ts';
import type { TasksView } from './tasks-view.svelte.ts';
import { loadTasks, statusesFor, statusKey, tasks, type Task } from './tasks.svelte.ts';
import { syncList } from './task-lists.svelte.ts';

const task_items = (tv: TasksView, tk: Task | undefined): MenuButtonItem[] =>
	taskItems(tk, {
		remove: (x) => tv.remove(x),
		rename: (x) => tv.rename(x.id),
		addSubtask: (x) => void tv.addSubtask(x),
		indent: (x) => tv.indent(x),
		outdent: (x) => tv.outdent(x),
		icon: (x) => (tv.icon_for = { kind: 'task', id: x.id })
	});

/** What's done to several tasks selected, each one undo step. */
function several_items(tv: TasksView): MenuButtonItem[] {
	const { chosen, roots, above } = tv;
	const lists = new Set(roots.map((tk) => tk.list));
	return [
		{
			id: 'status', label: t('Status'), icon: 'lucide:circle-dot',
			// Their lists' statuses, merged by name when they're in several (docs/editors/tasks.md#statuses).
			children: statusesFor(chosen).map((s) => ({
				id: s.key, label: s.label, icon: s.icon, checked: chosen.every((tk) => statusKey(tk.status_name) === s.key), onclick: () => tv.statusMany(s)
			}))
		},
		{ id: 'indent', label: t('Make Subtasks of Task Above'), icon: 'lucide:indent-increase', keys: t('Tab', null, 'key'), separator: true, disabled: !above, description: above ? tip('Under “{name}”', { name: above.title }) : undefined, onclick: () => tv.indentMany() },
		{
			id: 'move', label: t('Move to List'), icon: 'lucide:folder-input', disabled: tasks.lists.length < 2,
			children: tasks.lists.filter((l) => lists.size > 1 || !lists.has(l.id)).map((l) => ({ id: l.id, label: l.name, onclick: () => tv.moveMany(l.id) }))
		},
		...collectionItems(chosen.map((tk) => `task:${tk.id}`), []),
		{ id: 'delete', label: t(['Delete {n} Task', 'Delete {n} Tasks'], { n: chosen.length }), icon: 'lucide:trash-2', keys: t('X', null, 'key'), separator: true, description: tip('With their subtasks'), onclick: () => tv.removeMany() }
	];
}

export const taskMenu = (tv: TasksView): MenuButtonItem[] => [
	{ id: 'new', label: t('New Task'), icon: 'lucide:plus', onclick: () => void tv.newTask() },
	...(tv.pk.many ? several_items(tv) : task_items(tv, tv.selected)).map((i, n) => (n === 0 ? { ...i, separator: true } : i))
];

export function listMenu(tv: TasksView): MenuButtonItem[] {
	const { space, current } = tv;
	return [
		{ id: 'new', label: t('New List'), icon: 'lucide:plus', onclick: () => { space.lists = true; void tv.lists?.add(); } },
		{ id: 'rename', label: t('Rename List'), icon: 'lucide:pencil', disabled: !current || !!current.chat, description: current?.chat ? tip('Named after its chat: rename the chat') : undefined, onclick: () => { space.lists = true; if (current) void tv.lists?.rename(current.id); } },
		{ id: 'icon', label: t('Icon…'), icon: 'lucide:smile-plus', disabled: !current, onclick: () => current && (tv.icon_for = { kind: 'list', id: current.id }) },
		{ id: 'statuses', label: t('Edit Statuses…'), icon: 'lucide:list-todo', disabled: !current, onclick: () => current && (tv.statuses_for = current.id) },
		...(current?.account ? [{ id: 'sync', label: t('Sync Now'), icon: 'lucide:refresh-cw', separator: true, description: tip('Send its changes to {account}’s server and take the server’s', { account: current.account_name ?? '' }), onclick: () => void syncList(current.id) }] : [])
	];
}

export function viewMenu(tv: TasksView): MenuButtonItem[] {
	const { space, area, display } = tv;
	return [
		{ id: 'lists', label: t('Lists'), keys: t('T', null, 'key'), checked: space.lists, onclick: () => (space.lists = !space.lists) },
		{ id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
		{ id: 'as-list', label: t('As a List'), icon: 'lucide:list', separator: true, checked: display === 'list', onclick: () => setView(area, 'display', 'list') },
		{ id: 'as-board', label: t('As a Board'), icon: 'lucide:columns-3', checked: display === 'board', onclick: () => setView(area, 'display', 'board') },
		filtersItem(area),
		{ id: 'refresh', label: t('Refresh'), icon: 'lucide:refresh-cw', separator: true, onclick: () => void loadTasks() },
		{ id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
	];
}

/** A task's right-click: its own items, or every selected one's while several are. */
export function taskContext(tv: TasksView, tk: Task, e: MouseEvent): void {
	e.preventDefault();
	e.stopPropagation();
	tv.pk.under(tk.id);
	if (tv.pk.many) openContextMenu(e.clientX, e.clientY, several_items(tv), t(['{n} task', '{n} tasks'], { n: tv.chosen.length }));
	else openContextMenu(e.clientX, e.clientY, task_items(tv, tk), tk.title);
}

export function keydown(tv: TasksView, e: KeyboardEvent): void {
	if (layout.hovered !== tv.area.id || typing(e) || e.ctrlKey || e.metaKey) return;
	const { space, selected } = tv;
	const many = tv.pk.many;
	const key = e.key.toLowerCase();
	if (e.altKey) {
		if (key !== 'a') return;
		tv.pk.selectAll(false);
	} else if (key === 'a' && !e.shiftKey) tv.pk.selectAll(true);
	else if (key === 'n' && !e.shiftKey) space.sidebar = !space.sidebar;
	else if (key === 't' && !e.shiftKey) space.lists = !space.lists;
	else if ((key === 'x' || key === 'delete') && many) tv.removeMany();
	else if ((key === 'x' || key === 'delete') && selected) tv.remove(selected);
	else if (key === 'f2' && selected) tv.rename(selected.id);
	else if (key === 'tab' && many && !e.shiftKey && tv.display === 'list') tv.indentMany();
	else if (key === 'tab' && selected && !many && tv.display === 'list') {
		if (e.shiftKey) tv.outdent(selected);
		else tv.indent(selected);
	}
	else if ((key === 'arrowdown' || key === 'arrowup') && tv.order.length) tv.step(key === 'arrowdown' ? 1 : -1);
	else return;
	e.preventDefault();
}
