/* A widget's Text (docs/editors/layout-editor/components/text.md#text-and-headings): the type scale, Weight, Font,
   styles, Transform, Line Height, Letter Spacing and Justify from the design system's tokens (E53).
   An older widget's Bold read as a Weight is the engine's tests' (test_widgets.py). */

import { expect, openLayout, test } from './fixtures.ts';

test('styles a Text from the design system’s type tokens (E53)', async ({ page }) => {
	const s = (value: unknown) => ({ kind: 'static', value });
	await page.request.post('/api/layouts', {
		data: {
			name: 'Typed',
			components: [
				{
					id: 't', type: 'text',
					props: {
						text: s('Styled text'), size: s('2xl'), weight: s('black'), font: s('mono'), italic: s(true),
						underline: s(true), strikethrough: s(true), transform: s('uppercase'), line_height: s('loose'),
						letter_spacing: s('widest'), align: s('justify')
					}
				},
				{ id: 'plain', type: 'text' }
			]
		}
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Typed' }).click();

	const text = (id: string) => page.locator(`[data-wc="${id}"] .wn-text`);
	// The token each resolves to, read where the text is.
	const token = (id: string, name: string) =>
		text(id).evaluate((el, n) => getComputedStyle(el).getPropertyValue(n).trim(), name);

	const t = text('t');
	await expect(t).toHaveCSS('font-weight', '900');
	await expect(t).toHaveCSS('font-style', 'italic');
	await expect(t).toHaveCSS('text-transform', 'uppercase');
	await expect(t).toHaveCSS('text-align', 'justify');
	await expect(t).toHaveCSS('text-decoration-line', 'underline line-through');
	await expect(t).toHaveCSS('font-family', await token('t', '--font-family-mono'));
	const size = parseFloat(await t.evaluate((el) => getComputedStyle(el).fontSize));
	expect(parseFloat(await t.evaluate((el) => getComputedStyle(el).lineHeight))).toBeCloseTo(size * 2, 0);
	expect(parseFloat(await t.evaluate((el) => getComputedStyle(el).letterSpacing))).toBeCloseTo(size * 0.25, 0);
	// Without settings: SM, Regular, the body font.
	await expect(text('plain')).toHaveCSS('font-weight', '400');
	expect(parseFloat(await text('plain').evaluate((el) => getComputedStyle(el).fontSize))).toBeLessThan(size);

	// The sidebar offers them, and Align's Justify.
	await page.getByRole('tree', { name: 'Components' }).getByRole('treeitem', { name: /^Text/ }).first().click();
	const sidebar = page.locator('.cp');
	for (const name of ['Size: 2XL', 'Weight: Black', 'Font: Mono', 'Transform: Uppercase', 'Line Height: Loose', 'Letter Spacing: Widest', 'Align: Justify']) {
		await expect(sidebar.getByRole('combobox', { name })).toBeVisible();
	}
	await expect(sidebar.getByText('Bold', { exact: true })).toHaveCount(0);
});
