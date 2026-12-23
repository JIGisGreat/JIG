/* The design system's own declarations, read from the page's style sheets once, for drawing an
   element in a theme other than the window's (`themeStyle`, ./theme-css.ts). A variable made of
   others (`--space-lg`, `--colour-text-link`) is worked out where it's declared, so one
   redeclared on an element is made of that element's; the window's theme (`#jig-theme`) and
   anything that isn't the design system's root or one of its sides are left out. */

import type { DesignBase } from './theme-css.ts';
import { DEFAULT_PALETTES, DEFAULT_TOKENS } from './theme-keys.ts';

const LIGHT = ':root, :root[data-theme="light"]';
const DARK = ':root[data-theme="dark"]';

let read: DesignBase | null = null;

/** Whether a root variable is one a gallery declares again: a role's shades, a token, or made of
    other variables. */
function wanted(name: string, value: string): boolean {
	if (value.includes('var(')) return true;
	if (name.slice(2) in DEFAULT_TOKENS) return true;
	const role = name.match(/^--primitive-([a-z]+)-\d+$/)?.[1];
	return !!role && role in DEFAULT_PALETTES;
}

function declarations(style: CSSStyleDeclaration, keep: (name: string, value: string) => boolean): [string, string][] {
	const out: [string, string][] = [];
	for (let i = 0; i < style.length; i++) {
		const name = style[i];
		if (!name.startsWith('--')) continue;
		const value = style.getPropertyValue(name).trim();
		if (keep(name, value)) out.push([name, value]);
	}
	return out;
}

/** The design system's root declarations and each side's, read the first time they're asked for. */
export function designBase(): DesignBase {
	if (read) return read;
	const base: DesignBase = { root: [], light: [], dark: [] };
	const stack: CSSRule[] = [];
	for (const sheet of document.styleSheets) {
		if ((sheet.ownerNode as Element | null)?.id === 'jig-theme') continue;
		try {
			stack.push(...sheet.cssRules);
		} catch {
			/* another origin's: not the design system's */
		}
	}
	// Walked with a stack: imports and layers hold rules of their own. A media rule's are another
	// side's than the one asked for, so they're left out.
	while (stack.length) {
		const rule = stack.pop()!;
		if (rule instanceof CSSImportRule) {
			if (rule.styleSheet) stack.push(...rule.styleSheet.cssRules);
		} else if (rule instanceof CSSLayerBlockRule || rule instanceof CSSSupportsRule) {
			stack.push(...rule.cssRules);
		} else if (rule instanceof CSSStyleRule) {
			const selector = rule.selectorText.replace(/\s+/g, ' ').trim();
			if (selector === ':root') base.root.unshift(...declarations(rule.style, wanted));
			else if (selector === LIGHT) base.light.unshift(...declarations(rule.style, () => true));
			else if (selector === DARK) base.dark.unshift(...declarations(rule.style, () => true));
		}
	}
	read = base;
	return base;
}
