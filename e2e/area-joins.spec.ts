/* Joining areas by a corner drag, trimmed to fit as Blender's are
 * (docs/editors/window/workspaces.md#areas). */

import { expect, openLayout, test } from './fixtures.ts';
import type { Locator, Page } from '@playwright/test';

test.use({ viewport: { width: 1600, height: 900 } });

const areas = (page: Page) => page.locator('[data-area]');
const byHeader = (page: Page, name: string) => areas(page).filter({ has: page.getByRole('toolbar', { name }) });

/** Split the node editor above the Info editor into two side by side. */
async function splitTop(page: Page): Promise<void> {
	await openLayout(page);
	await page.getByRole('toolbar', { name: 'Node Editor header' }).click({ button: 'right', position: { x: 300, y: 10 } });
	await page.getByRole('menuitem', { name: 'Vertical Split' }).click();
	await expect(byHeader(page, 'Node Editor header')).toHaveCount(2);
}

/** Drag from `from`'s top-left corner to the middle of `to`; the part darkened as it goes. */
async function join(page: Page, from: Locator, to: Locator): Promise<{ width: number; height: number }> {
	const a = (await from.boundingBox())!;
	const b = (await to.boundingBox())!;
	await page.mouse.move(a.x + 3, a.y + 3);
	await page.mouse.down();
	await page.mouse.move(a.x + 40, a.y - 40, { steps: 4 });
	await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: 8 });
	await expect(page.getByText("These areas can't be joined")).toHaveCount(0);
	const taken = (await page.locator('.ado-box--close').boundingBox())!;
	await page.mouse.up();
	return taken;
}

test('an area joins a shorter neighbour, which is trimmed to fit (H41)', async ({ page }) => {
	await splitTop(page);
	const [left, right] = [byHeader(page, 'Node Editor header').first(), byHeader(page, 'Node Editor header').last()];
	const info = byHeader(page, 'Info header');
	const before = (await info.boundingBox())!;

	// The left node editor takes the half of the Info editor below it; the other half stays.
	const taken = await join(page, left, info);
	expect(taken.width).toBeLessThan(before.width * 0.6);
	await expect(areas(page)).toHaveCount(3);
	const grown = (await byHeader(page, 'Node Editor header').first().boundingBox())!;
	const kept = (await info.boundingBox())!;
	expect(grown.y + grown.height).toBeGreaterThan(before.y + before.height - 4);
	expect(kept.width).toBeLessThan(before.width * 0.6);
	expect(kept.x).toBeGreaterThan(grown.x + grown.width - 4);
	await expect(right).toBeVisible();
});

test('a longer area joins a neighbour, its overhang closed by the area beside it (H41)', async ({ page }) => {
	await splitTop(page);
	const left = byHeader(page, 'Node Editor header').first();
	const info = byHeader(page, 'Info header');
	const before = (await info.boundingBox())!;

	// The Info editor takes the left node editor; the right one grows down over the rest.
	await join(page, info, left);
	await expect(areas(page)).toHaveCount(2);
	const grown = (await info.boundingBox())!;
	const other = (await byHeader(page, 'Node Editor header').boundingBox())!;
	expect(grown.width).toBeLessThan(before.width * 0.6);
	expect(grown.height).toBeGreaterThan(before.height * 1.5);
	expect(other.height).toBeGreaterThan(before.height * 1.5);
});
