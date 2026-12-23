/* Background effects drawn (docs/editors/window/backgrounds.md#effect-settings): the grid's pulses,
   the canvas effects and their settings, and how they follow the Resolution Scale. */

import { expect, test } from './fixtures.ts';
import { addEffect, area, showEditor } from './backgrounds.ts';

test("the grid's pulses run along its lines, and the dots twinkle on its dots (de15)", async ({ page }) => {
	await showEditor(page, 'Tasks');
	await page.getByRole('tab', { name: 'Editor Settings' }).click();
	const tasks = area(page, 'Tasks');
	const layers = page.getByRole('list', { name: 'Effects' });
	await addEffect(page, 'Grid');
	// Still unless set, as the grid has always been drawn.
	await expect(tasks.locator('.grid-pulse')).toHaveCount(0);
	await layers.getByRole('combobox', { name: /^Pulses: / }).click();
	await page.getByRole('option', { name: 'Many', exact: true }).click();
	await expect(tasks.locator('.grid-pulse')).toHaveCount(10);
	// Each on a line: a whole number of cells from the box's edge, not partway across one.
	const off = await tasks.locator('.grid-pulse').evaluateAll((ps) => ps.map((p) => {
		const cell = parseFloat(getComputedStyle(p.parentElement!).backgroundSize);
		const at = p.classList.contains('is-down') ? (p as HTMLElement).offsetLeft : (p as HTMLElement).offsetTop;
		return Math.abs(at - Math.round(at / cell) * cell);
	}));
	// In pixels; offsets are whole ones.
	expect(Math.max(...off)).toBeLessThanOrEqual(1);

	await addEffect(page, 'Dots');
	await layers.getByRole('listitem', { name: 'Dots' }).getByRole('combobox', { name: /^Twinkle: / }).click();
	await page.getByRole('option', { name: 'Some', exact: true }).click();
	await expect(tasks.locator('.grid-twinkle')).toHaveCount(12);
});

test('particles drift on a canvas, joined by lines, and leave the pointer alone unless set (de15)', async ({ page }) => {
	await showEditor(page, 'Tasks');
	await page.getByRole('tab', { name: 'Editor Settings' }).click();
	const tasks = area(page, 'Tasks');
	const layers = page.getByRole('list', { name: 'Effects' });
	await addEffect(page, 'Particles');
	const canvas = tasks.locator('canvas.particles-wrap');
	await expect(canvas).toHaveCount(1);
	// Something drawn, and moving.
	const ink = () => canvas.evaluate((c: HTMLCanvasElement) => {
		const d = c.getContext('2d')!.getImageData(0, 0, c.width, c.height).data;
		let n = 0;
		for (let i = 3; i < d.length; i += 4) if (d[i]) n++;
		return n;
	});
	await expect.poll(ink).toBeGreaterThan(0);
	await expect(layers.getByRole('combobox', { name: /^Pointer: / })).toContainText('None');
	await expect(layers.getByRole('checkbox', { name: 'Lines' })).toBeChecked();
	await expect(layers.getByRole('slider', { name: 'Strength (%)' })).toHaveCount(0);
	await layers.getByRole('combobox', { name: /^Pointer: / }).click();
	await page.getByRole('option', { name: 'Repel', exact: true }).click();
	await expect(layers.getByRole('combobox', { name: /^Pointer: / })).toContainText('Repel');
	// Strength only while the pointer does something; half unless set.
	await expect(layers.getByRole('slider', { name: 'Strength (%)' })).toHaveAttribute('aria-valuenow', '50');
	await expect(layers.getByRole('checkbox', { name: 'Random Sizes' })).not.toBeChecked();
	const withLines = await ink();
	await layers.locator('label').filter({ hasText: 'Lines' }).click();
	await expect(layers.getByRole('checkbox', { name: 'Lines' })).not.toBeChecked();
	await expect.poll(ink).toBeLessThan(withLines);
});

test('falling code draws the characters checked, at least one, and text of the user’s own (de15)', async ({ page }) => {
	await showEditor(page, 'Tasks');
	await page.getByRole('tab', { name: 'Editor Settings' }).click();
	const tasks = area(page, 'Tasks');
	const layers = page.getByRole('list', { name: 'Effects' });
	await addEffect(page, 'Falling Code');
	const canvas = tasks.locator('canvas.code-wrap');
	await expect(canvas).toHaveCount(1);
	const ink = () => canvas.evaluate((c: HTMLCanvasElement) => {
		const d = c.getContext('2d')!.getImageData(0, 0, c.width, c.height).data;
		let n = 0;
		for (let i = 3; i < d.length; i += 4) if (d[i]) n++;
		return n;
	});
	await expect.poll(ink).toBeGreaterThan(0);
	const chars = layers.getByRole('group', { name: 'Characters' });
	const box = (name: string) => chars.getByRole('checkbox', { name });
	const click = (name: string) => chars.locator('label').filter({ hasText: name }).click();
	await expect(box('Digits')).toBeChecked();
	await expect(box('Letters')).toBeChecked();
	await expect(box('Custom Text')).not.toBeChecked();
	await expect(layers.getByRole('textbox', { name: 'Text' })).toHaveCount(0);
	await click('Custom Text');
	await expect(layers.getByRole('textbox', { name: 'Text' })).toHaveValue('JIG');
	await click('Digits');
	await click('Letters');
	// The last one checked stays, so something always falls.
	await expect(box('Custom Text')).toBeChecked();
	await expect(box('Custom Text')).toBeDisabled();
	await layers.getByRole('textbox', { name: 'Text' }).fill('Hello world');
	await expect.poll(ink).toBeGreaterThan(0);
});

test('snow falls with the wind, grain moves or stays, and scanlines roll when asked (de15)', async ({ page }) => {
	await showEditor(page, 'Tasks');
	await page.getByRole('tab', { name: 'Editor Settings' }).click();
	const tasks = area(page, 'Tasks');
	const layers = page.getByRole('list', { name: 'Effects' });
	const inked = (selector: string) => () => tasks.locator(selector).evaluate((c: HTMLCanvasElement) => {
		const d = c.getContext('2d')!.getImageData(0, 0, c.width, c.height).data;
		let n = 0;
		for (let i = 3; i < d.length; i += 4) if (d[i]) n++;
		return n;
	});

	await addEffect(page, 'Snow');
	await expect.poll(inked('canvas.snow-wrap')).toBeGreaterThan(0);
	await layers.getByRole('combobox', { name: /^Wind: / }).click();
	await page.getByRole('option', { name: '← Left' }).click();
	await expect(layers.getByRole('combobox', { name: /^Wind: / })).toContainText('Left');

	await addEffect(page, 'Grain');
	await expect.poll(inked('canvas.grain-wrap')).toBeGreaterThan(0);
	await expect(layers.getByRole('checkbox', { name: 'Moving' })).toBeChecked();
	await layers.locator('label').filter({ hasText: 'Moving' }).click();
	await expect(layers.getByRole('checkbox', { name: 'Moving' })).not.toBeChecked();
	await expect.poll(inked('canvas.grain-wrap')).toBeGreaterThan(0);

	await addEffect(page, 'Scanlines');
	await expect(tasks.locator('.scan-wrap')).toHaveCount(1);
	await expect(tasks.locator('.scan-band')).toHaveCount(0);
	await layers.locator('label').filter({ hasText: 'Rolling' }).click();
	await expect(tasks.locator('.scan-band')).toHaveCount(1);
});

test('canvas effects grow with the Resolution Scale (E77)', async ({ page }) => {
	await showEditor(page, 'Tasks');
	await page.getByRole('tab', { name: 'Editor Settings' }).click();
	await addEffect(page, 'Snow');
	const snow = area(page, 'Tasks').locator('canvas.snow-wrap');
	// The canvas's pixels across to its CSS ones, and its drawing's scale.
	const drawn = () => snow.evaluate((c: HTMLCanvasElement) => `${Math.round((c.width / c.clientWidth) * 10) / 10} ${c.getContext('2d')!.getTransform().a}`);
	await expect.poll(drawn).toBe('1 1');
	// Resolution Scale 2, as Preferences puts it on the page: sizes twice, pixels the same.
	await page.evaluate(() => { document.documentElement.style.fontSize = '200%'; });
	await expect.poll(drawn).toBe('1 2');
	// A screen of another density can't be tested here: Chromium's emulation of one changes
	// `devicePixelRatio` without the media query's change that a real screen sends.
});
