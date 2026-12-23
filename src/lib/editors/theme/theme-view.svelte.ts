/* The Theme Editor's state (docs/editors/theme-editor.md): the theme shown and the side, kept in
   the area; the change being made, drawn at once and made an undo step once it settles; and the
   colours as the gallery draws them, for the swatches and the contrast warnings. */

import { t } from '#lib/i18n/i18n.svelte.ts';
import { appearance, shownTheme } from '#lib/app/appearance.svelte.ts';
import { areasOf, pushBack, takeArea } from '#lib/app/open-editor.svelte.ts';
import { space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
import { contrast, over } from '#lib/utils/contrast.ts';
import { cssHexes } from '#lib/utils/css_colour.ts';
import { designBase } from './design-base.ts';
import { themeStyle, type ThemeValues } from './theme-css.ts';
import { COLOUR_GROUPS, CONTROL_GROUPS, ROLES, TOKEN_GROUPS } from './theme-fields.ts';
import { DEFAULT_COLOURS } from './theme-keys.ts';
import { findTheme, updateTheme, type Section } from './themes.svelte.ts';

export type Side = 'light' | 'dark';

/** The area's state: the theme shown (none, the window's), the side (none, the window's), the
    sidebar and its sections open. */
export interface ThemeSpace {
	[key: string]: unknown;
	theme: string | null;
	side: Side | null;
	sidebar: boolean;
	open: string[];
}

export const themeSpace = (area: AreaLeaf) =>
	space<ThemeSpace>(area, 'theme', () => ({ theme: null, side: null, sidebar: true, open: ['palettes'] }));

/** JIG Default's id, the theme picked when none is. */
export const DEFAULT_THEME = 'jig-default';

/** Show a theme in this workspace's Theme Editor, or one opened as Preferences › Interface says. */
export async function showTheme(key: string): Promise<void> {
	const shown = areasOf('theme')[0];
	const a = shown ?? (await takeArea('theme'));
	if (!a) return;
	const s = themeSpace(a);
	// An area taken over has Back to what it showed already (as `showLayout`).
	if (shown && s.theme && s.theme !== key) pushBack(a, findTheme(s.theme)?.name);
	s.theme = key;
}

/** How long a change is drawn before it's made, so a drag or a run of typing is one undo step. */
const SETTLE = 400;

/** A change being made, to the theme it was made in, which may no longer be the one shown. */
interface Pending {
	theme: string;
	section: Section;
	key: string;
	value: unknown;
	label: string;
}

/** Every colour the swatches show: each colour, a kind of control's too, and each role's middle
    shade. */
const PROBED = [
	...[...COLOUR_GROUPS, ...CONTROL_GROUPS].flatMap((g) => g.fields.filter((f) => !f.token).map((f) => f.key)),
	...ROLES.map((r) => `role:${r.key}`)
];
const probeCss = (key: string) => (key.startsWith('role:') ? `var(--primitive-${key.slice(5)}-500)` : `var(--colour-${key})`);

/** Every section's id the gallery can pick. */
const GROUP_IDS = new Set([...COLOUR_GROUPS, ...CONTROL_GROUPS, ...TOKEN_GROUPS].map((g) => g.id));

export class ThemeView {
	readonly space: ThemeSpace;
	/** The change being made, drawn before it's sent. */
	pending = $state<Pending | null>(null);
	/** Each colour as the gallery draws it, `#rrggbbaa`, by key (a role's middle shade `role:<role>`). */
	resolved = $state<Record<string, string>>({});
	/** The sidebar's section last picked in the gallery (a group's id), opened and scrolled to. */
	picked = $state<{ group: string } | null>(null);
	private timer: ReturnType<typeof setTimeout> | undefined;

	constructor(area: AreaLeaf) {
		this.space = themeSpace(area);
	}

	/** The theme's key shown: the area's, or the window's. */
	get key(): string {
		return this.space.theme ?? appearance.theme_id ?? DEFAULT_THEME;
	}

	get theme() {
		return findTheme(this.key) ?? null;
	}

	get side(): Side {
		return this.space.side ?? shownTheme();
	}

	/** A built-in theme, or none: nothing to change. */
	get readonly(): boolean {
		return !this.theme || this.theme.built_in;
	}

	/** Whether the window is drawn in it. */
	get inWindow(): boolean {
		return !!this.theme && this.theme.id === (findTheme(appearance.theme_id)?.id ?? DEFAULT_THEME);
	}

	/** The change being made, if it's to the theme shown. */
	private get mine(): Pending | null {
		const p = this.pending;
		return p && p.theme === this.theme?.id ? p : null;
	}

	/** What the gallery draws: the theme, the change being made over it. */
	get drawn(): ThemeValues {
		const x = this.theme;
		const p = this.mine;
		if (!x || !p) return x ?? {};
		return { ...x, [p.section]: { ...x[p.section], [p.key]: p.value } };
	}

	/** The gallery's inline style. */
	style(): string {
		return themeStyle(this.drawn, this.side, designBase());
	}

	/** What the theme sets for a key, the change being made first; undefined for JIG Default's. */
	value(section: Section, key: string): unknown {
		const p = this.mine;
		if (p && p.section === section && p.key === key) return p.value;
		return (this.theme?.[section] as Record<string, unknown> | undefined)?.[key];
	}

	/** JIG Default's colour for a key, on the side shown. */
	fallback(key: string): string {
		return DEFAULT_COLOURS[key]?.[this.side === 'light' ? 0 : 1] ?? '';
	}

	/** Set a key: drawn at once, made an undo step once it settles. */
	set(section: Section, key: string, value: unknown, label: string): void {
		const x = this.theme;
		if (!x || x.built_in) return;
		const p = this.pending;
		if (p && (p.theme !== x.id || p.section !== section || p.key !== key)) void this.flush();
		this.pending = { theme: x.id, section, key, value, label };
		clearTimeout(this.timer);
		this.timer = setTimeout(() => void this.flush(), SETTLE);
	}

	/** Make the change being made now, in the theme it was made in, whichever is shown now. */
	async flush(): Promise<void> {
		clearTimeout(this.timer);
		const p = this.pending;
		if (!p) return;
		const x = findTheme(p.theme);
		if (x && !x.built_in) await updateTheme(x, { [p.section]: { [p.key]: p.value } }, t('Set {what}', { what: p.label }));
		if (this.pending === p) this.pending = null;
	}

	/** Put a key back to JIG Default's. */
	async reset(section: Section, key: string, label: string): Promise<void> {
		await this.flush();
		const x = this.theme;
		if (!x || x.built_in) return;
		await updateTheme(x, { [section]: { [key]: null } }, t('Reset {what}', { what: label }));
	}

	/** Pick a section of the sidebar by its group's id, as clicking what it sets in the gallery does
	    (a kind of control's components, a colour's sample): it's opened, the others closed, and the
	    sidebar scrolls to it. */
	pick(group: string): void {
		if (!GROUP_IDS.has(group)) return;
		this.space.open = [group];
		this.space.sidebar = true;
		this.picked = { group };
	}

	/** Read the colours as `gallery` draws them. Call from an effect, after the style changes. */
	resolve(gallery: Element): void {
		const hexes = cssHexes(PROBED.map(probeCss), gallery);
		this.resolved = Object.fromEntries(PROBED.map((k, i) => [k, hexes[i]]));
	}

	/** A text colour's contrast with its background, as drawn; null when it hasn't one. */
	contrast(key: string, on: string | undefined): number | null {
		const fg = this.resolved[key];
		const bg = on && this.resolved[on];
		const base = this.resolved['bg-base'];
		if (!fg || !bg || !base) return null;
		const ground = over(base, this.side === 'light' ? '#ffffff' : '#000000');
		const under = over(bg, ground);
		return contrast(over(fg, under), under);
	}
}
