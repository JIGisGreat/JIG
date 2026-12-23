/* Preferences › Interface (docs/editors/preferences/interface.md): how the window behaves rather
   than how it looks. Saved with the layout, like the appearance settings. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { EDITORS, REGION_BLUR, REGION_OPACITY, type ViewOption, type ViewValues } from './editors.ts';
import { editorSettings, type AreaLeaf, type EditorType } from './layout.svelte.ts';
import { setTranslation, t, tip, translation, type TranslationPrefs } from '#lib/i18n/i18n.svelte.ts';
import { setWebPictures, webPictures, type WebPicturesAsk } from '#lib/components/web-pictures.svelte.ts';
import { asClock, DEFAULT_CLOCK, type ClockPrefs } from './tray/clock.ts';
import { asSounds, DEFAULT_SOUNDS, type SoundPrefs } from './sounds/prefs.ts';
import { motion } from '#lib/components/motion.svelte.ts';
import { readUpQuickMenus, type QuickMenus } from './pies.ts';

/** Where something is shown when the workspace has no editor for it
    (docs/editors/window/editor-types.md#opening-editors): the area used is swapped to that editor,
    it opens in a pop-up window, or the user is asked each time. Blender's Temporary Editors
    setting. */
export type OpenEditors = 'swap' | 'popup' | 'ask';

export interface InterfacePrefs {
	open_editors: OpenEditors;
	/** Preferences › Save & Load (docs/editors/preferences/save-and-load.md): save every document with
	    unsaved changes every so many minutes. */
	autosave: boolean;
	autosave_minutes: number;
	/** What the status bar shows besides the run (docs/editors/window/status-bar.md): Blender's
	    Interface › Status Bar, also its right-click menu. */
	status_hints: boolean;
	status_version: boolean;
	status_voice_note: boolean;
	status_project: boolean;
	/** The system's notifications, through the browser, for a question, a reply or a run's outcome
	    while JIG isn't the window in front (docs/editors/window/status-bar.md#system-notifications).
	    Off until the user turns it on, which asks the browser's permission. */
	system_notifications: boolean;
	/** The tray at the right of the top bar, its clock, and Do Not Disturb, which keeps toasts
	    and desktop notifications back but errors and warnings (docs/editors/window/tray.md). */
	tray: boolean;
	clock: ClockPrefs;
	/** The project selector kept open in the top bar, rather than folded into its icon
	    (docs/library/projects.md#being-in-a-project). */
	project_open: boolean;
	do_not_disturb: boolean;
	/** Preferences › Interface › Sounds (docs/editors/preferences/interface.md#sounds): the pack, the
	    master volume and Mute (also in the tray), and the events' sounds. */
	sounds: SoundPrefs;
	/** How every editor's toolbar and sidebar sit and look, then each kind's own
	    (docs/editors/window/toolbar-and-sidebar.md#overlap-and-sides); an area can set its own in
	    Editor Settings. */
	regions: Regions;
	editor_regions: Partial<Record<EditorType, Partial<Regions>>>;
	/** Each kind's view options (docs/editors/window/toolbar-and-sidebar.md#view-options); an area can
	    set its own in Editor Settings › View. */
	editor_view: Partial<Record<EditorType, ViewValues>>;
	/** Blender's Resolution Scale (Interface › Display): every size the design system gives, the
	    node editor's canvas included, times this. */
	ui_scale: number;
	/** Interface › Display › Reduce Motion: less motion whatever the system says, as when it asks
	    for less (`components/motion.svelte.ts`). */
	reduce_motion: boolean;
	/** The Quick Menu's wedges (`pies.ts`), Global's and each editor type's own, set in
	    Preferences › Interface › Pies (docs/editors/preferences/interface.md#pies) and opened on
	    Alt+Q. */
	quick_menu: QuickMenus;
}

/** Blender's Region Overlap, and its regions' Flip to Left / Flip to Right for both at once. */
export interface Regions {
	/** The toolbar and sidebar are see-through, blurring what's behind them; in an editor that
	    `overlaps` (the node editor's canvas) the body also runs under them. */
	overlap: boolean;
	/** The toolbar on the right and the sidebar on the left. */
	swapped: boolean;
	/** While they overlap, how opaque their background is (%) and how much it blurs what's
	    behind it (px). */
	opacity: number;
	blur: number;
}

export const DEFAULT_REGIONS: Regions = { overlap: false, swapped: false, opacity: REGION_OPACITY.default, blur: REGION_BLUR.default };

/** Overlap, Sides, Opacity and Blur as `ViewFields` shows them. */
export const REGION_OPTIONS: ViewOption[] = [
	{ key: 'overlap', get label() { return t('Overlap'); }, default: false, get tooltip() { return tip('The toolbar and sidebar are see-through, blurring what\'s behind them; in the Node Editor they float over the canvas'); } },
	{ key: 'swapped', get label() { return t('Sides'); }, get switch_label() { return t('Swap Sides'); }, get on() { return t('Swapped'); }, get off() { return t('Toolbar Left'); }, default: false, get tooltip() { return tip('Swapped: the toolbar on the right and the sidebar on the left'); } },
	{ key: 'opacity', get label() { return t('Opacity (%)'); }, ...REGION_OPACITY, slider: true, needs: 'overlap', get tooltip() { return tip('How opaque an overlapping toolbar or sidebar\'s background is'); } },
	{ key: 'blur', get label() { return t('Blur (px)'); }, ...REGION_BLUR, slider: true, needs: 'overlap', get tooltip() { return tip('How much an overlapping toolbar or sidebar blurs what\'s behind it'); } }
];

/** Resolution Scale: Blender's default and range. */
export const UI_SCALE = { default: 1, min: 0.25, max: 4 };

/** Autosave's timer, in minutes: Blender's default, and the range it takes. */
export const AUTOSAVE_MINUTES = { default: 2, min: 1, max: 60 };

export const OPEN_EDITORS: { value: OpenEditors; label: string; description: string }[] = [
	{ value: 'swap', get label() { return t('Swap Area'); }, get description() { return tip('The area you used becomes that editor, with Back to return to what it showed'); } },
	{ value: 'popup', get label() { return t('Pop-up Window'); }, get description() { return tip('The editor opens over the window, and Done closes it'); } },
	{ value: 'ask', get label() { return t('Ask'); }, get description() { return tip('Choose each time'); } }
];

export const DEFAULT_INTERFACE: InterfacePrefs = {
	open_editors: 'swap',
	autosave: false,
	autosave_minutes: AUTOSAVE_MINUTES.default,
	status_hints: true,
	status_version: true,
	status_voice_note: true,
	status_project: true,
	system_notifications: false,
	tray: true,
	clock: { ...DEFAULT_CLOCK },
	project_open: false,
	do_not_disturb: false,
	sounds: { ...DEFAULT_SOUNDS, off: [], interactions_off: [] },
	regions: { ...DEFAULT_REGIONS },
	editor_regions: {},
	editor_view: {},
	ui_scale: UI_SCALE.default,
	reduce_motion: false,
	quick_menu: {}
};

export const interfacePrefs = $state<InterfacePrefs>(structuredClone(DEFAULT_INTERFACE));

/** Pictures from the Web as the layout saves them; the design system's Markdown keeps them
    (`web-pictures.svelte.ts`). */
export interface SavedWebPictures {
	web_pictures: WebPicturesAsk;
	picture_sites: string[];
}

/** What the layout saves under `interface`: these, Translation's language and what it affects
    (docs/architecture/i18n/language.md#the-language), which `i18n.svelte.ts` keeps, and Pictures
    from the Web. */
export type SavedInterface = InterfacePrefs & TranslationPrefs & SavedWebPictures;

export const savedInterface = (): SavedInterface => ({
	...$state.snapshot(interfacePrefs),
	...$state.snapshot(translation),
	web_pictures: webPictures.ask,
	picture_sites: [...webPictures.sites]
});

/** Pictures from the Web's choices (docs/editors/preferences/interface.md), as the agents'
    approvals name theirs. */
export const WEB_PICTURES: { value: WebPicturesAsk; label: string; description: string }[] = [
	{ value: 'ask', get label() { return t('Always Ask'); }, get description() { return tip('Each picture shows when you click it'); } },
	{ value: 'site', get label() { return t('Ask Once per Site'); }, get description() { return tip('Showing a picture shows every picture from its site from then on'); } },
	{ value: 'never', get label() { return t('Never Ask'); }, get description() { return tip('Every picture shows at once, so text a model wrote can send what it read to any site by a picture\'s address'); } }
];

/** Global's default wedges' names (`pies.ts`), by their English. */
const defaultLabels = (): Record<string, string> => ({
	Undo: t('Undo'), Redo: t('Redo'), 'Command Palette…': t('Command Palette…'), 'Maximize Area': t('Maximize Area'),
	'Toggle Full Screen Area': t('Toggle Full Screen Area'), 'Preferences…': t('Preferences…'), Dictate: t('Dictate'), 'Record Voice Note': t('Record Voice Note')
});

/** Take saved settings, keeping defaults for what's missing or unknown. */
export function setInterfacePrefs(saved: Partial<SavedInterface> | null | undefined): void {
	setTranslation(saved);
	setWebPictures(saved);
	const open = saved?.open_editors;
	interfacePrefs.open_editors = OPEN_EDITORS.some((o) => o.value === open) ? open! : DEFAULT_INTERFACE.open_editors;
	interfacePrefs.autosave = saved?.autosave === true;
	const minutes = Number(saved?.autosave_minutes);
	interfacePrefs.autosave_minutes = Number.isFinite(minutes)
		? Math.min(AUTOSAVE_MINUTES.max, Math.max(AUTOSAVE_MINUTES.min, Math.round(minutes)))
		: AUTOSAVE_MINUTES.default;
	interfacePrefs.status_hints = saved?.status_hints !== false;
	interfacePrefs.status_version = saved?.status_version !== false;
	interfacePrefs.status_voice_note = saved?.status_voice_note !== false;
	interfacePrefs.status_project = saved?.status_project !== false;
	interfacePrefs.system_notifications = saved?.system_notifications === true;
	interfacePrefs.tray = saved?.tray !== false;
	interfacePrefs.clock = asClock(saved?.clock);
	interfacePrefs.project_open = saved?.project_open === true;
	interfacePrefs.do_not_disturb = saved?.do_not_disturb === true;
	interfacePrefs.sounds = asSounds(saved?.sounds);
	// Opacity and Blur were once for every editor only, beside the regions.
	const old = saved as { region_opacity?: unknown; region_blur?: unknown } | undefined;
	interfacePrefs.regions = { ...DEFAULT_REGIONS, ...asRegions({ opacity: old?.region_opacity, blur: old?.region_blur }), ...asRegions(saved?.regions) };
	interfacePrefs.editor_regions = Object.fromEntries(
		Object.entries(saved?.editor_regions ?? {}).map(([type, r]) => [type, asRegions(r)]).filter(([, r]) => Object.keys(r).length)
	);
	interfacePrefs.editor_view = Object.fromEntries(
		Object.entries(saved?.editor_view ?? {}).map(([type, v]) => [type, asView(type as EditorType, v)]).filter(([, v]) => Object.keys(v).length)
	);
	interfacePrefs.ui_scale = inRange(saved?.ui_scale, UI_SCALE);
	interfacePrefs.reduce_motion = saved?.reduce_motion === true;
	// Global's defaults for a layout without, and Quick Add's picks of before (`pies`) moved in.
	interfacePrefs.quick_menu = readUpQuickMenus(saved as { quick_menu?: unknown; pies?: unknown } | undefined, (s) => defaultLabels()[s] ?? s);
}

/** Preferences › Interface's Reset All: every setting on it as JIG ships them, but the language
    and what it translates, which would leave the window in another language than the user's. */
export function resetInterface(): void {
	setInterfacePrefs({ ...$state.snapshot(translation) });
}

/** A size the user dragged something to (a toolbar, a sidebar, a table's column) is kept at
    Resolution Scale 1, as Blender keeps its regions' sizes, so it grows with the scale as what's
    in it does: the kept size on screen, and a size on screen as it's kept. */
export const scaledPx = (kept: number): number => kept * interfacePrefs.ui_scale;
export const keptPx = (px: number): number => Math.round(px / interfacePrefs.ui_scale);

const SCALE_STORAGE = 'jig-ui-scale';
const MOTION_STORAGE = 'jig-reduce-motion';

/** Put Reduce Motion where the page follows it, and in this browser's storage, so the window
    doesn't move before the layout loads. Call from an effect. */
export function applyReduceMotion(): void {
	motion.preferred = interfacePrefs.reduce_motion;
	try {
		if (motion.preferred) localStorage.setItem(MOTION_STORAGE, '1');
		else localStorage.removeItem(MOTION_STORAGE);
	} catch {
		/* storage is off: the layout still keeps it */
	}
}

/** Put the Resolution Scale on the page: the root font size every rem, and so every design
    token, is sized from, the browser's own default times the scale. Call from an effect. */
export function applyUiScale(): void {
	const scale = interfacePrefs.ui_scale;
	const root = document.documentElement;
	if (scale === 1) root.style.removeProperty('font-size');
	else root.style.fontSize = `${scale * 100}%`;
	try {
		localStorage.setItem(SCALE_STORAGE, String(scale));
	} catch {
		/* storage is off: the layout still keeps it */
	}
}

// Before the layout loads: this browser's copy, so the window isn't drawn at the wrong size first.
if (typeof localStorage !== 'undefined') {
	try {
		interfacePrefs.ui_scale = inRange(Number(localStorage.getItem(SCALE_STORAGE) ?? UI_SCALE.default), UI_SCALE);
		interfacePrefs.reduce_motion = motion.preferred = localStorage.getItem(MOTION_STORAGE) === '1';
	} catch {
		/* ignore */
	}
}

/** A saved number kept to its range, or the default. */
function inRange(saved: unknown, range: { default: number; min: number; max: number }): number {
	return typeof saved === 'number' && Number.isFinite(saved) ? Math.min(range.max, Math.max(range.min, saved)) : range.default;
}

/** The settings of a level that sets them, without the rest. */
function asRegions(saved: unknown): Partial<Regions> {
	const r = (saved && typeof saved === 'object' ? saved : {}) as Record<string, unknown>;
	const out: Partial<Regions> = {};
	for (const k of ['overlap', 'swapped'] as const) if (typeof r[k] === 'boolean') out[k] = r[k];
	if (typeof r.opacity === 'number') out.opacity = Math.round(inRange(r.opacity, REGION_OPACITY));
	if (typeof r.blur === 'number') out.blur = Math.round(inRange(r.blur, REGION_BLUR));
	return out;
}

/** The view options a level sets, without the rest or any the editor doesn't have. Also an
    area's, from its Editor Settings. */
export function asView(type: EditorType, saved: unknown): Partial<ViewValues> {
	const v = (saved && typeof saved === 'object' ? saved : {}) as Record<string, unknown>;
	const out: Partial<ViewValues> = {};
	for (const o of EDITORS[type]?.view ?? []) {
		const x = v[o.key];
		if (typeof o.default === 'number') {
			if (typeof x === 'number' && Number.isFinite(x)) out[o.key] = Math.min(o.max ?? x, Math.max(o.min ?? x, Math.round(x)));
		} else if (typeof o.default === 'boolean' ? typeof x === 'boolean' : o.choices?.some((c) => c.value === x)) out[o.key] = x as boolean | string;
	}
	return out;
}

/** An editor kind's view options, before an area's own: Preferences' over the editor's. */
export function viewForType(type: EditorType): ViewValues {
	const own = Object.fromEntries((EDITORS[type]?.view ?? []).map((o) => [o.key, o.default]));
	return { ...own, ...interfacePrefs.editor_view[type] };
}

/** An area's view options: its Editor Settings over its kind's. Read while rendering. */
export const viewFor = (area: AreaLeaf, type: EditorType = area.type): ViewValues => ({ ...viewForType(type), ...asView(type, area.settings?.[type]?.view) }) as ViewValues;

/** Set one of the area's view options, from its header menus or a key; Editor Settings › View
    can put it back to Preferences'. */
export function setView(area: AreaLeaf, key: string, value: boolean | string | number): void {
	const s = editorSettings(area);
	s.view = { ...s.view, [key]: value };
}

/** The area's filters go in its header instead of the funnel's menu (`filtersView` in `editors.ts`). */
export const filtersInHeader = (area: AreaLeaf): boolean => viewFor(area).filters === 'bar';

/** View › Filters in the Header. */
export const filtersItem = (area: AreaLeaf): MenuButtonItem => {
	const bar = filtersInHeader(area);
	return { id: 'filters', label: t('Filters in the Header'), checked: bar, onclick: () => setView(area, 'filters', bar ? 'menu' : 'bar') };
};

/** An editor kind's toolbar and sidebar, before an area's own. */
export const regionsForType = (type: EditorType): Regions => ({ ...interfacePrefs.regions, ...interfacePrefs.editor_regions[type] });

/** An area's toolbar and sidebar: its Editor Settings, over its kind's, over every editor's. */
export const regionsFor = (area: AreaLeaf): Regions => ({ ...regionsForType(area.type), ...area.settings?.[area.type]?.regions });

/** How an area's overlapping regions look, as the CSS their panels read (`--region-opacity`,
    `--region-blur`); also for a body drawn on the same panel (the Agents and Task editors'). */
export function regionLook(area: AreaLeaf): string {
	const r = regionsFor(area);
	return `--region-opacity: ${r.opacity}%; --region-blur: ${r.blur}px;`;
}
