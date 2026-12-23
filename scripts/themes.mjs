/* What a theme sets (docs/library/themes.md#what-a-theme-sets), checked against the design
   system's CSS (src/lib/styles/) so none is missed: every role has a palette row, every semantic
   colour a row with its light and dark values as the CSS has them, every token a row with its
   value or a Not set pattern, and the dark side's three blocks the light side's colours. The
   engine's table of them (`engine/jig/themes/keys.json`), which checks a theme as it's set, is
   held to the doc's rows, its palettes to the primitives' files, and the Theme Editor's fields
   (`theme-fields.ts`) to it. Each kind of control's colours and roundness are held the same way,
   its row under Controls to the engine's table and both to `colours/controls.css` and
   `tokens/controls.css`. `checks.mjs` asks
   `themeProblems()`. */

import { readFileSync, readdirSync } from 'node:fs';

const DOC = 'docs/library/themes.md';
const STYLES = 'src/lib/styles';
const SEMANTIC = `${STYLES}/colours/semantic`;
const KEYS = 'engine/jig/themes/keys.json';
const FIELDS = 'src/lib/editors/theme/theme-fields.ts';

const read = (file) => readFileSync(file, 'utf8');

/** Each `--name: value;` in some CSS, in order. */
const declarations = (css) =>
	[...css.replace(/\/\*[\s\S]*?\*\//g, '').matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)].map((m) => [m[1], m[2].trim().replace(/\s+/g, ' ')]);

/** The doc's rows under each `###` heading of What a theme sets: its first cell's backticked
    names, and its other cells' first backticked value. */
function docRows() {
	const text = read(DOC);
	const start = text.indexOf('\n## What a theme sets');
	const end = text.indexOf('\n## ', start + 1);
	const rows = { palettes: [], colours: [], tokens: [], controls: [], 'not set': [] };
	let section = '';
	for (const line of text.slice(start, end).split('\n')) {
		const h = line.match(/^### (.+)/);
		if (h) section = h[1].toLowerCase();
		const cells = line.startsWith('| `') ? line.split(' | ') : null;
		if (!cells || !rows[section]) continue;
		const tick = (c) => c?.match(/`([^`]+)`/)?.[1];
		rows[section].push({ names: [...cells[0].matchAll(/`([^`]+)`/g)].map((m) => m[1]), values: cells.slice(1).map(tick) });
	}
	return rows;
}

/** A colour's CSS as the doc writes it: a shade, at an opacity, or the hex behind a chart's. */
function shade(css, hexes) {
	const mix = css.match(/^color-mix\(in srgb, (.+) calc\(var\(--opacity-(\d+)\) \* 100%\), transparent\)$/);
	if (mix) return `${shade(mix[1], hexes)}/${mix[2]}`;
	if (css === 'var(--colour-primary)') return 'primary-500';
	const chart = css.match(/^var\((--primitive-chart-[\w-]+)\)$/);
	if (chart) return hexes.get(chart[1]);
	return css.match(/^var\(--primitive-([a-z]+-\d+)\)$/)?.[1] ?? css;
}

/** A token's CSS as the doc writes it: a number, a factor's ratio, a family list, a shadow. */
function tokenValue(css, scales) {
	if (/^var\(--scale-/.test(css)) return scales.get(css.slice(4, -1));
	if (/^-?[\d.]+(rem|px)?$/.test(css)) return String(parseFloat(css));
	const shadow = css.match(/^(inset )?(-?\d+)p?x? (-?\d+)p?x? (-?\d+)p?x?(?: (-?\d+)px)? var\(--colour-bg-shadow\)$/);
	if (shadow) {
		const parts = [['x', shadow[2]], ['y', shadow[3]], ['blur', shadow[4]], ['spread', shadow[5]]];
		return JSON.stringify(Object.fromEntries(parts.filter(([, v]) => v && Number(v)).map(([k, v]) => [k, Number(v)])));
	}
	const families = css.split(',').map((f) => f.trim().replace(/^"|"$/g, ''));
	if (families.length > 1 && /^(sans-serif|serif|monospace)$/.test(families.at(-1))) return JSON.stringify(families.slice(0, -1));
	return css;
}

const glob = (pattern) => new RegExp(`^${pattern.replace(/[.+?^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*')}$`);

/** What's out of step between the doc's tables and the CSS. */
export function themeProblems() {
	const found = [];
	const say = (what) => found.push(`${DOC}  themes: ${what}`);
	const rows = docRows();

	// Palettes: a row for each role the semantic folder maps, and neutral.
	const roles = readdirSync(SEMANTIC).filter((f) => f.endsWith('.css') && !/^(_|light|dark)/.test(f)).map((f) => f.replace('.css', ''));
	const palettes = new Map(rows.palettes.map((r) => [r.names[0], r.values[0]]));
	for (const role of roles) {
		const first = declarations(read(`${SEMANTIC}/${role}.css`))[0]?.[1];
		const is = first?.match(/--primitive-([a-z]+)-50\)/)?.[1];
		if (!palettes.has(role)) say(`the role \`${role}\` (${SEMANTIC}/${role}.css) has no row under Palettes.`);
		else if (palettes.get(role) !== is) say(`\`${role}\`'s JIG Default is \`${palettes.get(role)}\`, but the CSS's is \`${is}\`.`);
	}
	for (const name of palettes.keys())
		if (name !== 'neutral' && !roles.includes(name)) say(`Palettes' \`${name}\` isn't a role in ${SEMANTIC}.`);

	// Colours: light.css's, and dark.css's three blocks the same.
	const hexes = new Map(declarations(read(`${STYLES}/colours/primitives/chart.css`)));
	const light = declarations(read(`${SEMANTIC}/light.css`));
	const darkCss = read(`${SEMANTIC}/dark.css`);
	const [own, media, picked] = [darkCss.indexOf(':root {'), darkCss.indexOf('@media'), darkCss.indexOf(':root[data-theme="dark"]')];
	const darkOwn = new Map(declarations(darkCss.slice(own, media)).map(([n, v]) => [n.replace(/-dark$/, ''), v]));
	const lightNames = light.map(([n]) => n).sort().join();
	for (const [label, block] of [['its own values', [...darkOwn.keys()]], ['the system\'s dark block', declarations(darkCss.slice(media, picked)).map(([n]) => n)], ['the `data-theme="dark"` block', declarations(darkCss.slice(picked)).map(([n]) => n)]]) {
		const missing = light.map(([n]) => n).filter((n) => !block.includes(n));
		const extra = block.filter((n) => !lightNames.split(',').includes(n));
		if (missing.length || extra.length)
			found.push(`${SEMANTIC}/dark.css  themes: ${label}: ${missing.length ? `without ${missing.join(', ')}` : ''}${missing.length && extra.length ? ' and ' : ''}${extra.length ? `with ${extra.join(', ')}, which light.css hasn't` : ''}.`);
	}
	const colours = new Map(rows.colours.map((r) => [r.names[0], r.values]));
	const notSet = rows['not set'].flatMap((r) => r.names);
	for (const [name, value] of light) {
		const key = name.replace(/^--colour-/, '');
		if (key === name) {
			if (!notSet.some((p) => glob(p).test(name))) say(`\`${name}\` (light.css) is neither a colour nor under Not set.`);
			continue;
		}
		const row = colours.get(key);
		if (!row) { say(`the colour \`${key}\` has no row.`); continue; }
		const want = [shade(value, hexes), shade(darkOwn.get(name) ?? '', hexes)];
		['Light', 'Dark'].forEach((side, i) => {
			if (row[i] !== want[i]) say(`\`${key}\`'s ${side} is \`${row[i]}\`, but the CSS's is \`${want[i]}\`.`);
		});
	}
	for (const key of colours.keys())
		if (!light.some(([n]) => n === `--colour-${key}`)) say(`the colour \`${key}\` isn't in ${SEMANTIC}/light.css.`);

	// Tokens: each set, with its value, or matched by Not set.
	const tokenCss = readdirSync(`${STYLES}/tokens`).filter((f) => f.endsWith('.css')).flatMap((f) => declarations(read(`${STYLES}/tokens/${f}`)));
	const all = new Map(tokenCss);
	const scales = new Map(tokenCss.filter(([n]) => n.startsWith('--scale-')));
	const tokens = new Map(rows.tokens.map((r) => [`--${r.names[0]}`, r.values[0]]));
	for (const [name, value] of tokens) {
		if (!all.has(name)) { say(`the token \`${name.slice(2)}\` isn't in ${STYLES}/tokens.`); continue; }
		const css = all.get(name).replace(/^var\((--[\w-]+)\)$/, (m, to) => (to.startsWith('--scale-') ? m : all.get(to) ?? m));
		const want = tokenValue(css, scales);
		if (value?.replace(/([:,])\s+/g, '$1') !== want) say(`\`${name.slice(2)}\`'s JIG Default is \`${value}\`, but the CSS's is \`${want}\`.`);
	}
	const left = [...all.keys()].filter((n) => !tokens.has(n) && !n.endsWith('-roundness'));
	for (const name of left)
		if (!notSet.some((p) => glob(p).test(name))) say(`the token \`${name}\` is neither under Tokens nor under Not set.`);
	for (const pattern of notSet)
		if (![...left, ...light.map(([n]) => n)].some((n) => glob(pattern).test(n))) say(`Not set's \`${pattern}\` matches nothing in the CSS.`);
	found.push(...keyProblems(rows), ...controlProblems(rows, all));
	return found;
}

/** A kind of control's parts, in the order the doc's columns have them. */
const PARTS = ['outline', 'inner', 'inner-selected', 'item', 'text', 'text-selected'];

/** A kind's colour as the CSS declares it, as the doc writes it: another followed, at an
    opacity, or hex. */
const followed = (css) => {
	const mix = css.match(/^color-mix\(in srgb, var\(--colour-([\w-]+)\) (\d+)%, transparent\)$/);
	if (mix) return `@${mix[1]}/${mix[2]}`;
	return css.match(/^var\(--colour-([\w-]+)\)$/)?.[1]?.replace(/^/, '@') ?? css;
};

/** What's out of step between Controls' rows, the engine's table and the controls' CSS. */
function controlProblems(rows, tokens) {
	const out = [];
	const { widgets, unrounded } = JSON.parse(read(KEYS));
	const doc = new Map(rows.controls.map((r) => [r.names[0], Object.fromEntries(PARTS.map((p, i) => [p, r.values[i]]).filter(([, v]) => v))]));
	for (const [kind, parts] of doc)
		if (JSON.stringify(parts) !== JSON.stringify(widgets[kind] ?? null)) out.push(`${KEYS}  themes: the kind \`${kind}\` is \`${JSON.stringify(widgets[kind])}\`, but the doc's is \`${JSON.stringify(parts)}\`.`);
	for (const kind of Object.keys(widgets)) if (!doc.has(kind)) out.push(`${KEYS}  themes: the kind \`${kind}\` has no row under Controls in ${DOC}.`);
	const css = new Map(declarations(read(`${STYLES}/colours/controls.css`)));
	const want = new Map(Object.entries(widgets).flatMap(([kind, parts]) => Object.entries(parts).map(([p, v]) => [`--colour-${kind}-${p}`, v])));
	for (const [name, v] of want)
		if (!css.has(name)) out.push(`${STYLES}/colours/controls.css  themes: \`${name}\` isn't declared.`);
		else if (followed(css.get(name)) !== v) out.push(`${STYLES}/colours/controls.css  themes: \`${name}\` is \`${css.get(name)}\`, but the engine's is \`${v}\`.`);
	for (const name of css.keys()) if (!want.has(name)) out.push(`${STYLES}/colours/controls.css  themes: \`${name}\` isn't a kind's part in ${KEYS}.`);
	const round = [...tokens.keys()].filter((n) => n.endsWith('-roundness'));
	for (const kind of Object.keys(widgets).filter((k) => !unrounded.includes(k)))
		if (tokens.get(`--${kind}-roundness`) !== '1') out.push(`${STYLES}/tokens/controls.css  themes: \`--${kind}-roundness\` isn't declared as 1.`);
	for (const name of round) if (!Object.keys(widgets).filter((k) => !unrounded.includes(k)).includes(name.slice(2, -'-roundness'.length))) out.push(`${STYLES}/tokens/controls.css  themes: \`${name}\` isn't a kind's in ${KEYS}.`);
	return out;
}

/** What's out of step between the engine's table and the doc's rows. */
function keyProblems(rows) {
	const keys = JSON.parse(read(KEYS));
	const out = [];
	const same = (what, doc, engine) => {
		for (const [k, v] of doc) if (JSON.stringify(engine.get(k)) !== JSON.stringify(v)) out.push(`${KEYS}  themes: ${what} \`${k}\` is \`${JSON.stringify(engine.get(k))}\`, but the doc's is \`${JSON.stringify(v)}\`.`);
		for (const k of engine.keys()) if (!doc.has(k)) out.push(`${KEYS}  themes: ${what} \`${k}\` has no row in ${DOC}.`);
	};
	const parsed = (v) => { try { return JSON.parse(v); } catch { return v; } };
	same('the palette', new Map(rows.palettes.map((r) => [r.names[0], r.values[0]])), new Map(Object.entries(keys.palettes)));
	same('the colour', new Map(rows.colours.map((r) => [r.names[0], r.values.slice(0, 2)])), new Map(Object.entries(keys.colours)));
	same('the token', new Map(rows.tokens.map((r) => [r.names[0], parsed(r.values[0])])), new Map(Object.entries(keys.tokens)));
	const files = readdirSync(`${STYLES}/colours/primitives`).filter((f) => /^[a-z]+\.css$/.test(f) && f !== 'chart.css').map((f) => f.slice(0, -4)).sort();
	if (JSON.stringify([...keys.shades].sort()) !== JSON.stringify(files)) out.push(`${KEYS}  themes: its shades aren't the palettes in ${STYLES}/colours/primitives (${files.join(', ')}).`);
	out.push(...fieldProblems(keys));
	return out;
}

/** What's out of step between the engine's table and the Theme Editor's fields: each key a field,
    each field a key. */
function fieldProblems(keys) {
	const text = read(FIELDS);
	const fields = new Set([...text.matchAll(/\bf\('([a-z0-9-]+)'/g)].map((m) => m[1]));
	for (const m of text.matchAll(/\bfeedback\('([a-z]+)'/g)) for (const end of ['', '-subtle', '-text']) fields.add(`feedback-${m[1]}${end}`);
	for (const m of text.matchAll(/\bkind\('([a-z-]+)'/g))
		for (const part of [...Object.keys(keys.widgets[m[1]] ?? { unknown: 1 }), ...(keys.unrounded.includes(m[1]) ? [] : ['roundness'])]) fields.add(`${m[1]}-${part}`);
	const kinds = Object.entries(keys.widgets).flatMap(([kind, parts]) => [...Object.keys(parts), ...(keys.unrounded.includes(kind) ? [] : ['roundness'])].map((p) => `${kind}-${p}`));
	const want = new Set([...Object.keys(keys.palettes), ...Object.keys(keys.colours), ...Object.keys(keys.tokens), ...kinds]);
	return [
		...[...want].filter((k) => !fields.has(k)).map((k) => `${FIELDS}  themes: \`${k}\` (${KEYS}) has no field in the Theme Editor.`),
		...[...fields].filter((k) => !want.has(k)).map((k) => `${FIELDS}  themes: the field \`${k}\` isn't a key in ${KEYS}.`)
	];
}
