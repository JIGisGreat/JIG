/* A long list in the Sites editor drawn only where it's in view (E136,
   docs/editors/sites/list-and-sidebar.md#the-list): 300 posts, of which only those near the view
   are on the page; scrolled to the end and selected there, J and K across the edge of what's drawn
   bringing the row into view, a Shift+click range over rows never drawn, and the right-click menu
   of a row far down. */

import type { Locator, Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const N = 300;

async function openPosts(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
	const area = page.getByRole('region', { name: 'Pages and posts', exact: true });
	await expect(area).toBeVisible();
	await page.getByRole('tablist', { name: 'Views' }).getByRole('tab', { name: /^Posts/ }).click();
	return area;
}

/** The row at `n` (from 1), when it's drawn. */
const at = (area: Locator, n: number) => area.locator(`[role="option"][aria-posinset="${n}"]`);

/** Whether the row at `n` is drawn and wholly inside the list's view. */
async function inView(area: Locator, n: number): Promise<boolean> {
	return area.evaluate((el, n) => {
		const row = el.querySelector(`[role="option"][aria-posinset="${n}"]`);
		if (!row) return false;
		const r = row.getBoundingClientRect();
		const v = el.getBoundingClientRect();
		return r.top >= v.top - 1 && r.bottom <= v.bottom + 1;
	}, n);
}

test('a long list drawn as it scrolls: selected at the end, J and K across the edge, a range and a right-click far down (E136)', async ({ page }) => {
	const post = (await (await page.request.post('/api/layouts', { data: { type: 'web_template', name: 'Post', components: [] } })).json()) as { key: string };
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Allotment', template: post.key } })).json()) as { posts: string };
	for (let i = 0; i < N; i++) {
		const made = await page.request.post('/api/database/records', { data: { table: site.posts, data: { title: `Post ${String(i).padStart(3, '0')}`, body: '', status: 'draft' } } });
		expect(made.ok()).toBe(true);
	}

	const area = await openPosts(page);
	await expect(at(area, 1)).toBeVisible();
	await expect(at(area, 1)).toHaveAttribute('aria-setsize', String(N));
	// Only the rows near the view are drawn.
	const drawn = await area.getByRole('option').count();
	expect(drawn).toBeGreaterThan(5);
	expect(drawn).toBeLessThan(100);
	await expect(at(area, N)).toHaveCount(0);

	// Scrolled to the end, the last row is drawn there and selected by a click.
	await area.evaluate((el) => (el.scrollTop = el.scrollHeight));
	await expect(at(area, N)).toBeVisible();
	await expect(at(area, 1)).toHaveCount(0);
	expect(await inView(area, N)).toBe(true);
	await at(area, N).click();
	await expect(at(area, N)).toHaveAttribute('aria-selected', 'true');

	// Back at the top, K brings the row above the selected one into view from far below.
	await area.evaluate((el) => (el.scrollTop = 0));
	await expect(at(area, N)).toHaveCount(0);
	await area.hover({ position: { x: 200, y: 200 } });
	await page.keyboard.press('k');
	await expect(at(area, N - 1)).toHaveAttribute('aria-selected', 'true');
	expect(await inView(area, N - 1)).toBe(true);

	// From the first row, J past the rows drawn at first: each comes into view in turn.
	await area.evaluate((el) => (el.scrollTop = 0));
	await at(area, 1).click();
	for (let i = 0; i < drawn + 10; i++) await page.keyboard.press('j');
	const reached = drawn + 11;
	await expect(at(area, reached)).toHaveAttribute('aria-selected', 'true');
	expect(await inView(area, reached)).toBe(true);
	await page.keyboard.press('ArrowDown');
	await expect(at(area, reached + 1)).toHaveAttribute('aria-selected', 'true');
	await page.keyboard.press('ArrowUp');
	await page.keyboard.press('ArrowUp');
	await expect(at(area, reached - 1)).toHaveAttribute('aria-selected', 'true');
	expect(await inView(area, reached - 1)).toBe(true);

	// A Shift+click range from the first row to the last, over rows never drawn: every one is
	// selected, as the right-click on the last says.
	await area.evaluate((el) => (el.scrollTop = 0));
	await at(area, 1).click();
	await area.evaluate((el) => (el.scrollTop = el.scrollHeight));
	await at(area, N).click({ modifiers: ['Shift'] });
	await expect(at(area, N - 5)).toHaveAttribute('aria-selected', 'true');
	await at(area, N - 5).click({ button: 'right' });
	await expect(page.getByRole('menu', { name: `${N} pages` })).toBeVisible();
	await page.keyboard.press('Escape');

	// A row far down alone: its own right-click.
	await at(area, N - 10).click();
	await at(area, N - 10).click({ button: 'right' });
	const title = await at(area, N - 10).locator('[translate="no"]').first().textContent();
	await expect(page.getByRole('menu', { name: title!.trim() })).toBeVisible();
	await expect(page.getByRole('menuitem', { name: 'Write', exact: true })).toBeVisible();
	await page.keyboard.press('Escape');
});
