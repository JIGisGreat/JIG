/* A theme as CSS (./theme-css.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { colourCss, themeCss, themeStyle, tokenCss } from './theme-css.ts';

test('a colour is a shade, a shade at an opacity, or hex; nothing else is written (268d)', () => {
	assert.equal(colourCss('slate-300'), 'var(--primitive-slate-300)');
	assert.equal(colourCss('neutral-900/50'), 'color-mix(in srgb, var(--primitive-neutral-900) 50%, transparent)');
	assert.equal(colourCss('#0B6E79'), '#0B6E79');
	for (const bad of ['red; } body { x: y', 'slate-300/101', '#12', 'var(--x)', 5, null]) assert.equal(colourCss(bad), null);
});

test('tokens are written in their units, a font family quoted with its generic family after (268d)', () => {
	assert.equal(tokenCss('radius-base', 0.375), '0.375rem');
	assert.equal(tokenCss('space-factor', 1.5), '1.5');
	assert.equal(tokenCss('border-width-md', 3), '3px');
	assert.equal(tokenCss('font-family-body', ['Inter', 'Tahoma']), '"Inter", "Tahoma", sans-serif');
	assert.equal(tokenCss('font-family-mono', 'Fira Code, Courier New'), '"Fira Code", "Courier New", monospace');
	assert.equal(tokenCss('shadow-md', { y: 3, blur: 6 }), '0px 3px 6px 0px var(--colour-bg-shadow)');
	assert.equal(tokenCss('shadow-inner', { y: 1 }), 'inset 0px 1px 0px 0px var(--colour-bg-shadow)');
	assert.equal(tokenCss('font-family-body', ['Inter"; } *{']), null);
	assert.equal(tokenCss('radius-base', '1rem; margin: 0'), null);
	assert.equal(tokenCss('shadow-md', { y: 'x' }), null);
});

test('a theme setting nothing is no CSS; one setting the light side puts the dark side back (268d)', () => {
	assert.equal(themeCss({}), '');
	const css = themeCss({
		palettes: { primary: 'teal', neutral: 'neutral' },
		light: { 'text-link': '#0B6E79' },
		dark: { 'bg-base': 'slate-950' },
		tokens: { 'radius-base': 0.5 }
	});
	assert.match(css, /--primitive-primary-50: var\(--primitive-teal-50\);/);
	assert.match(css, /--primitive-primary-950: var\(--primitive-teal-950\);/);
	// The Neutral palette's own greys, named apart from the role's.
	assert.match(css, /--primitive-neutral-500: var\(--primitive-neutral-palette-500\);/);
	assert.match(css, /--radius-base: 0.5rem;/);
	assert.match(css, /--colour-bg-base-dark: var\(--primitive-slate-950\);/);
	assert.match(css, /:root:root, :root:root\[data-theme="light"\] \{\n\t--colour-text-link: #0B6E79;/);
	assert.match(css, /@media \(prefers-color-scheme: dark\) \{\n:root:root:not\(\[data-theme="light"\]\) \{\n\t--colour-text-link: var\(--colour-text-link-dark\);/);
	assert.match(css, /:root:root\[data-theme="dark"\] \{\n\t--colour-text-link: var\(--colour-text-link-dark\);/);
});

test("a key or palette that isn't a name is left out (268d)", () => {
	assert.equal(themeCss({ palettes: { 'primary}': 'teal', accent: 'teal)' }, light: { 'a;b': 'slate-50' } }), '');
});

test("a theme on one element: the design system's own again, then the theme's, on the side asked for (268d)", () => {
	const base = {
		root: [['--space-lg', 'calc(var(--space-md) * var(--space-factor))'], ['--primitive-primary-500', 'var(--primitive-indigo-500)']] as [string, string][],
		light: [['--colour-text-link', 'var(--primitive-primary-500)']] as [string, string][],
		dark: [['--colour-text-link', 'var(--colour-text-link-dark)']] as [string, string][]
	};
	const theme = { palettes: { primary: 'teal' }, light: { 'text-link': '#0B6E79' }, dark: { 'text-link': 'teal-300' } };
	const light = themeStyle(theme, 'light', base);
	assert.ok(light.startsWith('--space-lg: calc(var(--space-md) * var(--space-factor)); --primitive-primary-500: var(--primitive-indigo-500);'));
	assert.ok(light.indexOf('--primitive-primary-500: var(--primitive-teal-500);') > light.indexOf('var(--primitive-indigo-500)'));
	assert.match(light, /--colour-text-link: #0B6E79; color-scheme: light;$/);
	const dark = themeStyle(theme, 'dark', base);
	assert.match(dark, /--colour-text-link: var\(--colour-text-link-dark\);.*--colour-text-link-dark: var\(--primitive-teal-300\);/);
	assert.doesNotMatch(dark, /#0B6E79/);
	assert.match(dark, /color-scheme: dark;$/);
});

test("a kind of control's colour follows another, and is put on each side as it's set (268d)", () => {
	assert.equal(colourCss('@bg-surface', 'field-inner'), 'var(--colour-bg-surface)');
	assert.equal(colourCss('@primary/45', 'number-item'), 'color-mix(in srgb, var(--colour-primary) 45%, transparent)');
	// Only a kind's follows, and only one of the design system's own, so nothing follows itself.
	for (const [v, key] of [['@bg-surface', 'bg-base'], ['@field-outline', 'field-inner'], ['@bg-nope', 'field-inner'], ['@bg-base/101', 'field-inner']])
		assert.equal(colourCss(v, key), null);
	assert.equal(tokenCss('button-roundness', 2), '2');
	assert.equal(tokenCss('button-roundness', -1), null);

	const css = themeCss({ light: { 'field-inner': '@bg-base', 'button-text': 'slate-900' }, dark: { 'button-text': 'slate-100' } });
	assert.match(css, /\[data-theme="light"\] \{\n\t--colour-field-inner: var\(--colour-bg-base\);\n\t--colour-button-text: var\(--primitive-slate-900\);/);
	// The dark side: the light one put back to JIG Default's, or the theme's own dark one.
	assert.match(css, /:root:root\[data-theme="dark"\] \{\n\t--colour-field-inner: var\(--colour-bg-surface\);\n\t--colour-button-text: var\(--primitive-slate-100\);\n\}/);
	assert.doesNotMatch(css, /-dark/);

	const base = { root: [], light: [], dark: [] };
	const dark = themeStyle({ light: { 'field-inner': '@bg-base' }, dark: { 'button-text': 'slate-100' } }, 'dark', base);
	assert.equal(dark, '--colour-field-inner: var(--colour-bg-surface); --colour-button-text: var(--primitive-slate-100); color-scheme: dark;');
});
