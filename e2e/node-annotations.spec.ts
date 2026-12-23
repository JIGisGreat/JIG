/* Annotations in the Node Editor (docs/editors/annotations.md#in-the-node-editor): Blender's
   Annotate tool and keys over the nodes, strokes kept in the group shown, undone as edits are, and
   nothing drawn in a locked workflow. */

import type { APIRequestContext, Page } from '@playwright/test';
import { expect, menu, openLayout, overCanvas, test, undoable } from './fixtures.ts';

const drawn = (page: Page) => page.locator('.svelte-flow svg.sl polyline');
const tool = (page: Page, name: string) => page.getByRole('toolbar', { name: 'Annotate' }).getByRole('button', { name, exact: true });

/** An empty place on the canvas: below the middle of the graph. */
async function empty(page: Page) {
	const pane = (await page.locator('.svelte-flow__pane').first().boundingBox())!;
	return { x: pane.x + pane.width / 2, y: pane.y + pane.height - 80 };
}

async function drag(page: Page, from: { x: number; y: number }, dx: number, dy: number, button: 'left' | 'right' = 'left') {
	await page.mouse.move(from.x, from.y);
	await page.mouse.down({ button });
	await page.mouse.move(from.x + dx / 2, from.y + dy / 2 + 20, { steps: 8 });
	await page.mouse.move(from.x + dx, from.y + dy, { steps: 8 });
	await page.mouse.up({ button });
}

type Saved = { groups: Record<string, { annotations?: { points: number[] }[] }> };

/** The strokes of every saved workflow's groups. */
async function saved(request: APIRequestContext): Promise<number> {
	const list: { id: string }[] = await (await request.get('/api/workflows')).json();
	let n = 0;
	for (const w of list) {
		const doc: Saved = await (await request.get(`/api/workflows/${w.id}`)).json();
		for (const g of Object.values(doc.groups ?? {})) n += g.annotations?.length ?? 0;
	}
	return n;
}

test('the toolbar’s Annotate draws over the nodes, an undo step saved with the workflow (12b0)', async ({ page, request }) => {
	await openLayout(page);
	await tool(page, 'Annotate').click();
	await expect(page.getByRole('toolbar', { name: 'Annotate' }).getByRole('button', { name: 'Colour' })).toBeVisible();
	const at = await empty(page);
	await drag(page, { x: at.x - 60, y: at.y }, 120, 0);
	await expect(drawn(page)).toHaveCount(1);
	await undoable(page, 'Annotate');

	// Over a node it draws too, and the node stays where it was.
	const node = page.locator('.svelte-flow__node').first();
	const was = (await node.boundingBox())!;
	await drag(page, { x: was.x + was.width / 2, y: was.y + 8 }, 40, 30);
	await expect(drawn(page)).toHaveCount(2);
	expect((await node.boundingBox())!.x).toBeCloseTo(was.x, 0);
	// Its step comes once the edit settles.
	await page.waitForTimeout(800);

	await page.keyboard.press('Control+z');
	await expect(drawn(page)).toHaveCount(1);
	await page.keyboard.press('Control+Shift+z');
	await expect(drawn(page)).toHaveCount(2);

	await overCanvas(page);
	await page.keyboard.press('Control+s');
	await expect.poll(() => saved(request)).toBe(2);

	// Select is the usual again: a drag on empty space draws nothing.
	await tool(page, 'Select').click();
	await drag(page, { x: at.x - 60, y: at.y + 20 }, 120, 0);
	await expect(drawn(page)).toHaveCount(2);
});

test('D, Alt+D and D with a right-drag draw, draw a line and erase; Delete Annotations clears them', async ({ page }) => {
	await openLayout(page);
	const at = await empty(page);
	await page.mouse.move(at.x, at.y);
	await page.keyboard.down('d');
	await drag(page, { x: at.x - 80, y: at.y - 30 }, 160, 0);
	await page.keyboard.up('d');
	await expect(drawn(page)).toHaveCount(1);

	await page.keyboard.down('Alt');
	await page.keyboard.down('d');
	await drag(page, { x: at.x - 80, y: at.y + 20 }, 160, 0);
	await page.keyboard.up('d');
	await page.keyboard.up('Alt');
	await expect(drawn(page)).toHaveCount(2);

	// Erasing across the line's middle leaves its two ends, and no menu.
	await page.keyboard.down('d');
	await drag(page, { x: at.x, y: at.y + 14 }, 0, 30, 'right');
	await page.keyboard.up('d');
	await expect(drawn(page)).toHaveCount(3);
	await expect(page.locator('.pm')).toHaveCount(0);
	await undoable(page, 'Erase Annotation');

	await page.mouse.click(at.x + 40, at.y + 60, { button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete Annotations' }).click();
	await expect(drawn(page)).toHaveCount(0);
	await undoable(page, 'Delete Annotations');
});

test('a locked workflow’s annotations can’t be changed', async ({ page }) => {
	await openLayout(page);
	const at = await empty(page);
	await page.mouse.move(at.x, at.y);
	await page.keyboard.down('d');
	await drag(page, { x: at.x - 60, y: at.y }, 120, 0);
	await page.keyboard.up('d');
	await expect(drawn(page)).toHaveCount(1);

	await menu(page, 'Node', 'Lock Workflow');
	await expect(tool(page, 'Annotate')).toBeDisabled();
	await page.keyboard.down('d');
	await drag(page, { x: at.x - 60, y: at.y + 30 }, 120, 0);
	await page.keyboard.up('d');
	await expect(drawn(page)).toHaveCount(1);
	await page.mouse.click(at.x + 40, at.y + 60, { button: 'right' });
	await expect(page.locator('.pm')).toBeVisible();
	await expect(page.getByRole('menuitem', { name: 'Delete Annotations' })).toHaveCount(0);
});
