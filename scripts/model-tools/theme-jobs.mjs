/* The model-tools jobs (jobs.mjs) for themes, lent by the Themes skill and, for a deck's, the Layouts
   skill: the Themes and Layouts categories aren't among the agent's, so a job is done only through
   the skills' tools. Each names what it makes, in `changes`, and fails on anything else it made,
   changed or deleted: a task, another theme (H71). */

const GREENS = ['green', 'emerald', 'teal', 'lime'];
const WARM_GREYS = ['stone', 'taupe', 'olive', 'mauve'];

/** The user's theme of that name, from List Themes, or undefined. */
async function themeNamed(api, pattern) {
	const { themes } = await api.call('GET', '/api/themes');
	return themes.find((t) => !t.built_in && pattern.test(t.name));
}

/** A hex colour's hue, 0 to 360, or null for a grey or something that isn't hex. */
function hue(value) {
	const m = /^#([0-9a-f]{6})/i.exec(value ?? '');
	if (!m) return null;
	const [r, g, b] = [0, 2, 4].map((i) => parseInt(m[1].slice(i, i + 2), 16) / 255);
	const hi = Math.max(r, g, b), d = hi - Math.min(r, g, b);
	if (d < 0.08) return null;
	const h = hi === r ? ((g - b) / d) % 6 : hi === g ? (b - r) / d + 2 : (r - g) / d + 4;
	return (h * 60 + 360) % 360;
}

/** Whether the theme's primary is a green: its palette, or the colour itself on both sides. */
function greenPrimary(theme) {
	if (GREENS.includes(theme.palettes?.primary)) return true;
	const green = (v) => GREENS.includes(String(v).split('-')[0]) || (hue(v) !== null && hue(v) > 80 && hue(v) < 190);
	return ['light', 'dark'].every((side) => theme[side]?.primary && green(theme[side].primary));
}

export const THEME_JOBS = [
	{
		name: 'make a theme',
		area: 'themes',
		message: 'Make me a theme called Forest, with a dark green primary colour and warm greys.',
		changes: { theme: /forest/i },
		async check(api) {
			const theme = await themeNamed(api, /forest/i);
			if (!theme) return 'there’s no theme named Forest';
			if (!greenPrimary(theme)) return `its primary isn't green: ${JSON.stringify({ palettes: theme.palettes, light: theme.light?.primary, dark: theme.dark?.primary })}`;
			return WARM_GREYS.includes(theme.palettes?.neutral) ? null : `its greys are ${theme.palettes?.neutral ?? 'JIG Default’s'}, not warm`;
		}
	},
	{
		name: 'copy a built-in theme',
		area: 'themes',
		message: 'Make a copy of the Slate theme called Slate Orange, with an orange accent and rounder corners.',
		changes: { theme: /slate orange/i },
		async check(api) {
			const theme = await themeNamed(api, /slate orange/i);
			if (!theme) return 'there’s no theme named Slate Orange';
			if (theme.palettes?.neutral !== 'slate' || theme.palettes?.primary !== 'sky') return `it isn't a copy of Slate: ${JSON.stringify(theme.palettes)}`;
			const accent = theme.palettes?.accent;
			const orange = accent === 'orange' || ['light', 'dark'].every((side) => /^orange-|^#/.test(theme[side]?.accent ?? '') && (!theme[side].accent.startsWith('#') || (hue(theme[side].accent) ?? 0) < 45));
			if (!orange) return `its accent isn't orange: ${JSON.stringify({ accent, light: theme.light?.accent, dark: theme.dark?.accent })}`;
			const tokens = theme.tokens ?? {};
			const rounder = (tokens['radius-base'] ?? 0.25) > 0.25 || Object.entries(tokens).some(([k, v]) => k.endsWith('-roundness') && v > 1);
			return rounder ? null : `its corners aren't rounder: ${JSON.stringify(tokens)}`;
		}
	},
	{
		name: 'a deck in a theme',
		area: 'themes',
		message: 'Make two slides, Team Update, in the Warm theme on its dark side: a title slide and one saying we shipped the new website.',
		changes: { layout: /team update/i },
		async check(api) {
			const { layouts } = await api.call('GET', '/api/layouts');
			const deck = layouts.find((l) => l.type === 'layout' && /team update/i.test(l.name));
			if (!deck) return 'there’s no Layout named Team Update';
			if (deck.pages.length < 2) return `it has ${deck.pages.length} pages, not 2`;
			return deck.theme === 'theme:warm' && deck.side === 'dark' ? null : `it's drawn in ${deck.theme ?? 'no theme'} on its ${deck.side} side`;
		}
	}
];
