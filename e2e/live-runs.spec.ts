/* Live (docs/graph/execution/caching-and-live-runs.md#live-runs): the Viewer runs again as the
   workflow changes, and a side-effect node waits for a Run; a value dragged runs before it's let go
   (docs/graph/execution/caching-and-live-runs.md#live-while-dragging). */

import { addNode, expect, make, openLayout, test } from './fixtures.ts';

test('with Live on, the Viewer follows an edit, and Save Text waits for a Run', async ({ page }) => {
	await openLayout(page);
	await make(page, 'Workflow');
	const nodes = page.locator('.svelte-flow__node');
	await addNode(page, 'String');
	const text = nodes.filter({ has: page.locator('textarea') }).first();
	await text.locator('textarea').fill('first');
	await text.locator('.gn-header').first().click({ modifiers: ['Control', 'Shift'] });
	const viewer = nodes.filter({ hasText: 'Viewer' });
	await expect(viewer).toContainText('first');

	const header = page.getByRole('toolbar', { name: 'Node Editor header' });
	await header.getByRole('button', { name: 'Live', exact: true }).click();
	await text.locator('textarea').fill('changed live');
	await expect(viewer).toContainText('changed live');

	// A side-effect node is held, never run: it waits for a Run.
	await page.locator('.svelte-flow__pane').first().click({ position: { x: 500, y: 320 } });
	await addNode(page, 'Save Text');
	const save = nodes.filter({ hasText: 'Save Text', hasNotText: 'Viewer' });
	await text.locator('.svelte-flow__handle.source').first().dragTo(save.locator('.svelte-flow__handle.target').first());
	await save.locator('.gn-header').first().click({ modifiers: ['Control', 'Shift'] });
	await expect(save).toContainText('needs a Run');
});

test('with Live on, the Viewer follows a value as it is dragged, before it is let go', async ({ page }) => {
	// Playwright's mouse under a pointer lock moves nonsensically (editors.spec.ts): scrub without one.
	await page.addInitScript(() => {
		Element.prototype.requestPointerLock = () => Promise.reject(new Error('not in tests'));
	});
	await openLayout(page);
	await make(page, 'Workflow');
	const nodes = page.locator('.svelte-flow__node');
	await addNode(page, 'Math');
	const math = nodes.filter({ has: page.locator('[role="slider"]') }).first();
	await math.locator('.gn-header').first().click({ modifiers: ['Control', 'Shift'] });
	const viewer = nodes.filter({ hasText: 'Viewer' });
	await expect(viewer).toContainText('1'); // 0.5 + 0.5
	const before = await viewer.innerText();
	const header = page.getByRole('toolbar', { name: 'Node Editor header' });
	await header.getByRole('button', { name: 'Live', exact: true }).click();

	const field = math.getByRole('slider').first();
	const box = (await field.boundingBox())!;
	const y = box.y + box.height / 2;
	await page.mouse.move(box.x + 10, y);
	await page.mouse.down();
	for (let i = 1; i <= 20; i++) await page.mouse.move(box.x + 10 + i * 4, y);
	// Still held: the Viewer shows a dragged value already.
	await expect.poll(() => viewer.innerText()).not.toBe(before);
	await page.mouse.up();
});
