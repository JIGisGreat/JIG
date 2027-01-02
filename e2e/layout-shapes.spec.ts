/* What print needs (docs/editors/layout-editor/components/display.md#shapes): Shapes on a page, a
   rectangle, an ellipse and a line with arrows, drawn from their properties and changed in the
   sidebar; and a Text in pixels, in the middle of its box (F28e). */

import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

test('Shapes and a Text in pixels on a page, drawn and changed (F28e)', async ({ page }) => {
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'page', name: 'Poster', page: { w: 600, h: 400 },
			components: [
				{ id: 'band', type: 'shape', props: { colour: s('#336699'), outline: s('error'), thickness: s(4), dashes: s('dashed'), corners: s(12), opacity: s(50) }, box: { x: 0, y: 0, w: 600, h: 120 } },
				{ id: 'arrow', type: 'shape', props: { kind: s('line'), colour: s('text'), thickness: s(3), arrows: s('both') }, box: { x: 40, y: 200, w: 300, h: 20 } },
				{ id: 'title', type: 'text', props: { text: s('Big'), size: s('custom'), custom_size: s(72), vertical_align: s('middle') }, box: { x: 40, y: 260, w: 400, h: 120 } }
			]
		}
	});
	const { id } = (await made.json()) as { id: string };
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Poster' }).click();
	await expect(page.locator('.pc-page')).toBeVisible();

	// The band: its fill, a dashed outline, rounded and half seen through.
	const band = page.locator('.pc-box[data-root="band"] .shape');
	await expect(band).toHaveCSS('background-color', 'rgb(51, 102, 153)');
	await expect(band).toHaveCSS('border-top-style', 'dashed');
	await expect(band).toHaveCSS('border-top-width', '4px');
	await expect(band).toHaveCSS('border-top-left-radius', '12px');
	await expect(band).toHaveCSS('opacity', '0.5');

	// The line, measured, with a head at each end.
	const arrow = page.locator('.pc-box[data-root="arrow"]');
	await expect(arrow.locator('line')).toHaveAttribute('y1', '10');
	await expect(arrow.locator('polygon')).toHaveCount(2);

	// The Text at 72 pixels, in the middle of its box.
	const title = page.locator('.pc-box[data-root="title"] .wn-text');
	await expect(title).toHaveCSS('font-size', '72px');
	await expect(title).toHaveCSS('justify-content', 'center');

	// Made an ellipse in the sidebar: its corners are its own, and it saves.
	await page.locator('.pc-box[data-root="band"]').click();
	await page.getByRole('combobox', { name: /^Shape\b/ }).click();
	await page.getByRole('option', { name: 'Ellipse' }).click();
	await expect(band).toHaveCSS('border-top-left-radius', '50%');
	await expect(page.getByText('Corners', { exact: true })).toHaveCount(0);
	await page.getByRole('button', { name: 'Save', exact: true }).first().click();
	await expect.poll(async () => {
		const got = (await (await page.request.get(`/api/layouts/${id}`)).json()) as { components: { id: string; props: Record<string, { value: unknown }> }[] };
		return got.components.find((c) => c.id === 'band')?.props.kind?.value;
	}).toBe('ellipse');
});
