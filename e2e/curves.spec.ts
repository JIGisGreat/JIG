/* A Curve socket's widget, Blender's curve widget (docs/graph/nodes/input-widgets.md#curves): on
   RGB Curves, a click on the curve adds a point, dragging moves it, its X and Y show where, and
   Delete takes it away; the channels' tabs pick the curve edited. */

import { addNode, expect, openLayout, test } from './fixtures.ts';

test("RGB Curves' curve takes a point, moves it and deletes it", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'RGB Curves');
	const node = page.locator('.svelte-flow__node').filter({ hasText: 'RGB Curves' });
	const graph = node.getByRole('img', { name: 'Combined channels' });
	await expect(graph).toBeVisible();
	const box = (await graph.boundingBox())!;

	// The middle of the line from (0, 0) to (1, 1) is on the curve.
	await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
	await page.mouse.down();
	await page.mouse.move(box.x + box.width / 2, box.y + box.height / 4, { steps: 4 });
	await page.mouse.up();
	const y = node.getByRole('slider', { name: 'Y', exact: true });
	await expect(y).toHaveAttribute('aria-valuenow', /^0\.7/);

	await node.getByRole('button', { name: 'Delete points' }).click();
	await expect(y).toHaveCount(0);

	await node.getByText('R', { exact: true }).click();
	await expect(node.getByRole('img', { name: 'Red channel' })).toBeVisible();
});
