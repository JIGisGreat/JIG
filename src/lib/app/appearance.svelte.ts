/* How the window looks (docs/editors/preferences/themes.md): the theme picked (applied by
   ./app-theme.svelte.ts), its light or dark side or the system's, the background behind the editors (a
   picture, dimmed and blurred, and an effect over it; for all of them, or set per editor type),
   how the node editor's links curve, and a maximized area's outline.
   Saved with the layout, as Blender keeps its theme in the user's preferences rather than in a
   file; also kept in this browser's storage so the theme is right before the layout loads. */

import { MediaQuery } from 'svelte/reactivity';
import type { AreaLeaf, EditorType } from './layout.svelte.ts';
import { backgroundUrl } from './picture-urls.ts';
import { MAX_BLUR, MAX_DIM, within } from './picture-look.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

import { asLayers, effectColour, HEX, isColour, isEffectName, layeredStack, oldEffects, oldLayers, oldStack, type EffectLayer, type EffectName, type OldEffects } from './effect-layers.ts';

export * from './effect-layers.ts';

export type ThemeMode = 'system' | 'light' | 'dark';

/** What's behind an editor (docs/editors/window/backgrounds.md). Each level (Preferences for all
    editors, for one editor type, an area's Editor Settings) sets what it sets; the rest comes
    from the level under it. */
export interface Background {
	/** A picture in the window's backgrounds (`/api/backgrounds/<name>`); null shows none, over
	    one set under it. */
	picture?: string | null;
	/** How far the picture fades into the editor's colour, 0–100 %. */
	dim?: number;
	/** How much it's blurred, in pixels. */
	blur?: number;
	/** The effects drawn over the picture, bottom to top
	    (docs/editors/window/backgrounds.md#effect-settings); unset follows the level under it, and an
	    empty stack shows none over one set there. */
	layers?: EffectLayer[];
	/** What a background saved before stacks set of each effect's settings, choosing no effect
	    of its own: kept until it sets `layers`, and given to the layers under it (`ownLayers`). */
	effects?: OldEffects;
}

/** A background with nothing left unset: what's drawn. */
export type Backdrop = Required<Omit<Background, 'effects'>>;

export interface Appearance {
	/** The side shown: light, dark or the system's. */
	theme: ThemeMode;
	/** The theme picked, by id (docs/library/themes.md); null is JIG Default. */
	theme_id: string | null;
	/** The palettes picked before themes, until they become a theme of their own
	    (`adoptColours`, ./app-theme.svelte.ts). */
	primary: string | null;
	accent: string | null;
	/** The background behind every editor… */
	background: Backdrop;
	/** …and what an editor type sets of its own. */
	editors: Partial<Record<EditorType, Background>>;
	/** The sign-in screen's own, which the engine serves before signing in
	    (docs/architecture/sign-in/signing-in.md#what-shows-before-signing-in): empty until something
	    is picked, nothing under it… */
	sign_in: Background;
	/** …or All Editors' in its place. */
	sign_in_same: boolean;
	/** How much the node editor's links curve, 0 (straight) to 10, as Blender's Noodle Curving. */
	noodle_curving: number;
	/** Each zone's region colour, by its Input's node type
	    (docs/graph/zones/inspecting-and-editing.md#in-the-node-editor); one not set is the theme's. */
	zones: Record<string, string>;
	/** The outline round a maximized area (E37). */
	maximized: MaximizedLook;
}

/** How a maximized area is told apart from a workspace of one area: an outline in a theme
    colour (`primary`, `accent`) or the user's own (`#rrggbb`), its opacity 0–100 %. */
export interface MaximizedLook {
	outline: boolean;
	colour: string;
	opacity: number;
}

export const MAXIMIZED_DEFAULT: MaximizedLook = { outline: true, colour: 'primary', opacity: 60 };

/** The design system's palettes (`styles/colours/primitives`). */
export const PALETTES = [
	'amber', 'blue', 'cyan', 'emerald', 'fuchsia', 'green', 'grey', 'indigo', 'lime', 'mauve', 'mist', 'olive',
	'orange', 'pink', 'purple', 'red', 'rose', 'sky', 'slate', 'stone', 'taupe', 'teal', 'violet', 'yellow', 'zinc'
];

/** A palette's name, in the language shown. */
export const paletteName = (p: string): string => PALETTE_NAMES[p]?.() ?? p;

const PALETTE_NAMES: Record<string, () => string> = {
	amber: () => t('Amber'),
	blue: () => t('Blue'),
	cyan: () => t('Cyan'),
	emerald: () => t('Emerald'),
	fuchsia: () => t('Fuchsia'),
	green: () => t('Green'),
	grey: () => t('Grey'),
	indigo: () => t('Indigo'),
	lime: () => t('Lime'),
	mauve: () => t('Mauve'),
	mist: () => t('Mist'),
	olive: () => t('Olive'),
	orange: () => t('Orange'),
	pink: () => t('Pink'),
	purple: () => t('Purple'),
	red: () => t('Red'),
	rose: () => t('Rose'),
	sky: () => t('Sky'),
	slate: () => t('Slate'),
	stone: () => t('Stone'),
	taupe: () => t('Taupe'),
	teal: () => t('Teal'),
	violet: () => t('Violet'),
	yellow: () => t('Yellow'),
	zinc: () => t('Zinc'),
};

/** The effects a stack can hold, by name, in the language shown. */
export const EFFECTS: { value: EffectName; label: string }[] = [
	{ value: 'grid', get label() { return t('Grid'); } },
	{ value: 'dots', get label() { return t('Dots'); } },
	{ value: 'gradient', get label() { return t('Gradient'); } },
	{ value: 'rain', get label() { return t('Rain'); } },
	{ value: 'particles', get label() { return t('Particles'); } },
	{ value: 'code', get label() { return t('Falling Code'); } },
	{ value: 'snow', get label() { return t('Snow'); } },
	{ value: 'grain', get label() { return t('Grain'); } },
	{ value: 'scanlines', get label() { return t('Scanlines'); } }
];

export const effectLabel = (e: EffectName): string => EFFECTS.find((x) => x.value === e)?.label ?? e;


/** An icon's colour as CSS (E45): the theme's primary or accent, or hex; unset is the text's around
    it. */
export function iconColour(colour: string | null | undefined, text = 'currentColor'): string {
	return colour ? effectColour(colour) : text;
}

/** Dim and blur's ranges (`picture-look.ts`). A picture is half dimmed unless something says otherwise (4b55). */
export { MAX_BLUR, MAX_DIM };
export const NO_BACKGROUND: Backdrop = { picture: null, dim: 50, blur: 0, layers: [] };

/** Blender's range and default. */
export const NOODLE_CURVING = { min: 0, max: 10, default: 4 };

const STORAGE = 'jig-appearance';

export const DEFAULT_APPEARANCE: Appearance = {
	theme: 'system', theme_id: null, primary: null, accent: null, background: { ...NO_BACKGROUND }, editors: {}, sign_in: {}, sign_in_same: false, noodle_curving: NOODLE_CURVING.default, zones: {},
	maximized: { ...MAXIMIZED_DEFAULT }
};

export const appearance = $state<Appearance>(structuredClone(DEFAULT_APPEARANCE));

const systemDark = new MediaQuery('prefers-color-scheme: dark');

/** The theme shown: the one set, or under System the OS's, followed as it changes (B43). */
export function shownTheme(): 'light' | 'dark' {
	if (appearance.theme !== 'system') return appearance.theme;
	return systemDark.current ? 'dark' : 'light';
}

const isName = (v: unknown): v is string => typeof v === 'string' && /^[\w.-]+$/.test(v) && !v.startsWith('.');

/** A saved background, keeping only what's sound. One saved before stacks had an `effect` and
    each effect's settings (`effects`), and before pictures only the effect's name: either is a
    stack of that effect. */
export function asBackground(saved: unknown): Background {
	if (saved === 'none' || isEffectName(saved)) return { layers: oldStack(saved, undefined) };
	if (!saved || typeof saved !== 'object') return {};
	const s = saved as Record<string, unknown>;
	const out: Background = {};
	if (s.picture === null) out.picture = null;
	else if (isName(s.picture)) out.picture = s.picture;
	const dim = within(s.dim, MAX_DIM);
	if (dim !== undefined) out.dim = dim;
	const blur = within(s.blur, MAX_BLUR);
	if (blur !== undefined) out.blur = blur;
	const layers = Array.isArray(s.layers) ? asLayers(s.layers) : oldStack(s.effect, s.effects);
	if (layers) out.layers = layers;
	else {
		const effects = oldEffects(s.effects);
		if (effects) out.effects = effects;
	}
	return out;
}

/** A level's own stack: the one it set, or the stack under it with the old effects' settings it
    kept; undefined follows the stack under it. */
export const ownLayers = (level: Background | undefined, under: EffectLayer[]): EffectLayer[] | undefined =>
	level?.layers ?? oldLayers(under, level?.effects);

/** `over`'s settings on top of `under`'s; its stack's layers following those under them. */
export function layered(under: Backdrop, over: Background | undefined): Backdrop {
	const out = { ...under };
	for (const [k, v] of Object.entries(over ?? {})) if (v !== undefined && k !== 'layers' && k !== 'effects') (out as Record<string, unknown>)[k] = v;
	out.layers = layeredStack(under.layers, ownLayers(over, under.layers));
	return out;
}

/** Take saved settings (the layout's, or this browser's copy), keeping defaults for what's
    missing or unknown. */
export function setAppearance(saved: Partial<Appearance> | null | undefined): void {
	appearance.theme = saved?.theme === 'light' || saved?.theme === 'dark' ? saved.theme : 'system';
	appearance.theme_id = typeof saved?.theme_id === 'string' && /^[\w-]+$/.test(saved.theme_id) ? saved.theme_id : null;
	appearance.primary = saved?.primary && PALETTES.includes(saved.primary) ? saved.primary : null;
	appearance.accent = saved?.accent && PALETTES.includes(saved.accent) ? saved.accent : null;
	appearance.background = layered(NO_BACKGROUND, asBackground(saved?.background));
	appearance.editors = Object.fromEntries(
		Object.entries(saved?.editors ?? {}).map(([k, v]) => [k, asBackground(v)]).filter(([, v]) => Object.keys(v).length)
	);
	appearance.sign_in = asBackground(saved?.sign_in);
	appearance.sign_in_same = saved?.sign_in_same === true;
	appearance.noodle_curving = within(saved?.noodle_curving, NOODLE_CURVING.max) ?? NOODLE_CURVING.default;
	appearance.zones = Object.fromEntries(
		Object.entries(saved?.zones ?? {}).filter(([k, v]) => isName(k) && typeof v === 'string' && HEX.test(v))
	);
	const m: Partial<Record<keyof MaximizedLook, unknown>> = saved?.maximized ?? {};
	appearance.maximized = {
		outline: typeof m.outline === 'boolean' ? m.outline : MAXIMIZED_DEFAULT.outline,
		colour: isColour(m.colour) ? m.colour : MAXIMIZED_DEFAULT.colour,
		opacity: within(m.opacity, 100) ?? MAXIMIZED_DEFAULT.opacity
	};
}

/** The background an editor type shows, as Preferences sets it. */
export function backgroundFor(type: EditorType): Backdrop {
	return layered(appearance.background, appearance.editors[type]);
}

/** A picture that what an area shows brings, by its URL, with its own dim and blur. */
export interface ShownPicture {
	picture: string;
	dim: number;
	blur: number;
}

/** A picture shown by what an area shows rather than by settings: a chat's or its agent's
    (docs/editors/chat/chat-editor.md), or the agent the Agents editor shows. Set by the editor
    while it shows one (`showsPicture`), by area id. */
export const shownPictures = $state<Record<string, ShownPicture>>({});

/** While a component lives, the area `areaId` gives shows the picture `get` gives, if any, over
    the area's own. Call it while the component is set up, as an `$effect`. */
export function showsPicture(areaId: () => string, get: () => ShownPicture | undefined): void {
	$effect(() => {
		const shown = get();
		if (!shown) return;
		const id = areaId();
		shownPictures[id] = shown;
		return () => { delete shownPictures[id]; };
	});
}

/** The background an area shows: its own Editor Settings over Preferences'
    (docs/editors/window/backgrounds.md), with `picture` as the URL to draw, the picture what it
    shows has first, dimmed and blurred as that picture says. */
export function areaBackground(area: AreaLeaf): Backdrop {
	const b = layered(backgroundFor(area.type), asBackground(area.settings?.[area.type]?.background));
	return { ...b, ...(shownPictures[area.id] ?? { picture: backgroundUrl(b.picture) }) };
}

/** Put the side on <html> (none follows the system), and keep a copy in this browser. The theme
    itself is `applyAppTheme`'s (./app-theme.svelte.ts). Call from an effect. */
export function applyAppearance(): void {
	const root = document.documentElement;
	if (appearance.theme === 'system') root.removeAttribute('data-theme');
	else root.setAttribute('data-theme', appearance.theme);
	try {
		localStorage.setItem(STORAGE, JSON.stringify($state.snapshot(appearance)));
	} catch {
		/* storage is off: the layout still keeps it */
	}
}

// Before the layout loads: this browser's copy, so the page doesn't flash the wrong theme.
if (typeof localStorage !== 'undefined') {
	try {
		const saved = localStorage.getItem(STORAGE);
		if (saved) setAppearance(JSON.parse(saved));
	} catch {
		/* ignore a broken copy */
	}
}
