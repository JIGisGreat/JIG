/* A canvas's header menus (docs/editors/window/canvases.md#the-canvass-header): View, Select and
   Add, as the Node Editor's, offered by right-clicking the header and in the command palette too;
   View has Save Workspace… and Update Saved Workspace (./saved-workspaces.svelte.ts). */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { HeaderMenu } from '../context-menu.svelte.ts';
import type { AreaLeaf, Canvas, Workspace } from '../layout.svelte.ts';
import { areaMenu } from '../area-menu.ts';
import { setView, viewFor } from '../interface.svelte.ts';
import { canvasSpace } from './canvas.svelte.ts';
import { savedWorkspaceItems } from '../saved-workspaces.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

export interface CanvasHeader {
	area: AreaLeaf;
	canvas: Canvas;
	/** The Add menu, placing what it adds in the middle of the view. */
	add: () => MenuButtonItem[];
	select: (how: 'all' | 'none' | 'invert') => void;
	fit: () => void;
	actual: () => void;
	zoomIn: () => void;
	zoomOut: () => void;
	/** View › Go to Frame's items (./frames.svelte.ts). */
	frames: () => MenuButtonItem[];
	/** A window is maximized over the plane: what acts on the plane would act out of sight. */
	hidden: boolean;
	/** The canvas's workspace, for Save Workspace… and Update Saved Workspace. */
	ws: Workspace;
}

export function canvasMenus(o: CanvasHeader): HeaderMenu[] {
	const toggle = (region: 'toolbar' | 'sidebar') => {
		const space = canvasSpace(o.area);
		space[region] = !space[region];
	};
	const empty = () => !o.canvas.windows.length && !o.canvas.notes?.length;
	const view = (): MenuButtonItem[] => [
		{ id: 'toolbar', label: t('Toolbar'), keys: t('T', null, 'key'), checked: canvasSpace(o.area).toolbar, onclick: () => toggle('toolbar') },
		{ id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: canvasSpace(o.area).sidebar, onclick: () => toggle('sidebar') },
		{ id: 'grid', label: t('Grid'), separator: true, checked: !!viewFor(o.area).grid, onclick: () => setView(o.area, 'grid', !viewFor(o.area).grid) },
		{ id: 'minimap', label: t('Minimap'), checked: !!viewFor(o.area).minimap, onclick: () => setView(o.area, 'minimap', !viewFor(o.area).minimap) },
		{ id: 'in', label: t('Zoom In'), icon: 'lucide:zoom-in', separator: true, onclick: o.zoomIn, disabled: o.hidden },
		{ id: 'out', label: t('Zoom Out'), icon: 'lucide:zoom-out', onclick: o.zoomOut, disabled: o.hidden },
		{ id: 'fit', label: t('Zoom to Fit'), icon: 'lucide:scan', keys: t('Shift+1', null, 'key'), onclick: o.fit, disabled: o.hidden },
		{ id: 'actual', label: t('Zoom to 100%'), icon: 'lucide:square', keys: t('Shift+0', null, 'key'), onclick: o.actual, disabled: o.hidden },
		{ id: 'frames', label: t('Go to Frame'), icon: 'lucide:frame', disabled: o.hidden || !o.canvas.notes?.some((n) => n.kind === 'frame'), children: o.frames() },
		...savedWorkspaceItems(o.ws, true),
		{ id: 'area', label: t('Header'), separator: true, children: areaMenu(o.area.id) }
	];
	const select = () => selectItems(o.select);
	return [
		{ id: 'view', label: t('View'), items: view },
		{ id: 'select', label: t('Select'), items: select, disabled: o.hidden || empty() },
		{ id: 'add', label: t('Add'), items: o.add, searchable: true, disabled: o.hidden }
	];
}

/** Select: the header's menu, and a submenu of the empty plane's right-click. */
export const selectItems = (select: CanvasHeader['select']): MenuButtonItem[] => [
	{ id: 'all', label: t('All'), keys: t('A', null, 'key'), onclick: () => select('all') },
	{ id: 'none', label: t('None'), keys: t('Alt+A', null, 'key'), onclick: () => select('none') },
	{ id: 'invert', label: t('Invert'), keys: t('Ctrl+I', null, 'key'), onclick: () => select('invert') }
];
