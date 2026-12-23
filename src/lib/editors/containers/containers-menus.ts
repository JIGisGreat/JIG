/* The Containers editor's menus and keys (docs/editors/containers/editor.md#menus-and-keys): Add,
   the selected item's menu (a row's right-click too), View, and the keys, for one ContainersView.
   */

import { showContainerOutput } from '../info/sources.svelte.ts';
import { openConsoleIn, terminals } from '../terminal/terminals.svelte.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
import { setView, viewFor } from '#lib/app/interface.svelte.ts';
import { layout } from '#lib/app/layout.svelte.ts';
import { typing } from '#lib/app/undo.svelte.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import { act, pruneImages, pruneVolumes, removeImage, removeNetwork, removeVolume, type Action } from './container-actions.ts';
import { KIND_ICONS, consoleWhy, kindLabel, kindOne, ownWhy } from './container-words.ts';
import { KINDS, keyOf, type Container, type Image, type Item, type Network, type Volume } from './containers.svelte.ts';
import type { ContainersView } from './containers-view.svelte.ts';

/** What Add makes, in the sidebar or a dialog. */
export function addItems(cv: ContainersView): MenuButtonItem[] {
	const off = !cv.available;
	return [
		{ id: 'container', label: t('Add Container…'), icon: 'lucide:plus', disabled: off, onclick: () => addContainer(cv) },
		{ id: 'pull', label: t('Pull Image…'), icon: 'lucide:download', disabled: off, onclick: () => (cv.dialog = 'pull') },
		{ id: 'network', label: t('New Network…'), icon: 'lucide:network', disabled: off, onclick: () => (cv.dialog = 'network') },
		{ id: 'volume', label: t('New Volume…'), icon: 'lucide:hard-drive', disabled: off, onclick: () => (cv.dialog = 'volume') }
	];
}

export function addContainer(cv: ContainersView): void {
	cv.setKind('containers');
	Object.assign(cv.space, { adding: true, sidebar: true });
}

/** A container's quick actions and the rest of what acts on it; JIG's own refused what would
    stop it, saying why. */
export function containerItems(cv: ContainersView, c: Container | undefined): MenuButtonItem[] {
	const running = c?.state === 'running';
	const paused = c?.state === 'paused';
	const own = !!c?.own;
	const does = (action: Action) => () => c && void act(c.id, action);
	const why = own ? ownWhy() : undefined;
	return [
		{ id: 'start', label: t('Start'), icon: 'lucide:play', disabled: !c || running || paused, onclick: does('start') },
		{ id: 'stop', label: t('Stop'), icon: 'lucide:square', disabled: !running || own, description: why, onclick: does('stop') },
		{ id: 'restart', label: t('Restart'), icon: 'lucide:rotate-cw', disabled: !c || own, description: why, onclick: does('restart') },
		{ id: 'pause', label: t('Pause'), icon: 'lucide:pause', disabled: !running || own, description: why, onclick: does('pause') },
		{ id: 'resume', label: t('Resume'), icon: 'lucide:play', disabled: !paused, onclick: does('resume') },
		{ id: 'kill', label: t('Kill'), icon: 'lucide:zap', disabled: !running || own, description: why ?? tip('Its main process sent SIGKILL'), onclick: does('kill') },
		{ id: 'logs', label: t('Logs'), icon: 'lucide:scroll-text', separator: true, disabled: !c, description: tip('Its output, in an Info editor'), onclick: () => c && void showContainerOutput(c.id, c.name) },
		{ id: 'console', label: t('Console'), icon: 'lucide:square-terminal', disabled: !running || !terminals.available || c?.shell === false, description: consoleWhy(c, terminals) ?? tip('A shell in it, in a Terminal'), onclick: () => c && void openConsoleIn(c.id) },
		{ id: 'run', label: t('Run Command…'), icon: 'lucide:send', disabled: !running, description: running ? tip('A command run to its end, in the sidebar’s Run tab') : tip('It isn’t running: start it first'), onclick: () => c && runIn(cv, c) },
		{ id: 'rename', label: t('Rename'), icon: 'lucide:pencil', separator: true, disabled: !c || own, description: why, onclick: () => c && rename(cv, c) },
		{ id: 'remove', label: t('Remove…'), icon: 'lucide:trash-2', disabled: !c || own, description: why, onclick: () => c && removing(cv, c) }
	];
}

/** The sidebar's Run tab, for `c`. */
function runIn(cv: ContainersView, c: Container): void {
	Object.assign(cv.space, { kind: 'containers', adding: false, sidebar: true, tab: 'run' });
	cv.space.selected = { ...cv.space.selected, containers: c.id };
}

function rename(cv: ContainersView, c: Container): void {
	cv.select(c.id);
	cv.space.sidebar = true;
	cv.renaming = true;
}

export function removing(cv: ContainersView, c: Container): void {
	cv.removing = c;
	cv.dialog = 'remove';
}

/** What acts on an image, a network or a volume, and on the kind. */
export function itemItems(cv: ContainersView, item: Item | undefined): MenuButtonItem[] {
	const kind = cv.space.kind;
	if (kind === 'images') {
		const i = item as Image | undefined;
		return [
			{ id: 'pull', label: t('Pull Again'), icon: 'lucide:download', disabled: !i?.tags.length, description: tip('Its newest, at the same tag'), onclick: () => i && cv.pull(i.tags[0]) },
			{ id: 'remove', label: t('Remove'), icon: 'lucide:trash-2', disabled: !i, description: i?.in_use ? tip('A stopped container uses it: removed anyway') : undefined, onclick: () => i && void removeImage(i.tags[0] ?? i.id, i.in_use) },
			{ id: 'prune', label: t('Prune Images…'), icon: 'lucide:eraser', separator: true, onclick: () => void pruneImages(cv.ask) }
		];
	}
	if (kind === 'networks') {
		const n = item as Network | undefined;
		const fixed = !!n && ['bridge', 'host', 'none'].includes(n.name);
		return [{ id: 'remove', label: t('Remove'), icon: 'lucide:trash-2', disabled: !n || fixed, description: fixed ? tip('Docker’s own network') : undefined, onclick: () => n && void removeNetwork(n.id) }];
	}
	const v = item as Volume | undefined;
	return [
		{ id: 'remove', label: t('Remove…'), icon: 'lucide:trash-2', disabled: !v || v.in_use, description: v?.in_use ? tip('A container uses it') : undefined, onclick: () => v && void removeVolume(v.name, cv.ask) },
		{ id: 'prune', label: t('Prune Volumes…'), icon: 'lucide:eraser', separator: true, description: tip('Anonymous volumes no container uses'), onclick: () => void pruneVolumes(false, cv.ask) },
		{ id: 'prune-all', label: t('Prune Every Unused Volume…'), icon: 'lucide:eraser', description: tip('Named ones too'), onclick: () => void pruneVolumes(true, cv.ask) }
	];
}

const itemsFor = (cv: ContainersView, item: Item | undefined) => (cv.space.kind === 'containers' ? containerItems(cv, item as Container | undefined) : itemItems(cv, item));

export function headerMenus(cv: ContainersView): { id: string; label: string; items: () => MenuButtonItem[] }[] {
	return [
		{ id: 'add', label: t('Add'), items: () => addItems(cv) },
		{ id: 'item', label: kindOne(cv.space.kind), items: () => itemsFor(cv, cv.selected) },
		{
			id: 'view', label: t('View'), items: () => [
				...KINDS.map((k, i) => ({ id: k, label: kindLabel(k), icon: KIND_ICONS[k], keys: String(i + 1), checked: cv.space.kind === k, onclick: () => cv.setKind(k) })),
				{
					id: 'stacks', label: t('Group by Stack'), separator: true, checked: viewFor(cv.area).stacks !== false, disabled: cv.space.kind !== 'containers',
					description: tip('Containers under their Compose project, each stack started or stopped whole'), onclick: () => setView(cv.area, 'stacks', viewFor(cv.area).stacks === false)
				},
				{ id: 'refresh', label: t('Refresh'), icon: 'lucide:refresh-cw', keys: t('R', null, 'key'), onclick: () => void cv.refreshAll() },
				{ id: 'toolbar', label: t('Toolbar'), icon: 'lucide:panel-left', separator: true, keys: t('T', null, 'key'), checked: cv.space.toolbar !== false, onclick: () => (cv.space.toolbar = cv.space.toolbar === false) },
				{ id: 'sidebar', label: t('Sidebar'), icon: 'lucide:panel-right', keys: t('N', null, 'key'), checked: cv.space.sidebar, onclick: () => (cv.space.sidebar = !cv.space.sidebar) }
			]
		}
	];
}

/** A row's right-click: what acts on it, selecting it first. */
export function rowContext(cv: ContainersView, item: Item, e: MouseEvent): void {
	e.preventDefault();
	e.stopPropagation();
	cv.select(keyOf(item));
	const title = 'name' in item ? item.name : ((item as Image).tags[0] ?? (item as Image).short_id);
	openContextMenu(e.clientX, e.clientY, itemsFor(cv, item), title);
}

/** One row up or down from the one selected. */
function step(cv: ContainersView, by: number): void {
	const order = cv.list.rows.map(keyOf);
	const at = order.indexOf(cv.space.selected[cv.space.kind] ?? '');
	const next = order[Math.max(0, Math.min(order.length - 1, at < 0 ? 0 : at + by))];
	if (next) cv.select(next);
}

export function keydown(cv: ContainersView, e: KeyboardEvent, search: () => void): void {
	if (layout.hovered !== cv.area.id || typing(e) || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
	const key = e.key.toLowerCase();
	const at = ['1', '2', '3', '4'].indexOf(key);
	if (at >= 0) cv.setKind(KINDS[at]);
	else if (key === 'n') cv.space.sidebar = !cv.space.sidebar;
	else if (key === 't') cv.space.toolbar = cv.space.toolbar === false;
	else if (key === '/') search();
	else if (key === 'r') void cv.refreshAll();
	else if (key === 'j' || key === 'arrowdown') step(cv, 1);
	else if (key === 'k' || key === 'arrowup') step(cv, -1);
	else if (key === 'c' && cv.available) addContainer(cv);
	else if ((key === 'x' || key === 'delete') && cv.selected) {
		const remove = itemsFor(cv, cv.selected).find((i) => i.id === 'remove');
		if (remove && !remove.disabled) remove.onclick?.();
	} else return;
	e.preventDefault();
}
