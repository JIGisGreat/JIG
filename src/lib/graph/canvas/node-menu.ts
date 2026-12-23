/* The canvas's right-click menus (docs/editors/window/commands.md#context-menus), as Blender's: a
   node's, what acts on the selection with each item's shortcut, and the empty canvas's. */

import { areaContextItems, openContextMenu } from '#lib/app/context-menu.svelte.ts';
import { toast } from '#lib/state/toast.svelte.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { assetItems, groupTarget } from '#lib/editors/assets/asset-target.ts';
import { nodeDef } from '../registry.svelte.ts';
import { addItems, mapLeaves } from '../add-items.ts';
import { enterGroup, makeGroup, makeLocal, makeUnique, ungroup } from '../grouping.ts';
import { askMoveGroup } from '../workflow/move-group.svelte.ts';
import { quickAddItem } from '../quick-add.ts';
import type { Actions } from './actions.ts';
import type { Canvas } from './placing.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';

/** Header colours for Node › Colour, as in Blender's node colour presets, named as they're shown. */
const COLOURS: [() => string, string][] = [
	[() => t('Red'), '#b91c1c'], [() => t('Orange'), '#c2410c'], [() => t('Yellow'), '#a16207'], [() => t('Green'), '#15803d'],
	[() => t('Teal'), '#0f766e'], [() => t('Blue'), '#1d4ed8'], [() => t('Purple'), '#7e22ce'], [() => t('Pink'), '#be185d'], [() => t('Grey'), '#52525b']
];

/** The types a node can become (Shift+S), the one it is checked. */
export function swapItems(c: Canvas, id: string): MenuButtonItem[] {
	const { editor } = c;
	const node = editor.node(id);
	if (!node) return [];
	const own = node.data.group ? `group:${node.data.group}` : node.data.type;
	const swappable = (type: string) => type.startsWith('group:') || ['node', 'group', 'preview'].includes(nodeDef(type)?.kind ?? '');
	return mapLeaves(addItems(editor), (n) => (swappable(n.id) ? { ...n, checked: n.id === own, onclick: () => editor.swapType(id, n.id) } : null));
}

export function nodeMenu(c: Canvas, acts: Actions, id: string): MenuButtonItem[] {
	const { editor, wf, space } = c;
	const node = editor.node(id);
	if (!node) return [];
	const kind = editor.kindOf(node);
	const ro = editor.readonly;
	const group = kind === 'group' && node.data.group ? editor.groups[node.data.group] : undefined;
	// A wall display's node editor runs nothing
	// (docs/editors/dashboard/wall-display.md#editors-on-a-wall).
	const runs = (kind === 'node' || kind === 'group') && !onWall();
	const several = editor.nodes.filter((n) => n.selected).length > 1;
	const items: MenuButtonItem[] = [];
	if (group) {
		items.push({ id: 'enter', label: t('Edit Group'), keys: t('Tab', null, 'key'), icon: 'lucide:log-in', onclick: () => enterGroup(editor, id) });
		if (group.link) items.push({ id: 'local', label: t('Make Local'), icon: 'lucide:copy', disabled: ro, onclick: () => makeLocal(editor, id) });
		else if (editor.userCount(node.data.group!) > 1) items.push({ id: 'unique', label: t('Make Unique'), disabled: ro, onclick: () => makeUnique(editor, id) });
		items.push({ id: 'ungroup', label: t('Ungroup'), keys: t('Ctrl+Alt+G', null, 'key'), disabled: ro, onclick: () => ungroup(editor) });
		if (!group.link) {
			const gid = node.data.group!;
			items.push({ id: 'move', label: t('Move to New Workflow…'), icon: 'lucide:file-output', disabled: ro, onclick: () => void askMoveGroup(wf, gid, group.name, group.asset) });
		}
		// A linked group is an asset of its source, marked there.
		if (!group.link) items.push(...assetItems(groupTarget(editor, node.data.group!), { separator: true }));
	}
	if (runs) {
		items.push(
			{ id: 'run', label: t('Run to Here'), icon: 'lucide:play', separator: items.length > 0, disabled: several, onclick: () => void wf.run.start({ viewer: editor.prefix + id, cache: editor.cacheMode() }) },
			{ id: 'view', label: t('View Output'), keys: t('Ctrl+Shift+Click', null, 'key'), icon: 'lucide:eye', disabled: ro || several, onclick: () => void acts.view(id) }
		);
		// Its result (or, for a group, its nodes') from the cache, so the next run makes a new
		// one: another sample from a model, say (docs/graph/execution/caching-and-live-runs.md#caching).
		const path = editor.prefix + id;
		items.push({
			id: 'uncache',
			label: t('Clear Cached Result'),
			icon: 'lucide:eraser',
			disabled: several,
			onclick: async () => {
				const n = await wf.run.clearCache(path);
				toast.info(n ? rpt(['Forgot its cached result: the next run makes a new one', 'Forgot {n} cached results: the next run makes a new one'], { n }) : rpt('Nothing of it was cached'), 2500);
			}
		});
	}
	const setColour = (colour: string | undefined) => {
		for (const n of editor.nodes.filter((x) => x.selected && x.type !== 'reroute')) editor.setUI(n.id, 'colour', colour);
	};
	items.push(
		{ id: 'rename', label: t('Rename'), keys: t('F2', null, 'key'), icon: 'lucide:pencil', separator: true, disabled: ro || several, onclick: () => (editor.renaming = id) },
		{
			id: 'colour',
			label: t('Colour'),
			icon: 'lucide:palette',
			disabled: ro || kind === 'reroute',
			children: [
				{ id: 'default', label: t('Default'), checked: !node.data.ui.colour, onclick: () => setColour(undefined) },
				...COLOURS.map(([label, colour], i) => ({ id: colour, label: label(), separator: i === 0, checked: node.data.ui.colour === colour, onclick: () => setColour(colour) })),
				{ id: 'custom', label: t('Custom…'), separator: true, onclick: () => { space.sidebar = true; space.tab = 'node'; } }
			]
		},
		...(editor.canSwap(node) && !several ? [{ id: 'swap', label: t('Swap'), keys: t('Shift+S', null, 'key'), icon: 'lucide:replace', disabled: ro, children: swapItems(c, id) }] : []),
		...quickAddItem(node.data.type),
		{ id: 'copy', label: t('Copy'), keys: t('Ctrl+C', null, 'key'), icon: 'lucide:copy', separator: true, onclick: acts.copy },
		{ id: 'paste', label: t('Paste'), keys: t('Ctrl+V', null, 'key'), icon: 'lucide:clipboard-paste', disabled: !editor.canPaste, onclick: () => acts.paste() },
		{ id: 'duplicate', label: t('Duplicate'), keys: t('Shift+D', null, 'key'), disabled: ro, onclick: acts.duplicate },
		{ id: 'grab', label: t('Move'), keys: t('G', null, 'key'), disabled: ro, onclick: acts.startGrab },
		{ id: 'mute', label: node.data.mute ? t('Unmute') : t('Mute'), keys: t('M', null, 'key'), separator: true, disabled: ro || !editor.canMute(node), onclick: () => editor.toggleMute() },
		{ id: 'collapse', label: node.data.ui.collapsed ? t('Expand') : t('Collapse'), keys: t('H', null, 'key'), disabled: ro, onclick: () => editor.toggleUI('collapsed') },
		{ id: 'hide', label: t('Toggle Unused Sockets'), keys: t('Ctrl+H', null, 'key'), disabled: ro, onclick: () => editor.toggleUI('hide_unused') },
		{ id: 'preview', label: t('Toggle Node Preview'), keys: t('Shift+H', null, 'key'), disabled: ro, onclick: () => editor.togglePreview() },
		{ id: 'group', label: t('Make Group'), keys: t('Ctrl+G', null, 'key'), separator: true, disabled: ro, onclick: () => makeGroup(editor) },
		{ id: 'frame', label: t('Join in New Frame'), keys: t('Ctrl+J', null, 'key'), disabled: ro, onclick: () => editor.joinInFrame() },
		{ id: 'unframe', label: t('Remove from Frame'), keys: t('Alt+P', null, 'key'), disabled: ro || !node.data.parent, onclick: () => editor.removeFromFrames() },
		{ id: 'delete', label: t('Delete'), keys: t('X', null, 'key'), icon: 'lucide:trash-2', separator: true, disabled: ro, onclick: acts.deleteSelected },
		{ id: 'dissolve', label: t('Delete with Reconnect'), keys: t('Ctrl+X', null, 'key'), disabled: ro, onclick: () => editor.dissolveSelected() }
	);
	return items;
}

/** Right-click on a node. As in Blender, the menu acts on the selection; a node outside it becomes
    the selection. */
export function nodeContext(c: Canvas, acts: Actions, id: string, event: MouseEvent): void {
	const { editor } = c;
	if (event.ctrlKey || event.metaKey || event.shiftKey) return;
	event.preventDefault();
	if (!editor.node(id)?.selected) {
		editor.nodes = editor.nodes.map((n) => (!!n.selected === (n.id === id) ? n : { ...n, selected: n.id === id }));
	}
	const n = editor.node(id);
	openContextMenu(event.clientX, event.clientY, nodeMenu(c, acts, id), n ? editor.nodeTitle(n.data) : undefined);
}

/** Right-click on the empty canvas: the header's menus, with Add and Paste working where it was
    clicked. */
export function paneContext(c: Canvas, acts: Actions, event: MouseEvent): void {
	const { editor } = c;
	if (event.ctrlKey || event.metaKey || event.shiftKey) return;
	event.preventDefault();
	const at = { x: event.clientX, y: event.clientY };
	const add_here = (): MenuButtonItem[] => mapLeaves(addItems(editor), (n) => ({ ...n, onclick: () => acts.add(n.id, at) }));
	const items = areaContextItems(c.area.id, { add: add_here });
	if (editor.canPaste) items.unshift({ id: 'paste', label: t('Paste'), keys: t('Ctrl+V', null, 'key'), icon: 'lucide:clipboard-paste', onclick: () => acts.paste(at) });
	// The group's annotations, one step (docs/editors/annotations.md#in-the-node-editor).
	if (editor.annotations.length && !editor.readonly) items.push({ id: 'clear-annotations', separator: true, label: t('Delete Annotations'), icon: 'lucide:eraser', onclick: () => (editor.annotations = []) });
	openContextMenu(at.x, at.y, items);
}

/** Right-click on the box around several selected nodes: the last one's menu. */
export function selectionContext(c: Canvas, acts: Actions, event: MouseEvent): void {
	const last = c.editor.nodes.findLast((n) => n.selected);
	if (last) nodeContext(c, acts, last.id, event);
}
