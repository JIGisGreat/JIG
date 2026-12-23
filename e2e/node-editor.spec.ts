/* The node editor's canvas and toolbar (docs/editors/node-editor/README.md): what only the browser
 * shows. */

import { addNode, expect, openLayout, test } from './fixtures.ts';

const handle = (node: string, id: string) => `[data-nodeid="${node}"][data-handleid="${id}"]`;

test('pressing a linked input picks its link up (2daa)', async ({ page }) => {
	await openLayout(page);
	const edges = page.locator('.svelte-flow__edge');
	await expect(edges).toHaveCount(6);
	const from = (await page.locator(handle('case', 'in:string')).boundingBox())!;
	const to = (await page.locator(handle('out', 'in:text')).boundingBox())!;

	await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
	await page.mouse.down();
	await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, { steps: 10 });
	// The link follows the pointer from its output, not a new one from the input.
	await expect(page.locator('.connectingfrom')).toHaveAttribute('data-handleid', 'out:string');
	await expect(page.locator('.connectingfrom')).toHaveAttribute('data-nodeid', 'join');
	await page.mouse.up();

	const names = await edges.evaluateAll((els) => els.map((e) => e.querySelector('.svelte-flow__edge-interaction')?.getAttribute('aria-label')));
	expect(names).toContain('Link from Join Strings to Output');
	expect(names).not.toContain('Link from Join Strings to Change Case');
	expect(names).not.toContain('Link from Change Case to Output');
});

test('the toolbar keeps collapsed categories when it reopens (2979)', async ({ page }) => {
	await openLayout(page);
	const toolbar = page.getByRole('complementary', { name: 'Toolbar' }).first();
	const entry = toolbar.getByRole('button', { name: 'Map Range', exact: true });
	await expect(entry).toBeVisible();
	await toolbar.locator('summary', { hasText: 'Utilities › Math' }).click();
	await expect(entry).toHaveCount(0);

	const button = page.getByRole('button', { name: 'Toolbar', exact: true });
	await button.click();
	await expect(toolbar).toHaveCount(0);
	await button.click();
	await expect(toolbar.getByRole('button', { name: 'Format String', exact: true })).toBeVisible();
	await expect(entry).toHaveCount(0);
});

test('a middle click pastes only into a text field (255e)', async ({ page }) => {
	await openLayout(page);
	const prevented = (selector: string) =>
		page.locator(selector).first().evaluate((el) => {
			const e = new MouseEvent('auxclick', { button: 1, bubbles: true, cancelable: true });
			el.dispatchEvent(e);
			return e.defaultPrevented;
		});
	expect(await prevented('.svelte-flow__pane')).toBe(true);
	expect(await prevented('.svelte-flow__node textarea')).toBe(false);
});

test('a behaviour keeps outputs that aren’t its reply on a Group Output (ae3d)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('toolbar', { name: 'Node Editor header' }).getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('tab', { name: 'Workflow' }).click();
	// Text Basics gives its Text; add a number beside it, then make it a behaviour.
	await sidebar.getByRole('button', { name: 'Add', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Output', exact: true }).click();
	await sidebar.locator('label').filter({ has: page.getByRole('radio', { name: 'Behaviour' }) }).click();

	const nodes = page.locator('.svelte-flow__node');
	const linkedFrom = (into: string) => page.locator(`.svelte-flow__edge-interaction[aria-label="Link from Change Case to ${into}"]`);
	const agentOutput = nodes.filter({ hasText: 'Agent Output' });
	await expect(agentOutput).toHaveCount(1);
	// The Text went to the Reply; the number stayed on the Group Output, its only socket.
	await expect(linkedFrom('Agent Output')).toHaveCount(1);
	const groupOutput = page.locator('.svelte-flow__node[data-id="out"]');
	await expect(groupOutput.locator('[data-handleid^="in:so"]')).toHaveCount(1);
	await expect(groupOutput.locator('[data-handleid^="in:agent_"]')).toHaveCount(0);

	// Back to a workflow, both are one Output again: the Reply and History as ordinary
	// outputs, the number, and the Text's link.
	await sidebar.locator('label').filter({ has: page.getByRole('radio', { name: 'Workflow' }) }).click();
	await expect(nodes.filter({ hasText: 'Agent Output' })).toHaveCount(0);
	const output = nodes.filter({ has: page.locator('[data-handleid^="in:so"]') });
	await expect(output).toHaveCount(1);
	await expect(output.locator('[data-handleid^="in:so"]')).toHaveCount(3);
	await expect(linkedFrom('Output')).toHaveCount(1);
});

test('closing straight after an edit asks about it (S11)', async ({ page }) => {
	await openLayout(page);
	// Changes are compared once they settle, but asked for at once they're compared there and then.
	await addNode(page, 'Math');
	await page.getByRole('button', { name: 'Close workflow' }).click();
	await expect(page.getByRole('dialog', { name: 'Close without saving?' })).toBeVisible();
});

test('the unsaved dot is drawn whole, inside the name', async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Math');
	const dot = page.getByRole('img', { name: 'Unsaved changes' });
	await expect(dot).toBeVisible();
	const [d, field] = await dot.evaluate((el) => [el, el.closest('.field-wrap')!].map((e) => e.getBoundingClientRect()));
	expect(d.left).toBeGreaterThanOrEqual(field.left);
	expect(d.right).toBeLessThanOrEqual(field.right);
});
