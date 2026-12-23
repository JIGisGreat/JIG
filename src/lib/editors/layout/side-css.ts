/* A site drawn on both sides of its theme (docs/library/sites/publishing-basics.md#light-and-dark):
   its pages' theme as one stylesheet with both, the light side unless the reader's system asks for
   dark, and either side once the reader has chosen it with a Theme Switch, which sets `data-side`
   on <html> (engine/jig/sites/sides.js). Without the page, so `npm run test:editor` runs it
   (./side-css.test.ts). */

/** The theme's style on each side (`light`, `dark`: declarations, as `pageLook` gives them) put on
    `selector`, the reader's choice over their system's. */
export function sidesCss(selector: string, light: string, dark: string): string {
	return [
		`${selector} { ${light} }`,
		`@media (prefers-color-scheme: dark) { html:not([data-side="light"]) ${selector} { ${dark} } }`,
		`html[data-side="dark"] ${selector} { ${dark} }`
	].join('\n');
}
