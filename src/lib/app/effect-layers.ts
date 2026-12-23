/* A background's effects (docs/editors/window/backgrounds.md#effect-settings): a stack of layers
   drawn bottom to top, each an effect and what it sets of its settings. A level of a background
   (Preferences for all editors, for an editor type, an area's Editor Settings, a dashboard) sets
   the whole stack or leaves it to the level under it; a layer's unset settings come from the layer
   under it with its id, else the first there of its effect, else the effect's defaults (244b). No
   runes, so `npm run test:editor` runs it. */

export type EffectName = 'grid' | 'dots' | 'gradient' | 'rain' | 'particles' | 'code' | 'snow' | 'grain' | 'scanlines';
export type EffectSize = 'sm' | 'md' | 'lg';
export type EffectDirection = '0' | '45' | '90' | '135' | '180' | '225' | '270' | '315';
export type RainSpeed = 'slow' | 'normal' | 'fast';
export type RainAmount = 'sparse' | 'normal' | 'dense';
export type GridPulses = 'off' | 'few' | 'many';
export type DotsTwinkle = 'off' | 'some' | 'lots';
export type ParticlesPointer = 'none' | 'attract' | 'repel';
export type SnowWind = 'none' | 'left' | 'right';
export type CodeCharacters = 'digits' | 'letters' | 'symbols' | 'icons' | 'text';

/** An effect's settings: the design system's options for it. */
export interface EffectSettings {
	/** `primary`, `accent`, or a colour of the user's own (`#rrggbb`). */
	colour?: string;
	/** 0–100 %. */
	opacity?: number;
	/** Grid, Dots, Rain, Particles, Falling Code, Snow, Grain and Scanlines. */
	size?: EffectSize;
	/** Gradient: degrees, a multiple of 45. */
	direction?: EffectDirection;
	/** Rain, Particles, Falling Code and Snow. */
	speed?: RainSpeed;
	amount?: RainAmount;
	/** Rain. */
	splatter?: boolean;
	/** Grid: pulses of light travelling along its lines. */
	pulses?: GridPulses;
	/** Dots: dots growing and fading at random. */
	twinkle?: DotsTwinkle;
	/** Particles: what the pointer does while it's over the area, and whether near points are
	    joined by lines. */
	pointer?: ParticlesPointer;
	lines?: boolean;
	/** Particles: how far the pointer reaches and how hard it pulls or pushes, 0–100. */
	strength?: number;
	/** Particles: each point a size of its own around the Size set. */
	varied?: boolean;
	/** Falling Code: which characters fall, at least one, and the user's own text when `text` is
	    one of them. */
	characters?: CodeCharacters[];
	text?: string;
	/** Snow: which way the wind blows it, as the screen has it. */
	wind?: SnowWind;
	/** Grain: a new grain many times a second; Scanlines: a band rolling down. */
	moving?: boolean;
}

/** One layer of a stack: which effect, and what it sets. Its id tells it from another layer of the
    same effect, and finds the layer under it it follows. */
export type EffectLayer = { id: string; effect: EffectName } & EffectSettings;

/** A layer with every setting given: what's drawn. */
export type DrawnLayer = { id: string; effect: EffectName } & Required<EffectSettings>;

export const EFFECT_NAMES: EffectName[] = ['grid', 'dots', 'gradient', 'rain', 'particles', 'code', 'snow', 'grain', 'scanlines'];

/** The most layers a stack holds, as each is drawn and moves in every area showing it. */
export const MAX_LAYERS = 8;

/** What each effect shows unless set: the design system's defaults, the opacities and rain's
    amount as JIG has always drawn them. */
const SHARED = { size: 'md', direction: '135', speed: 'normal', amount: 'normal', splatter: true, pulses: 'off', twinkle: 'off', pointer: 'none', lines: true, strength: 50, varied: false, characters: ['digits', 'letters'] as CodeCharacters[], text: 'JIG', wind: 'none', moving: false } as const;

export const EFFECT_DEFAULTS: Record<EffectName, Required<EffectSettings>> = {
	grid: { ...SHARED, colour: 'primary', opacity: 5 },
	dots: { ...SHARED, colour: 'primary', opacity: 30 },
	gradient: { ...SHARED, colour: 'primary', opacity: 10 },
	rain: { ...SHARED, colour: 'accent', opacity: 20, amount: 'sparse' },
	particles: { ...SHARED, colour: 'primary', opacity: 30 },
	code: { ...SHARED, colour: 'accent', opacity: 30 },
	snow: { ...SHARED, colour: 'primary', opacity: 40 },
	grain: { ...SHARED, colour: 'primary', opacity: 10, moving: true },
	scanlines: { ...SHARED, colour: 'primary', opacity: 10 }
};

/** Which settings each effect has. */
export const EFFECT_FIELDS: Record<EffectName, (keyof EffectSettings)[]> = {
	grid: ['colour', 'opacity', 'size', 'pulses'],
	dots: ['colour', 'opacity', 'size', 'twinkle'],
	gradient: ['colour', 'opacity', 'direction'],
	rain: ['colour', 'opacity', 'size', 'speed', 'amount', 'splatter'],
	particles: ['colour', 'opacity', 'size', 'varied', 'speed', 'amount', 'pointer', 'strength', 'lines'],
	code: ['colour', 'opacity', 'size', 'speed', 'amount', 'characters', 'text'],
	snow: ['colour', 'opacity', 'size', 'speed', 'amount', 'wind'],
	grain: ['colour', 'opacity', 'size', 'moving'],
	scanlines: ['colour', 'opacity', 'size', 'moving']
};

export const SIZES: EffectSize[] = ['sm', 'md', 'lg'];
export const DIRECTIONS: EffectDirection[] = ['0', '45', '90', '135', '180', '225', '270', '315'];
export const SPEEDS: RainSpeed[] = ['slow', 'normal', 'fast'];
export const AMOUNTS: RainAmount[] = ['sparse', 'normal', 'dense'];
export const PULSES: GridPulses[] = ['off', 'few', 'many'];
export const TWINKLES: DotsTwinkle[] = ['off', 'some', 'lots'];
export const POINTERS: ParticlesPointer[] = ['none', 'attract', 'repel'];
export const WINDS: SnowWind[] = ['none', 'left', 'right'];
export const CHARACTERS: CodeCharacters[] = ['digits', 'letters', 'symbols', 'icons', 'text'];
/** The longest text of the user's own that falls. */
export const MAX_TEXT = 200;

export const HEX = /^#[0-9a-f]{6}$/i;
const ID = /^[\w-]{1,40}$/;

export const isEffectName = (v: unknown): v is EffectName => EFFECT_NAMES.includes(v as EffectName);
/** A colour that can go into a style: a theme colour's name or a hex colour. */
/** An effect setting's colour as CSS: a theme colour, or the user's own. */
export function effectColour(colour: string): string {
	if (HEX.test(colour)) return colour;
	return colour === 'accent' ? 'var(--colour-accent)' : 'var(--colour-primary)';
}

export const isColour = (v: unknown): v is string => v === 'primary' || v === 'accent' || (typeof v === 'string' && HEX.test(v));
const oneOf = <T extends string>(v: unknown, all: readonly T[]): v is T => all.includes(v as T);
const percent = (v: unknown): number | undefined =>
	typeof v === 'number' && Number.isFinite(v) ? Math.round(Math.min(100, Math.max(0, v))) : undefined;

/** Saved settings, keeping only what's sound: a colour goes into a style, so only a theme colour's
    name or a hex colour passes. */
export function asSettings(saved: unknown): EffectSettings {
	if (!saved || typeof saved !== 'object') return {};
	const s = saved as Record<string, unknown>;
	const e: EffectSettings = {};
	if (isColour(s.colour)) e.colour = s.colour;
	const opacity = percent(s.opacity);
	if (opacity !== undefined) e.opacity = opacity;
	if (oneOf(s.size, SIZES)) e.size = s.size;
	if (oneOf(s.direction, DIRECTIONS)) e.direction = s.direction;
	if (oneOf(s.speed, SPEEDS)) e.speed = s.speed;
	if (oneOf(s.amount, AMOUNTS)) e.amount = s.amount;
	if (typeof s.splatter === 'boolean') e.splatter = s.splatter;
	if (oneOf(s.pulses, PULSES)) e.pulses = s.pulses;
	if (oneOf(s.twinkle, TWINKLES)) e.twinkle = s.twinkle;
	if (oneOf(s.pointer, POINTERS)) e.pointer = s.pointer;
	if (typeof s.lines === 'boolean') e.lines = s.lines;
	const strength = percent(s.strength);
	if (strength !== undefined) e.strength = strength;
	if (typeof s.varied === 'boolean') e.varied = s.varied;
	if (Array.isArray(s.characters)) {
		const known = CHARACTERS.filter((c) => (s.characters as unknown[]).includes(c));
		if (known.length) e.characters = known;
	}
	if (typeof s.text === 'string') e.text = s.text.slice(0, MAX_TEXT);
	if (oneOf(s.wind, WINDS)) e.wind = s.wind;
	if (typeof s.moving === 'boolean') e.moving = s.moving;
	return e;
}

/** A saved stack, keeping the sound layers, each id once, at most `MAX_LAYERS`. */
export function asLayers(saved: unknown): EffectLayer[] {
	if (!Array.isArray(saved)) return [];
	const out: EffectLayer[] = [];
	const ids = new Set<string>();
	for (const v of saved) {
		if (!v || typeof v !== 'object' || !isEffectName((v as EffectLayer).effect)) continue;
		let id = typeof (v as EffectLayer).id === 'string' && ID.test((v as EffectLayer).id) ? (v as EffectLayer).id : '';
		if (!id || ids.has(id)) id = `${(v as EffectLayer).effect}-${out.length}`;
		ids.add(id);
		out.push({ id, effect: (v as EffectLayer).effect, ...asSettings(v) });
		if (out.length === MAX_LAYERS) break;
	}
	return out;
}

/** The stack a background saved before stacks (one `effect`, and `effects`, each effect's
    settings) is, or undefined when it set none: a stack of that one effect, whose id is the
    effect's name so the levels' layers follow each other as their settings did; `none` is an
    empty stack. */
export function oldStack(effect: unknown, effects: unknown): EffectLayer[] | undefined {
	if (effect === 'none') return [];
	if (!isEffectName(effect)) return undefined;
	const settings = effects && typeof effects === 'object' ? (effects as Record<string, unknown>)[effect] : undefined;
	return [{ id: effect, effect, ...asSettings(settings) }];
}

/** Each effect's settings, as a background saved before stacks set them. */
export type OldEffects = Partial<Record<EffectName, EffectSettings>>;

/** The settings a background saved before stacks gave each effect when it chose none of its
    own, the sound ones; undefined when it gave none. */
export function oldEffects(effects: unknown): OldEffects | undefined {
	if (!effects || typeof effects !== 'object') return undefined;
	const out: OldEffects = {};
	for (const [k, v] of Object.entries(effects)) {
		const settings = isEffectName(k) ? asSettings(v) : {};
		if (Object.keys(settings).length) out[k as EffectName] = settings;
	}
	return Object.keys(out).length ? out : undefined;
}

/** A level's stack where it set only old effects' settings: the stack under it, each layer
    setting what was set for its effect, so it still follows that layer; undefined when none
    applies, following the stack under it. */
export function oldLayers(under: EffectLayer[], effects: OldEffects | undefined): EffectLayer[] | undefined {
	if (!effects || !under.some((l) => effects[l.effect])) return undefined;
	return under.map((l) => ({ id: l.id, effect: l.effect, ...effects[l.effect] }));
}

/** `over`'s stack on the one under it: each layer given what it leaves unset by the layer under
    it it follows. Defaults aren't added; `drawn` adds them. */
export function layeredStack(under: EffectLayer[], over: EffectLayer[] | undefined): EffectLayer[] {
	if (!over) return under;
	return over.map((l) => ({ ...followed(under, l), ...l }));
}

/** The layer under it that a layer takes what it leaves unset from: the one with its id, else
    the first of its effect. */
export function followed(under: EffectLayer[], layer: Pick<EffectLayer, 'id' | 'effect'>): EffectLayer | undefined {
	return under.find((u) => u.id === layer.id && u.effect === layer.effect) ?? under.find((u) => u.effect === layer.effect);
}

/** A layer as drawn, every setting given. */
export function drawn(layer: EffectLayer): DrawnLayer {
	return { ...EFFECT_DEFAULTS[layer.effect], ...layer };
}

/** A layer's own settings, without its id and effect. */
export function ownSettings(layer: EffectLayer): EffectSettings {
	const { id: _id, effect: _effect, ...settings } = layer;
	return settings;
}

/** A layer with `settings` as its own, dropping those set to undefined. */
export function withSettings(layer: EffectLayer, settings: EffectSettings): EffectLayer {
	const out: EffectLayer = { id: layer.id, effect: layer.effect, ...settings };
	for (const k of Object.keys(out) as (keyof EffectLayer)[]) if (out[k] === undefined) delete out[k];
	return out;
}

/** A stack made a level's own from what the level under it gives: the same layers, setting
    nothing, so each still follows the one it came from. */
export const ownCopy = (under: EffectLayer[]): EffectLayer[] => under.map((l) => ({ id: l.id, effect: l.effect }));

/** Move `from` to before `before` (null: to the end). */
export function moved(stack: EffectLayer[], from: string, before: string | null): EffectLayer[] {
	const layer = stack.find((l) => l.id === from);
	if (!layer || from === before) return stack;
	const rest = stack.filter((l) => l.id !== from);
	const at = before === null ? rest.length : rest.findIndex((l) => l.id === before);
	return [...rest.slice(0, at < 0 ? rest.length : at), layer, ...rest.slice(at < 0 ? rest.length : at)];
}

/** Move `id` one place: by 1 drawn over the layer above it (up the list, which is top first), by
    -1 under the one below; at the end it stays. */
export function stepped(stack: EffectLayer[], id: string, by: 1 | -1): EffectLayer[] {
	const at = stack.findIndex((l) => l.id === id);
	const to = at + by;
	if (at < 0 || to < 0 || to >= stack.length) return stack;
	const out = [...stack];
	[out[at], out[to]] = [out[to], out[at]];
	return out;
}

/** The effects drawn on a canvas, by the modules a published page's script draws them with too
    (`components/effects/`); the rest are CSS. */
export const CANVAS_EFFECTS: ReadonlySet<EffectName> = new Set(['rain', 'particles', 'code', 'snow', 'grain']);

/** A canvas effect's settings as its module takes them, for a published page's script
    (docs/library/sites/publishing.md#background-effects): its colour and opacity are its canvas's
    style. */
export function canvasSettings(layer: DrawnLayer): Record<string, unknown> {
	const out: Record<string, unknown> = {};
	for (const k of EFFECT_FIELDS[layer.effect]) if (k !== 'colour' && k !== 'opacity') out[k] = layer[k];
	if (layer.effect === 'rain') out.splatter = layer.splatter ? 'on' : 'off';
	return out;
}
