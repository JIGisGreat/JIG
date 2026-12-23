/* The Layout Editor's components (docs/editors/layout-editor/layout-document.md): an Image's size
   and shape, an Icon, a Button's size and colour, and the Image Field bringing a picture from the
   computer (0210 2b39 5364). */

import { expect, openLayout, test } from './fixtures.ts';

const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=', 'base64');

test('sizes an Image and colours an Icon and a Button, and brings a picture in (0210 2b39 5364)', async ({ page }) => {
	await page.request.put('/api/files/raw?path=dot.png', { data: PNG, headers: { 'content-type': 'application/octet-stream' } });
	const s = (value: unknown) => ({ kind: 'static', value });
	await page.request.post('/api/layouts', {
		data: {
			name: 'Shown',
			components: [
				{ id: 'i', type: 'image', props: { src: s('dot.png'), max: s(120), ratio: s('16:9') } },
				{ id: 'j', type: 'image', props: { src: s('dot.png'), max: s(100), ratio: s('custom'), custom_ratio: s('1/2') } },
				{ id: 'n', type: 'icon', props: { icon: s('lucide:rocket'), size: s(40), colour: s('#ff0000') } },
				{ id: 'b', type: 'button', props: { label: s('Go'), size: s('lg'), colour: s('#00ff00'), stretch: s(true) } },
				{ id: 'f', type: 'imagefield', props: { label: s('Photo') } },
				{ id: 'c', type: 'column', props: { align: s('center') } },
				{ id: 'k', type: 'image', parent: 'c', props: { src: s('dot.png'), max: s(60), ratio: s('1:1') } }
			]
		}
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Shown' }).click();

	const img = page.locator('[data-wc="i"] img');
	// 120 pixels wide at most, 16:9.
	await expect.poll(async () => Math.round((await img.boundingBox())!.width)).toBe(120);
	expect(Math.round((await img.boundingBox())!.height)).toBe(Math.round((120 * 9) / 16));
	// A custom ratio, 1:2: 50 wide (the longer side, its height, is 100).
	const tall = (await page.locator('[data-wc="j"] img').boundingBox())!;
	expect([Math.round(tall.width), Math.round(tall.height)]).toEqual([50, 100]);
	// In a column aligned to the centre, a smaller picture is in the middle of it.
	const middle = (b: { x: number; width: number }) => Math.round(b.x + b.width / 2);
	const centred = (await page.locator('[data-wc="k"] img').boundingBox())!;
	expect(Math.round(centred.width)).toBe(60);
	expect(middle(centred)).toBe(middle((await page.locator('[data-wc="c"]').boundingBox())!));
	const icon = page.locator('[data-wc="n"] svg');
	await expect(icon).toHaveAttribute('width', '40px');
	const ink = (el: Element) => getComputedStyle(el).color;
	expect(await icon.evaluate(ink)).toBe('rgb(255, 0, 0)');
	const button = page.locator('[data-wc="b"] button');
	await expect(button).toHaveClass(/btn-lg/);
	await expect(button).toHaveCSS('background-color', 'rgb(0, 255, 0)');
	// Black reads better on green than white.
	expect(await button.evaluate(ink)).toBe('rgb(0, 0, 0)');
	// Fill Width: as wide as the widget's column.
	const column = (await page.locator('[data-wc="b"]').boundingBox())!;
	expect(Math.round((await button.boundingBox())!.width)).toBe(Math.round(column.width));

	// The Button's Icon is chosen with the icon picker, and its Colour offers the theme's or Custom.
	await page.getByRole('tree', { name: 'Components' }).getByRole('treeitem', { name: /^Button/ }).click();
	await page.getByRole('button', { name: 'Icon', exact: true }).click();
	const picker = page.locator('.popover-panel');
	await expect(picker.getByRole('searchbox').or(picker.getByPlaceholder(/Search/)).first()).toBeVisible();
	// Esc closes the picker alone: the Button stays selected, its fields shown (H84).
	await page.keyboard.press('Escape');
	await expect(picker).toHaveCount(0);
	await expect(page.getByRole('button', { name: 'Icon', exact: true })).toBeVisible();

	// Out of Edit mode, the Image Field brings a picture into Uploads, through its drop zone while
	// it has none, then its button, numbering the second.
	await page.getByRole('toolbar', { name: 'Layout Editor header' }).getByRole('button', { name: 'Edit', exact: true }).click();
	const field = page.locator('[data-wc="f"]');
	const file = { name: 'snap.png', mimeType: 'image/png', buffer: PNG };
	await field.getByRole('region', { name: 'File upload' }).locator('input[type="file"]').setInputFiles(file);
	await expect(field.getByText('snap.png')).toBeVisible();
	await expect(field.getByRole('region', { name: 'File upload' })).toHaveCount(0);
	await expect(field.locator('img')).toBeVisible();
	await field.locator('input[type="file"]').setInputFiles(file);
	await expect(field.getByText('snap.001.png')).toBeVisible();
	const listed = (await (await page.request.get('/api/files?path=Uploads&hidden=false')).json()) as { entries: { name: string }[] };
	expect(listed.entries.map((e) => e.name).sort()).toEqual(['snap.001.png', 'snap.png']);
});
