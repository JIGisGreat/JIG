/* The design system's display components in a widget
   (docs/editors/layout-editor/layout-document.md): each drawn from its properties, a list's items
   read by name, a link only to the web and in a new tab, a picture from the web only when asked;
   and the Add menu's new categories (F20h). */

import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

test('draws the display components from their properties (F20h)', async ({ page }) => {
	const components = [
		{ id: 'al', type: 'alert', props: { variant: s('warning'), title: s('Disk nearly full'), description: s('Two gigabytes left') } },
		{ id: 'dv', type: 'divider', props: {} },
		{ id: 'co', type: 'callout', props: { title: s('Heads up') } },
		{ id: 'me', type: 'meter', props: { label: s('Used'), value: s(90), unit: s('%') } },
		{ id: 'tl', type: 'timeline', props: { items: s([{ Title: 'Planned', when: 'Monday' }, 'Shipped']) } },
		{ id: 'll', type: 'linklist', props: { items: s([{ label: 'Docs', url: 'https://docs.example' }, { label: 'Sneaky', url: 'javascript:alert(1)' }]) } },
		{ id: 'tg', type: 'taggroup', props: { items: s('red, green') } },
		{ id: 'av', type: 'avatar', props: { name: s('Grace'), picture: s('https://pictures.example/grace.png') } },
		{ id: 'th', type: 'thumbnail', props: { src: s('https://pictures.example/cat.png'), caption: s('A cat') } },
		{ id: 'qr', type: 'qrcode', props: { value: s('https://jig.example') } },
		{ id: 'st', type: 'stars', props: { value: s(3.5), count: s(12) } }
	];
	await page.request.post('/api/layouts', { data: { name: 'Display', components } });
	const requested: string[] = [];
	page.on('request', (r) => requested.push(r.url()));

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Display', exact: true }).click();

	const canvas = page.locator('.wv').first();
	await expect(canvas.getByRole('alert').filter({ hasText: 'Disk nearly full' })).toContainText('Two gigabytes left');
	await expect(canvas.getByText('Heads up')).toBeVisible();
	await expect(canvas.locator('hr')).toHaveCount(1);
	await expect(canvas.locator('meter')).toHaveAttribute('value', '90');
	await expect(canvas.getByText('90%')).toBeVisible();
	for (const text of ['Planned', 'Monday', 'Shipped', 'red', 'green', '(12)']) await expect(canvas.getByText(text, { exact: true }).first()).toBeVisible();

	// A link to the web opens in a new tab; one to a script isn't a link.
	await expect(canvas.getByRole('link', { name: 'Docs' })).toHaveAttribute('target', '_blank');
	await expect(canvas.getByRole('link', { name: 'Sneaky' })).toHaveCount(0);
	await expect(canvas.getByText('Sneaky')).toBeVisible();

	// A picture from the web waits: the avatar shows its initial, the thumbnail asks.
	await expect(canvas.getByText('G', { exact: true })).toBeVisible();
	await expect(canvas.getByRole('img', { name: 'QR code' })).toBeVisible();
	const show = canvas.getByRole('button', { name: 'Show picture from pictures.example' });
	await expect(show).toBeVisible();
	expect(requested.filter((u) => u.includes('pictures.example'))).toEqual([]);

	// The Add menu has them under Display's new categories.
	const header = page.getByRole('toolbar', { name: 'Layout Editor header' });
	await header.getByRole('button', { name: 'Add', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Display', exact: true }).hover();
	await page.getByRole('menuitem', { name: 'Status' }).hover();
	await page.getByRole('menuitem', { name: 'Empty State' }).click();
	await expect(canvas.getByText('Nothing here yet')).toBeVisible();
	await expect(page.getByRole('tree', { name: 'Components' }).getByRole('treeitem', { name: /^Empty State/ })).toBeVisible();
});
