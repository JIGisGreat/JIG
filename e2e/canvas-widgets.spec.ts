/* Widgets among a canvas's windows (docs/editors/window/canvases.md): placed from Add or
   dragged from the Resource Manager, a window with no header, its bar shown while pointed at. */

import { expect, openLayout, test } from './fixtures.ts';
import type { Page } from '@playwright/test';

const s = (value: unknown) => ({ kind: 'static', value });
const hello = [{ id: 't', type: 'text', props: { text: s('Hello from a widget') } }];

const theWindow = (page: Page) => page.locator('[data-canvas-window]');
const placed = (page: Page) => theWindow(page).filter({ hasText: 'Hello from a widget' });

async function convert(page: Page): Promise<void> {
	await openLayout(page);
	await page.getByRole('tab', { name: 'Layout' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Convert to Canvas' }).click();
	await expect(theWindow(page)).toHaveCount(1);
	// Zoomed out, so there's empty plane beside the window.
	const win = (await theWindow(page).boundingBox())!;
	await page.mouse.move(win.x + win.width / 2, win.y + win.height / 2);
	await page.keyboard.down('Control');
	await page.mouse.wheel(0, 500);
	await page.keyboard.up('Control');
	await page.waitForTimeout(400);
}

/** A point of the empty plane, right of the first window. */
async function beside(page: Page): Promise<{ x: number; y: number }> {
	const first = (await theWindow(page).first().boundingBox())!;
	const main = (await page.getByRole('application', { name: 'Canvas' }).boundingBox())!;
	return { x: first.x + first.width + 160, y: main.y + main.height / 2 };
}

async function canvasWindows(page: Page): Promise<{ widget?: boolean; root: { type: string } }[]> {
	const ws = (await (await page.request.get('/api/layout')).json()).workspaces.find((w: { name: string }) => w.name === 'Layout');
	return ws?.canvas?.windows ?? [];
}

test('Add › Widget places a widget as a window without a header, its bar shown while pointed at (ca3f)', async ({ page }) => {
	await page.request.post('/api/layouts', { data: { name: 'Greeting', components: hello } });
	await convert(page);
	const at = await beside(page);
	await page.mouse.click(at.x, at.y, { button: 'right' });
	await page.getByRole('menuitem', { name: /^Add/ }).hover();
	await page.getByRole('menuitem', { name: 'Widget', exact: true }).hover();
	await page.getByRole('menuitem', { name: 'Greeting', exact: true }).click();
	await expect(placed(page)).toHaveCount(1);
	// No area header, nor a corner to split it by.
	await expect(placed(page).getByRole('toolbar', { name: 'Widget header' })).toHaveCount(0);
	await expect(placed(page).locator('.area-corner')).toHaveCount(0);
	await expect.poll(async () => (await canvasWindows(page)).filter((w) => w.widget).map((w) => w.root.type)).toEqual(['widgetview']);

	// Its bar is named after the widget, hidden until it's pointed at or selected.
	const bar = placed(page).getByRole('toolbar', { name: 'Window' });
	await page.mouse.click(at.x, at.y - 300);
	await page.mouse.move(at.x, at.y - 300);
	await expect(bar).toHaveCSS('opacity', '0');
	const box = (await placed(page).boundingBox())!;
	await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
	await expect(bar).toHaveCSS('opacity', '1');
	await expect(bar).toContainText('Greeting');

	// Moved by it, and closed as a window is.
	const grip = (await bar.getByText('Greeting').boundingBox())!;
	await page.mouse.move(grip.x + 5, grip.y + grip.height / 2);
	await page.mouse.down();
	await page.mouse.move(grip.x + 45, grip.y + grip.height / 2 + 30, { steps: 5 });
	await page.mouse.up();
	const moved = (await placed(page).boundingBox())!;
	expect(Math.abs(moved.x - box.x - 40)).toBeLessThan(3);
	await bar.getByRole('button', { name: 'Close' }).click();
	await expect(placed(page)).toHaveCount(0);
});

test('a widget dragged from the Resource Manager onto the plane is placed there (ca3f)', async ({ page }) => {
	const made = await (await page.request.post('/api/layouts', { data: { name: 'Greeting', asset: true, components: hello } })).json();
	await convert(page);
	const at = await beside(page);
	const carried = await page.evaluateHandle((k) => {
		const dt = new DataTransfer();
		dt.setData('application/x-jig-asset', k);
		return dt;
	}, `layout:${made.id}`);
	const plane = page.getByRole('application', { name: 'Canvas' });
	await plane.dispatchEvent('drop', { dataTransfer: carried, clientX: at.x, clientY: at.y });
	await expect(placed(page)).toHaveCount(1);
	const box = (await placed(page).boundingBox())!;
	expect(Math.abs(box.x + box.width / 2 - at.x)).toBeLessThan(3);
});
