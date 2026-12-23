/* A widget's layout (docs/editors/layout-editor/layout.md): every component's Layout section, on
   the design system's scales or Custom, and the widget's own Background and Padding (E51). */

import { expect, openLayout, test } from './fixtures.ts';

test('lays out components and the widget on the design system’s scales (E51)', async ({ page }) => {
	const s = (value: unknown) => ({ kind: 'static', value });
	await page.request.post('/api/layouts', {
		data: {
			name: 'Laid Out',
			surface: { background: s('#112233'), padding: s('custom'), custom_padding: s(20) },
			components: [
				{
					id: 't', type: 'text',
					props: {
						padding: s('md'), margin: s('custom'), custom_margin: s(6), background: s('#00ff00'), radius: s('pill'),
						border: s('md'), border_colour: s('#ff0000'), shadow: s('md')
					}
				},
				{ id: 'r', type: 'row', props: { wrap: s(false) } },
				{ id: 'x', type: 'badge', parent: 'r', props: { place: s('right') } },
				{ id: 'g', type: 'grid', props: { columns: s(2), gap: s('custom'), custom_gap: s(30) } },
				{ id: 'a', type: 'card', parent: 'g', props: { aspect: s('16-9') } },
				{ id: 'b', type: 'card', parent: 'g', props: { place: s('top-right') } },
				{ id: 'n1', type: 'counter' },
				{ id: 'n2', type: 'counter', props: { form: s('normal') } }
			]
		}
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Laid Out' }).click();

	const at = (id: string) => page.locator(`[data-wc="${id}"]`);
	const box = async (id: string) => (await at(id).boundingBox())!;

	// The widget's own: Custom padding in pixels on its own colour.
	const widget = page.locator('.wv');
	await expect(widget).toHaveCSS('padding-top', '20px');
	await expect(widget).toHaveCSS('background-color', 'rgb(17, 34, 51)');

	// A component's: padding, margin, background, corners, border and shadow.
	const t = at('t');
	await expect(t).toHaveCSS('padding-left', '16px');
	await expect(t).toHaveCSS('margin-top', '6px');
	await expect(t).toHaveCSS('background-color', 'rgb(0, 255, 0)');
	await expect(t).toHaveCSS('border-top-width', '2px');
	await expect(t).toHaveCSS('border-top-color', 'rgb(255, 0, 0)');
	await expect(t).toHaveCSS('border-top-left-radius', '9999px');
	expect(await t.evaluate((el) => getComputedStyle(el).boxShadow)).not.toBe('none');

	// Placed at the right of its row.
	expect(Math.round((await box('x')).x + (await box('x')).width)).toBe(Math.round((await box('r')).x + (await box('r')).width));

	// A grid's Custom gap, a 16:9 card, and one at its cell's top right.
	const [a, b] = [await box('a'), await box('b')];
	await expect(at('g').locator('.wn-grid')).toHaveCSS('column-gap', '30px');
	expect(Math.round(a.width / a.height * 9)).toBe(16);
	expect(Math.round(b.y)).toBe(Math.round(a.y));
	expect(Math.round(b.x + b.width)).toBe(Math.round((await box('g')).x + (await box('g')).width));
	expect(b.height).toBeLessThan(a.height);

	// A control's Form: compact unless it's Normal.
	await expect(at('n1').locator('.counter-compact')).toHaveCount(1);
	await expect(at('n2').locator('.counter-compact')).toHaveCount(0);

	// The sidebar: a component's Layout section, then the widget's.
	await page.getByRole('tree', { name: 'Components' }).getByRole('treeitem', { name: /^Badge/ }).click();
	const sidebar = page.locator('.cp');
	await expect(sidebar.getByText('Layout', { exact: true })).toBeVisible();
	await expect(sidebar.getByRole('combobox', { name: 'Place: Right' })).toBeVisible();
	await expect(sidebar.getByRole('combobox', { name: /^Form/ })).toHaveCount(0);
	await page.getByRole('complementary', { name: 'Sidebar' }).getByRole('tab', { name: 'Layout' }).click();
	await expect(page.locator('.wp').getByRole('combobox', { name: 'Padding: Custom' })).toBeVisible();
});

test('spans a grid, justifies rows, stacks layers and spaces (E52)', async ({ page }) => {
	const s = (value: unknown) => ({ kind: 'static', value });
	await page.request.post('/api/layouts', {
		data: {
			name: 'Spanned',
			components: [
				{ id: 'g', type: 'grid', props: { columns: s(3), row_height: s('equal'), gap: s('custom'), custom_gap: s(10) } },
				{ id: 'h', type: 'card', parent: 'g', props: { title: s('Hero'), span_columns: s(2), span_rows: s(2) } },
				{ id: 'a', type: 'card', parent: 'g' },
				{ id: 'b', type: 'card', parent: 'g' },
				{ id: 'c', type: 'card', parent: 'g', props: { span_columns: s(9) } },
				{ id: 'r', type: 'row', props: { justify: s('end'), wrap: s(false) } },
				{ id: 'x', type: 'badge', parent: 'r' },
				{ id: 'r2', type: 'row', props: { justify: s('start'), wrap: s(false) } },
				{ id: 'y1', type: 'badge', parent: 'r2' },
				{ id: 'sp', type: 'spacer', parent: 'r2' },
				{ id: 'y2', type: 'badge', parent: 'r2' },
				{ id: 'st', type: 'stack' },
				{ id: 'under', type: 'card', parent: 'st', props: { aspect: s('16-9') } },
				{ id: 'over', type: 'text', parent: 'st', props: { place: s('bottom-left') } }
			]
		}
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Spanned' }).click();

	const box = async (id: string) => (await page.locator(`[data-wc="${id}"]`).boundingBox())!;
	const right = (b: { x: number; width: number }) => Math.round(b.x + b.width);
	const bottom = (b: { y: number; height: number }) => Math.round(b.y + b.height);

	// A hero across two columns and two equal rows; a span past the columns takes them all.
	const [g, h, a, b, c] = [await box('g'), await box('h'), await box('a'), await box('b'), await box('c')];
	expect(Math.round(h.width)).toBe(Math.round(a.width * 2 + 10));
	expect(Math.round(h.height)).toBe(Math.round(a.height * 2 + 10));
	expect(Math.round(b.x)).toBe(Math.round(a.x));
	expect(Math.round(b.y)).toBe(Math.round(a.y + a.height + 10));
	expect(Math.round(c.width)).toBe(Math.round(g.width));

	// Justify End, and a Spacer taking a row's free space.
	expect(right(await box('x'))).toBe(right(await box('r')));
	expect(Math.round((await box('y1')).x)).toBe(Math.round((await box('r2')).x));
	expect(right(await box('y2'))).toBe(right(await box('r2')));

	// A Stack's layers: the text over the card, at its bottom left.
	const [under, over] = [await box('under'), await box('over')];
	expect(Math.round(over.x)).toBe(Math.round(under.x));
	expect(bottom(over)).toBe(bottom(under));
	expect(over.height).toBeLessThan(under.height);

	// The sidebar: a grid's component has its spans, others don't; a Spacer only its Size.
	const tree = page.getByRole('tree', { name: 'Components' });
	const sidebar = page.locator('.cp');
	await tree.getByRole('treeitem', { name: /^Card/ }).first().click();
	await expect(sidebar.getByText('Column Span', { exact: true })).toBeVisible();
	await tree.getByRole('treeitem', { name: /^Text/ }).click();
	await expect(sidebar.getByText('Column Span', { exact: true })).toHaveCount(0);
	await tree.getByRole('treeitem', { name: /^Spacer/ }).click();
	await expect(sidebar.getByRole('combobox', { name: 'Size: Fill' })).toBeVisible();
	// Its Layout has only its Visible (E129).
	await expect(sidebar.getByText('Visible', { exact: true })).toBeVisible();
	await expect(sidebar.getByRole('combobox', { name: /^Width/ })).toHaveCount(0);
});

test('lays a component out as itself: its look on its surface, sized Hug, Fill or Fixed (2dd6)', async ({ page }) => {
	const s = (value: unknown) => ({ kind: 'static', value });
	await page.request.post('/api/layouts', {
		data: {
			name: 'Itself',
			components: [
				{ id: 'b', type: 'button', props: { padding: s('md'), border: s('md'), border_colour: s('#ff0000') } },
				{ id: 'f', type: 'textfield', props: { background: s('#ffcc00'), radius: s('custom'), custom_radius: s(3) } },
				{ id: 'k', type: 'card', props: { background: s('#aa00ff'), aspect: s('16-9'), width: s('fixed'), fixed_width: s(320) } },
				{ id: 'c', type: 'column', props: { height: s('fixed'), fixed_height: s(200) } },
				{ id: 'm', type: 'badge', parent: 'c', props: { place: s('center') } },
				{ id: 'r', type: 'row', props: { justify: s('between'), wrap: s(false) } },
				{ id: 'l', type: 'row', parent: 'r', props: { justify: s('start') } },
				{ id: 'lt', type: 'text', parent: 'l', props: { text: s('Label') } },
				{ id: 'e', type: 'button', parent: 'r', props: { label: s(''), icon: s('lucide:settings') } },
				{ id: 'w', type: 'button', props: { width: s('fill') } }
			]
		}
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Itself' }).click();

	const at = (id: string) => page.locator(`[data-wc="${id}"]`);
	const box = async (id: string) => (await at(id).boundingBox())!;

	// A Button's padding and border are the button's, and its box is the button, Hug at Auto.
	const button = at('b').locator('.btn');
	await expect(button).toHaveCSS('padding-left', '16px');
	await expect(button).toHaveCSS('border-top-color', 'rgb(255, 0, 0)');
	expect(Math.round((await button.boundingBox())!.width)).toBe(Math.round((await box('b')).width));
	await expect(at('b')).toHaveCSS('border-top-width', '0px');

	// A field's background and corners are its field's; a Card's background is the card's,
	// which fills its Fixed Width and 16:9 shape.
	await expect(at('f').locator('.field-wrap')).toHaveCSS('background-color', 'rgb(255, 204, 0)');
	await expect(at('f').locator('.field-wrap')).toHaveCSS('border-top-left-radius', '3px');
	const card = at('k').locator('.card');
	await expect(card).toHaveCSS('background-color', 'rgb(170, 0, 255)');
	const k = (await card.boundingBox())!;
	expect(Math.round(k.width)).toBe(320);
	expect(Math.round(k.width / k.height * 9)).toBe(16);

	// Centred in a column given a height, down as well as across.
	const [c, m] = [await box('c'), await box('m')];
	expect(Math.round(c.height)).toBe(200);
	expect(Math.abs(m.y + m.height / 2 - (c.y + c.height / 2))).toBeLessThan(2);
	expect(Math.abs(m.x + m.width / 2 - (c.x + c.width / 2))).toBeLessThan(2);

	// A row at Auto hugs what's in it, so Space Between puts the button at the end.
	const [r, l, e] = [await box('r'), await box('l'), await box('e')];
	expect(l.width).toBeLessThan(r.width / 2);
	expect(Math.round(e.x + e.width)).toBe(Math.round(r.x + r.width));

	// Fill: a Button as wide as what holds it.
	expect(Math.round((await at('w').locator('.btn').boundingBox())!.width)).toBe(Math.round((await box('r')).width));

	// The sidebar: Width and Height, Fixed's pixels only when Fixed, and a Button has no Background.
	await page.getByRole('tree', { name: 'Components' }).getByRole('treeitem', { name: /^Card/ }).click();
	const sidebar = page.locator('.cp');
	await expect(sidebar.getByRole('combobox', { name: 'Width: Fixed' })).toBeVisible();
	await expect(sidebar.getByText('Fixed Width', { exact: true })).toBeVisible();
	await expect(sidebar.getByText('Fixed Height', { exact: true })).toHaveCount(0);
	await page.getByRole('tree', { name: 'Components' }).getByRole('treeitem', { name: /^Button/ }).first().click();
	await expect(sidebar.getByRole('combobox', { name: /^Background/ })).toHaveCount(0);
});

test('sizes an Image as its picture, so a row keeps to one line (078a)', async ({ page }) => {
	const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=', 'base64');
	await page.request.put('/api/files/raw?path=dot.png', { data: png, headers: { 'content-type': 'application/octet-stream' } });
	const s = (value: unknown) => ({ kind: 'static', value });
	await page.request.post('/api/layouts', {
		data: {
			name: 'Pictured',
			components: [
				{ id: 'r', type: 'row', props: { justify: s('between'), wrap: s(false) } },
				{ id: 'l', type: 'row', parent: 'r', props: { justify: s('start') } },
				{ id: 'p', type: 'image', parent: 'l', props: { src: s('dot.png'), max: s(48), ratio: s('1:1') } },
				{ id: 't', type: 'text', parent: 'l', props: { text: s('Label') } },
				{ id: 'g', type: 'row', parent: 'r', props: {} },
				{ id: 'e', type: 'button', parent: 'g', props: { label: s(''), icon: s('lucide:settings') } },
				{ id: 'f', type: 'row', props: { justify: s('fill') } },
				{ id: 'q', type: 'image', parent: 'f', props: { src: s('dot.png'), max: s(40) } },
				{ id: 'u', type: 'text', parent: 'f', props: { text: s('Grows') } },
				{ id: 'w', type: 'image', props: { src: s('dot.png') } }
			]
		}
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Pictured' }).click();

	const box = async (id: string) => (await page.locator(`[data-wc="${id}"]`).boundingBox())!;
	const round = (b: { width: number; height: number }) => [Math.round(b.width), Math.round(b.height)];

	// The picture's box is the picture, 48 square, so the label sits beside it and Space Between
	// puts the button at the row's end, on the same line.
	await expect.poll(async () => round(await box('p'))).toEqual([48, 48]);
	const [r, p, t, e] = [await box('r'), await box('p'), await box('t'), await box('e')];
	expect(Math.round(t.x)).toBeGreaterThanOrEqual(Math.round(p.x + p.width));
	expect(Math.round(e.x + e.width)).toBe(Math.round(r.x + r.width));
	expect(Math.abs(e.y + e.height / 2 - (r.y + r.height / 2))).toBeLessThan(2);

	// Its own shape when it has no Aspect Ratio, and in a Fill row it keeps its size while the
	// text grows.
	await expect.poll(async () => round(await box('q'))).toEqual([40, 40]);
	expect((await box('u')).width).toBeGreaterThan((await box('f')).width / 2);

	// A Max Size of 0 fills the width.
	expect(Math.round((await box('w')).width)).toBe(Math.round(r.width));
});
