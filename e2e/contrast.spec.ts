/* Small grey text reads at 4.5:1 or more in every built-in theme and side (docs/library/themes.md):
   a record editor's Saved on its header, and the top bar's menus and the tabs not shown. Each is
   measured against what's drawn behind it, see-through grounds laid over what's under them. */

import { expect, make, openLayout, test } from './fixtures.ts';

const THEMES = ['jig-default', 'jig-classic', 'slate', 'warm', 'high-contrast'];

test('grey text on the header and the top bar reads at 4.5:1 in every built-in theme and side (QA-150)', async ({ page }) => {
	await openLayout(page);
	await make(page, 'Automation');
	await expect(page.locator('.ah-saved').first()).toBeVisible();
	const found: string[] = [];
	for (const theme of THEMES) {
		for (const side of ['light', 'dark']) {
			const ratios = await page.evaluate(async ({ theme, side }) => {
				const { contrast, over } = await import('/src/lib/utils/contrast.ts');
				const { cssHex } = await import('/src/lib/utils/css_colour.ts');
				const { appearance } = await import('/src/lib/app/appearance.svelte.ts');
				appearance.theme_id = theme === 'jig-default' ? null : theme;
				appearance.theme = side as 'light' | 'dark';
				await new Promise((done) => setTimeout(done, 400));
				// What's drawn behind an element: its ancestors' grounds, each over the one under it.
				const ground = (el: Element) => {
					const layers: string[] = [];
					for (let at: Element | null = el; at; at = at.parentElement) {
						const bg = getComputedStyle(at).backgroundColor;
						if (bg && bg !== 'rgba(0, 0, 0, 0)' && bg !== 'transparent') layers.push(cssHex(bg));
					}
					let shown = side === 'dark' ? '#000000' : '#ffffff';
					for (const layer of layers.reverse()) shown = over(layer, shown);
					return shown;
				};
				const ratio = (el: Element | null) => {
					if (!el) return 0;
					const bg = ground(el);
					return contrast(over(cssHex(getComputedStyle(el).color), bg), bg);
				};
				const bar = document.querySelector('[role="toolbar"][aria-label="Top bar"]')!;
				return {
					saved: ratio(document.querySelector('.ah-saved')),
					menu: Math.min(...[...bar.querySelectorAll('.tb-menus button')].map(ratio)),
					tab: ratio(bar.querySelector('.tb-tab:not(.is-active)'))
				};
			}, { theme, side });
			for (const [what, value] of Object.entries(ratios)) {
				if (value < 4.5) found.push(`${theme} ${side} ${what}: ${value.toFixed(2)}`);
			}
		}
	}
	expect(found).toEqual([]);
});

test('the focus ring is solid, on the Preferences search too, and High Contrast’s is stronger on both sides (QA-148)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: /^Preferences…/ }).click();
	const search = page.getByRole('searchbox', { name: 'Search Preferences' });
	await expect(search).toBeFocused();
	const ring = (theme: string, side: string) => search.evaluate(async (el, { theme, side }) => {
		const { contrast } = await import('/src/lib/utils/contrast.ts');
		const { cssHex } = await import('/src/lib/utils/css_colour.ts');
		const { appearance } = await import('/src/lib/app/appearance.svelte.ts');
		appearance.theme_id = theme === 'jig-default' ? null : theme;
		appearance.theme = side as 'light' | 'dark';
		await new Promise((done) => setTimeout(done, 400));
		const shadow = getComputedStyle(el.closest('.field-wrap')!).boxShadow;
		// The solid ring is the first shadow: its colour, then "0px 0px 0px 2px".
		const solid = /^(.+?\)) 0px 0px 0px 2px/.exec(shadow)?.[1] ?? '';
		const ground = getComputedStyle(el.closest('.modal-panel')!).backgroundColor;
		return { colour: solid && cssHex(solid), against: solid ? contrast(cssHex(solid), cssHex(ground)) : 0 };
	}, { theme, side });
	for (const side of ['light', 'dark']) {
		const plain = await ring('jig-default', side);
		const strong = await ring('high-contrast', side);
		expect(plain.against, `default ${side}`).toBeGreaterThanOrEqual(3);
		expect(strong.colour, side).not.toBe(plain.colour);
		expect(strong.against, `high contrast ${side}`).toBeGreaterThan(plain.against);
	}
});
