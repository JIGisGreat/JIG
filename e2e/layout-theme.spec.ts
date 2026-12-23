/* A layout's theme (docs/editors/layout-editor/pages.md#its-theme): picked in the Layout tab and
   drawn on the canvas whatever the window's, the window left in its own, and rendered in it by
   Render Layout (F29g), its charts too as it changes (H70). */

import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });
const dark = (rgb: string) => {
	const [r, g, b] = (rgb.match(/\d+/g) ?? []).map(Number);
	return r + g + b < 150;
};

test('a Layout is drawn and rendered in its own theme and side (F29g)', async ({ page }) => {
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'layout', name: 'Deck', page: { w: 400, h: 300 },
			pages: [{ components: [
				{ id: 't', type: 'text', props: { text: s('Hello') }, box: { x: 20, y: 20, w: 300, h: 60 } },
				{ id: 'c', type: 'chart', props: { chart: s({ title: { text: 'Fruit' }, series: [{ type: 'pie', data: [{ name: 'Apples', value: 3 }, { name: 'Pears', value: 5 }] }] }) }, box: { x: 20, y: 90, w: 360, h: 200 } }
			] }]
		}
	});
	expect(made.ok(), await made.text()).toBe(true);
	const { id } = (await made.json()) as { id: string };

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Deck' }).click();
	const sheet = page.locator('.pc-page');
	const ground = () => sheet.evaluate((el) => getComputedStyle(el).backgroundColor);
	// None is JIG Default's light side, whatever the window's.
	expect(dark(await ground())).toBe(false);
	// What the chart's canvas holds, its colours its own: the page's ground is behind it.
	const drawn = () => sheet.locator('canvas').first().evaluate((c: HTMLCanvasElement) => c.toDataURL());
	// Read once it's still, so its animation in isn't taken for a new look.
	const still = async () => {
		for (let was = await drawn(); ; ) {
			await page.waitForTimeout(300);
			const now = await drawn();
			if (now === was) return now;
			was = now;
		}
	};
	await expect.poll(drawn).not.toBe('data:,');
	const light = await still();

	const windowLook = () => page.evaluate(() => [getComputedStyle(document.body).backgroundColor, getComputedStyle(document.documentElement).getPropertyValue('--primitive-primary-500').trim()]);
	const before = await windowLook();
	await page.getByRole('complementary', { name: 'Sidebar' }).getByRole('tab', { name: 'Layout', exact: true }).click();
	await page.getByRole('combobox', { name: 'Theme: JIG Default' }).click();
	await page.getByRole('option', { name: 'Slate' }).click();
	await page.getByRole('combobox', { name: 'Side: Light' }).click();
	await page.getByRole('option', { name: 'Dark' }).click();
	await expect.poll(async () => dark(await ground())).toBe(true);
	// The chart is drawn again in the page's new look, not left in its old one until it's next drawn (H70).
	await expect.poll(still).not.toBe(light);
	// Only the page: the window keeps its own.
	expect(await windowLook()).toEqual(before);
	const ink = await sheet.locator('.wn').first().evaluate((el) => getComputedStyle(el).color);
	expect(dark(ink)).toBe(false);
	await page.getByRole('button', { name: 'Save', exact: true }).first().click();
	await expect.poll(async () => ((await (await page.request.get(`/api/layouts/${id}`)).json()) as { theme: string; side: string })).toMatchObject({ theme: 'theme:slate', side: 'dark' });

	// Rendered in it: the page's ground is the dark side's.
	const png = await page.request.post(`/api/layouts/${id}/render`, { data: { path: 'out/deck.png', scale: 1 } });
	expect(png.ok(), await png.text()).toBe(true);
	const corner = await page.evaluate(async () => {
		const img = await createImageBitmap(await (await fetch('/api/files/raw?path=out/deck.png')).blob());
		const c = document.createElement('canvas');
		[c.width, c.height] = [img.width, img.height];
		const g = c.getContext('2d')!;
		g.drawImage(img, 0, 0);
		return `rgb(${[...g.getImageData(390, 290, 1, 1).data.slice(0, 3)].join(', ')})`;
	});
	expect(dark(corner)).toBe(true);
});
