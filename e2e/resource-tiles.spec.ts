/* The Resource Manager's Thumbnails (docs/editors/resource-manager.md): their size, the arrow keys
   across them, and tiles out of view skipped. */

import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, openLayout, test } from './fixtures.ts';

// A 1×1 PNG.
const PNG = Buffer.from(
	'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==',
	'base64'
);

test('the thumbnails’ size is a slider in the header while they show (E20)', async ({ page, request }) => {
	const health = await (await request.get('/api/health')).json();
	mkdirSync(health.paths.files, { recursive: true });
	writeFileSync(join(health.paths.files, 'face.png'), PNG);
	const agent = (await (await request.get('/api/agents')).json()).agents[0];
	await request.put(`/api/agents/${agent.id}/pictures/avatar`, { data: { path: 'face.png' } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Resource Manager header' });
	const slider = header.getByRole('slider', { name: 'Thumbnail size' });
	await expect(slider).toHaveAttribute('aria-valuetext', '64 px');
	const thumb = page.getByRole('group', { name: 'Thumbnail', exact: true }).first();
	expect((await thumb.boundingBox())!.width).toBeCloseTo(64, 0);
	await slider.fill('3');
	expect(await thumb.evaluate((t) => t.getBoundingClientRect().width)).toBeCloseTo(128, 0);
	// An agent's picture is round, whatever the thumbnail's shape.
	const face = await page.locator('.rt-picture').first().boundingBox();
	expect(face!.width).toBeCloseTo(face!.height, 0);
	await page.locator('label[data-tooltip="List"]').click();
	await expect(slider).toBeHidden();
	await page.locator('label[data-tooltip="Thumbnails"]').click();
	await expect(slider).toHaveAttribute('aria-valuetext', '128 px');
});

test('tiles out of view are skipped, as tall as drawn ones, at every size, so the last is scrolled to (H187)', async ({ page, request }) => {
	await Promise.all(Array.from({ length: 300 }, (_, i) => request.post('/api/dashboards', { data: { name: `Tile ${String(i).padStart(3, '0')}` } })));
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	const slider = page.getByRole('toolbar', { name: 'Resource Manager header' }).getByRole('slider', { name: 'Thumbnail size' });
	const grid = page.getByRole('listbox', { name: 'Resources' });
	const last = grid.getByRole('option').filter({ hasText: 'Tile 299' });
	await expect(last).toBeAttached();
	const first = page.getByRole('group', { name: 'Thumbnail', exact: true }).first();
	// The body's scrollbar dragged to an end.
	const scroll = (to: 'top' | 'end') => grid.evaluate((g, to) => {
		let s = g.parentElement;
		while (s && !/(auto|scroll)/.test(getComputedStyle(s).overflowY)) s = s.parentElement;
		s!.scrollTop = to === 'top' ? 0 : s!.scrollHeight;
	}, to);
	for (const [step, size] of [[2, 64], [4, 256], [0, 16], [1, 32], [3, 128]]) {
		await slider.fill(String(step));
		await expect.poll(() => first.evaluate((t) => Math.round(t.getBoundingClientRect().width))).toBe(size);
		// The grid's height with tiles skipped is its height with every one drawn, but for a
		// fraction of a pixel a row where text's lines round.
		const gap = () => grid.evaluate((g) => {
			const tall = () => g.getBoundingClientRect().height;
			const tiles = [...g.querySelectorAll<HTMLElement>('.rt')];
			const skipped = tall();
			for (const t of tiles) t.style.contentVisibility = 'visible';
			const drawn = tall();
			for (const t of tiles) t.style.contentVisibility = '';
			return Math.abs(skipped - drawn);
		});
		await expect.poll(gap).toBeLessThan(4);
		await scroll('end');
		await expect(last).toBeInViewport();
		await last.click();
		await expect(last).toHaveAttribute('aria-selected', 'true');
		await scroll('top');
	}
	// From the top, the arrow key reaches the selection, scrolled back to it.
	const before = grid.getByRole('option').filter({ hasText: 'Tile 298' });
	await last.evaluate((el) => el.focus({ preventScroll: true }));
	await page.keyboard.press('ArrowLeft');
	await expect(before).toHaveAttribute('aria-selected', 'true');
	await expect(before).toBeInViewport();
});

test('the arrow keys move the selection across the thumbnails, a row at a time up and down, and down the list (F2bo)', async ({ page, request }) => {
	for (const name of ['Zebra A', 'Zebra B', 'Zebra C', 'Zebra D', 'Zebra E']) expect((await request.post('/api/dashboards', { data: { name } })).ok()).toBe(true);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.getByRole('searchbox', { name: 'Search resources' }).fill('Zebra');
	const grid = page.getByRole('listbox', { name: 'Resources' });
	const selected = grid.getByRole('option', { selected: true });
	await grid.getByRole('option').filter({ hasText: 'Zebra A' }).click();

	await page.keyboard.press('ArrowRight');
	await expect(selected).toHaveText(/Zebra B/);
	await page.keyboard.press('ArrowLeft');
	await expect(selected).toHaveText(/Zebra A/);
	// Down a row: as many along as the grid has columns, or the last.
	const columns = await grid.evaluate((g) => getComputedStyle(g).gridTemplateColumns.split(' ').length);
	await page.keyboard.press('ArrowDown');
	await expect(selected).toHaveText(new RegExp(`Zebra ${'ABCDE'[Math.min(columns, 4)]}`));
	await page.keyboard.press('ArrowUp');
	await expect(selected).toHaveText(/Zebra A/);

	// The list has no columns: Down is the next row.
	await page.locator('label[data-tooltip="List"]').click();
	await grid.getByRole('option').filter({ hasText: 'Zebra A' }).click();
	await page.keyboard.press('ArrowDown');
	await expect(selected).toHaveText(/Zebra B/);
	await expect(selected).toHaveCount(1);
});

test('right to left, a tile’s name is cut at its end (QA-11)', async ({ page, request }) => {
	await request.post('/api/dashboards', { data: { name: 'A name far too long for a tile of this size' } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	const name = page.locator('.rt-name', { hasText: 'A name far too long' });
	await expect(name).toBeVisible();
	await page.evaluate(() => (document.documentElement.dir = 'rtl'));
	// Where its first and last letters are: the first in the box, the last cut off.
	const shown = await name.evaluate((el) => {
		const box = el.getBoundingClientRect();
		const letter = (at: number) => {
			const range = document.createRange();
			range.setStart(el.firstChild!, at);
			range.setEnd(el.firstChild!, at + 1);
			return range.getBoundingClientRect();
		};
		const inside = (r: DOMRect) => r.left >= box.left - 1 && r.right <= box.right + 1;
		return { first: inside(letter(0)), last: inside(letter(el.textContent!.length - 1)) };
	});
	expect(shown).toEqual({ first: true, last: false });
});
