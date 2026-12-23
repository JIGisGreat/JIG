/* Blender's area options, shown by right-clicking an area header and in each editor's View ›
   Area menu: the header's options first, then split, maximize, full screen and close. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import {
	activeWorkspace, canClose, closeArea, editorSettings, findArea, footerShown, headerShown, inLayout, isHomeArea, isWidgetArea, splitArea, toggleMaximized,
	type AreaLeaf
} from './layout.svelte.ts';
import { regionsFor, regionsForType, type Regions } from './interface.svelte.ts';
import { popup } from './open-editor.svelte.ts';
import { toggleFullScreen } from './full-screen.svelte.ts';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';

/** Show Header, Show Menus and Flip (docs/editors/window/area-header.md#header-options), then the
    toolbar and sidebar's Swap (docs/editors/window/toolbar-and-sidebar.md#overlap-and-sides).
    They're per area and editor type, saved with the layout, and allowed on Home and in the pop-up,
    since they don't change the layout. */
export function headerItems(leaf: AreaLeaf): MenuButtonItem[] {
	const s = leaf.settings?.[leaf.type];
	const shown = headerShown(leaf);
	return [
		{ id: 'header', label: t('Show Header'), checked: shown, onclick: () => (editorSettings(leaf).header_hidden = shown) },
		{
			id: 'menus',
			label: t('Show Menus'),
			checked: !s?.menus_collapsed,
			description: tip('Off: the menus fold into one button'),
			onclick: () => (editorSettings(leaf).menus_collapsed = !s?.menus_collapsed)
		},
		{
			id: 'flip',
			label: s?.header_bottom ? t('Flip to Top') : t('Flip to Bottom'),
			icon: s?.header_bottom ? 'lucide:panel-top' : 'lucide:panel-bottom',
			separator: true,
			onclick: () => (editorSettings(leaf).header_bottom = !s?.header_bottom)
		},
		{
			id: 'swap',
			label: t('Swap Toolbar and Sidebar'),
			icon: 'lucide:arrow-left-right',
			checked: regionsFor(leaf).swapped,
			description: tip('In this area; Preferences › Interface sets it for every editor'),
			onclick: () => swapRegions(leaf)
		}
	];
}

/** View › Footer, in the View menu of an editor that has one
 * (docs/editors/window/area-header.md#footer). */
export function footerItem(leaf: AreaLeaf): MenuButtonItem {
	const shown = footerShown(leaf);
	return { id: 'footer', label: t('Footer'), checked: shown, onclick: () => (editorSettings(leaf).footer_hidden = shown) };
}

/** This area's own Swap Sides, the other way; left unset when that's what Preferences gives. */
function swapRegions(leaf: AreaLeaf): void {
	const s = editorSettings(leaf);
	const swapped = !regionsFor(leaf).swapped;
	const regions: Partial<Regions> = { ...s.regions, swapped };
	if (swapped === regionsForType(leaf.type).swapped) delete regions.swapped;
	if (Object.keys(regions).length) s.regions = regions;
	else delete s.regions;
}

export function areaMenu(id: string): MenuButtonItem[] {
	// The pop-up window's editor and a widget's aren't areas of the layout: only their header's
	// options.
	// A widget on a canvas has neither a header nor splits: its window's bar is its menu.
	if (isWidgetArea(id)) return [];
	const leaf = findArea(id) ?? (popup.area.id === id ? popup.area : undefined);
	const header = leaf ? headerItems(leaf) : [];
	if (!inLayout(id)) return header;
	return [...header, ...layoutItems(id)];
}

/** Split, maximize, full screen and close: what every area of the layout shares. Given no area
    (`id` null) it's the idle list, with items that do nothing, for what only needs their ids, labels
    and icons (the Quick Menu's choices, which are offered whichever areas are drawn). */
export function layoutItems(id: string | null): MenuButtonItem[] {
	const maximized = id !== null && activeWorkspace()?.maximized === id;
	// Home's one area can't change (docs/editors/dashboard/home.md).
	const home = id !== null && isHomeArea(id);
	const act = (run: (id: string) => void) => (id === null ? () => {} : () => run(id));
	return [
		{ id: 'split-v', label: t('Vertical Split'), icon: 'lucide:columns-2', separator: true, disabled: home, onclick: act((a) => splitArea(a, 'row')) },
		{ id: 'split-h', label: t('Horizontal Split'), icon: 'lucide:rows-2', disabled: home, onclick: act((a) => splitArea(a, 'column')) },
		{
			id: 'max',
			label: maximized ? t('Restore Layout') : t('Maximize Area'),
			icon: maximized ? 'lucide:minimize-2' : 'lucide:maximize-2',
			keys: t('Ctrl+Space', null, 'key'),
			separator: true,
			disabled: home,
			onclick: act(toggleMaximized)
		},
		{
			id: 'full',
			label: t('Toggle Full Screen Area'),
			icon: 'lucide:fullscreen',
			keys: t('Ctrl+Alt+Space', null, 'key'),
			onclick: act(toggleFullScreen)
		},
		{ id: 'close', label: t('Close Area'), icon: 'lucide:x', disabled: id !== null && (!canClose(id) || maximized), onclick: act(closeArea) }
	];
}
