/* Zones in the node editor (docs/graph/zones/inspecting-and-editing.md#in-the-node-editor): the Add
   menu placing a pair, linked, with its region behind it, one undo step; part of one refused by
   Make Group; the pair deleted and duplicated together; a link out of a body drawn red; a body
   showing the pass its Inspection Index picks; and State Output's sidebar showing what the zone
   keeps, and resetting it. */

import type { APIRequestContext, Locator, Page } from '@playwright/test';
import { addNode, expect, openLayout, overCanvas, test, undoable } from './fixtures.ts';

const node = (page: Page, name: string) => page.locator('.svelte-flow__node').filter({ hasText: name });
const regions = (page: Page) => page.locator('.zr');

async function centre(at: Locator) {
	const b = (await at.boundingBox())!;
	return { x: b.x + b.width / 2, y: b.y + b.height / 2 };
}

test('the Add menu places a zone as a pair, linked, with its region behind it, deleted together', async ({ page }) => {
	await openLayout(page);
	const nodes = page.locator('.svelte-flow__node');
	const edges = page.locator('.svelte-flow__edge');
	await expect(nodes).toHaveCount(7);
	await addNode(page, 'Repeat Zone');

	await expect(nodes).toHaveCount(9);
	// One state item, Value, carried from Repeat Input to Repeat Output.
	await expect(edges).toHaveCount(7);
	await expect(node(page, 'Repeat Input').locator('.svelte-flow__handle.source')).toHaveCount(2);
	await expect(node(page, 'Repeat Output').getByText('Value')).toHaveCount(2);
	await expect(regions(page)).toHaveCount(1);

	// One undo step takes the pair and its links, though the links are made a frame later.
	await undoable(page, 'Add');
	await overCanvas(page);
	await page.keyboard.press('Control+z');
	await expect(nodes).toHaveCount(7);
	await expect(edges).toHaveCount(6);
	await page.keyboard.press('Control+Shift+z');
	await expect(nodes).toHaveCount(9);
	await expect(edges).toHaveCount(7);

	// Part of a zone can't be grouped. (The Add menu selects both: Alt+A first.)
	await overCanvas(page);
	await page.keyboard.press('Alt+a');
	await node(page, 'Repeat Input').getByText('Repeat Input').click();
	await overCanvas(page);
	await page.keyboard.press('Control+g');
	await expect(page.getByText(/Make Group takes a whole zone: select Repeat Output too/).first()).toBeVisible();
	await expect(nodes).toHaveCount(9);

	// Either node takes the other with it.
	await overCanvas(page);
	await page.keyboard.press('Alt+a');
	await node(page, 'Repeat Output').getByText('Repeat Output').click();
	await overCanvas(page);
	await page.keyboard.press('x');
	await expect(nodes).toHaveCount(7);
	await expect(edges).toHaveCount(6);
	await expect(regions(page)).toHaveCount(0);
});

test('duplicating one node of a zone duplicates the pair, paired with each other', async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'For Each Zone');
	await expect(regions(page)).toHaveCount(1);
	await overCanvas(page);
	await page.keyboard.press('Alt+a');
	await node(page, 'For Each Input').getByText('For Each Input').click();
	await overCanvas(page);
	await page.keyboard.press('Shift+D');
	await page.mouse.move(400, 500, { steps: 5 });
	await page.mouse.down();
	await page.mouse.up();
	await expect(node(page, 'For Each Input')).toHaveCount(2);
	await expect(node(page, 'For Each Output')).toHaveCount(2);
	// Each Input with its own Output: two zones, each with its region.
	await expect(regions(page)).toHaveCount(2);
});

test('a link out of a zone’s body is drawn red', async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'For Each Zone');
	const red = page.locator('.svelte-flow__edge-path.se--invalid');
	await expect(red).toHaveCount(0);
	const from = await centre(node(page, 'For Each Input').locator('.svelte-flow__handle[data-handleid="out:element"]'));
	const to = await centre(page.locator('.svelte-flow__node[data-id="out"] .svelte-flow__handle[data-handleid="in:text"]'));
	await page.mouse.move(from.x, from.y);
	await page.mouse.down();
	await page.mouse.move(to.x, to.y, { steps: 10 });
	await page.mouse.up();
	await expect(red).toHaveCount(1);
});

/** Text Basics with a For Each zone over three words, a Change Case and a Preview in its body,
    inspecting pass 1. */
async function withZone(request: APIRequestContext): Promise<void> {
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	const root = doc.groups[doc.root];
	const results = [{ id: 'r', name: 'Result', type: 'any' }];
	root.nodes.push(
		{ id: 'fi', type: 'logic.for_each_input', position: [-650, 450], pair: 'fo', values: { list: ['one', 'two', 'three'] } },
		{ id: 'up', type: 'text.case', position: [-300, 450], values: { case: 'upper' } },
		{ id: 'peek', type: 'utility.preview', position: [-300, 650] },
		{ id: 'fo', type: 'logic.for_each_output', position: [50, 450], items: { results }, ui: { inspect: 1 } }
	);
	root.links.push(
		{ id: 'z1', from: ['fi', 'element'], to: ['up', 'string'] },
		{ id: 'z2', from: ['up', 'string'], to: ['peek', 'value'] },
		{ id: 'z3', from: ['up', 'string'], to: ['fo', 'r'] }
	);
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
}

test('Run to Here in a body shows the pass the Inspection Index picks', async ({ page, request }) => {
	await withZone(request);
	await openLayout(page);
	await overCanvas(page);
	await page.keyboard.press('Home');
	const up = page.locator('.svelte-flow__node[data-id="up"]');
	const peek = page.locator('.svelte-flow__node[data-id="peek"]');
	const runTo = async () => {
		await up.hover();
		await up.getByRole('button', { name: 'Run to here' }).click();
	};
	await runTo();
	await expect(up.locator('.gn-fold')).toContainText('String · TWO');
	await expect(peek.locator('.gn-preview')).toContainText('TWO');

	// Pass 2, from the Output's sidebar.
	await page.locator('.svelte-flow__node[data-id="fo"]').getByText('For Each Output').click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' }).first();
	if (!(await sidebar.isVisible())) {
		await overCanvas(page);
		await page.keyboard.press('n');
	}
	await sidebar.getByRole('slider', { name: 'Inspection Index' }).focus();
	await page.keyboard.press('Enter');
	await sidebar.getByRole('textbox', { name: 'Inspection Index' }).fill('2');
	await page.keyboard.press('Enter');
	await runTo();
	await expect(up.locator('.gn-fold')).toContainText('String · THREE');
	await expect(peek.locator('.gn-preview')).toContainText('THREE');
});

test('State Output’s sidebar shows the state each run keeps, and resets it', async ({ page, request }) => {
	// Text Basics giving a count kept by a State zone: 0, then 1 more each run.
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	const root = doc.groups[doc.root];
	root.nodes.push(
		{ id: 'si', type: 'logic.state_input', position: [-650, 450], pair: 'so', values: { s: 0 } },
		{ id: 'add', type: 'math.math', position: [-300, 450], values: { b: 1 } },
		{ id: 'so', type: 'logic.state_output', position: [50, 450], items: { state: [{ id: 's', name: 'Count', type: 'float' }] } }
	);
	root.links = root.links.filter((l: { id: string }) => l.id !== 'l6');
	root.links.push(
		{ id: 'z1', from: ['si', 's'], to: ['add', 'a'] },
		{ id: 'z2', from: ['add', 'result'], to: ['so', 's'] },
		{ id: 'z3', from: ['so', 's'], to: ['out', 'text'] }
	);
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await openLayout(page);
	await overCanvas(page);
	await page.keyboard.press('Home');

	await page.locator('.svelte-flow__node[data-id="so"]').getByText('State Output').click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' }).first();
	if (!(await sidebar.isVisible())) {
		await overCanvas(page);
		await page.keyboard.press('n');
	}
	await expect(sidebar.getByText('None yet. A run that finishes keeps it.')).toBeVisible();

	// Each run's save is announced, and the sidebar follows it.
	await overCanvas(page);
	await page.keyboard.press('Control+Enter');
	await expect(sidebar.getByText('1 run', { exact: false })).toBeVisible();
	await overCanvas(page);
	await page.keyboard.press('Control+Enter');
	await expect(sidebar.getByText('2 runs', { exact: false })).toBeVisible();
	await expect(sidebar.locator('.zs-value')).toContainText('Count');
	await expect(sidebar.locator('.zs-value')).toContainText('2');

	await sidebar.getByRole('button', { name: 'Reset the state with no key' }).click();
	await expect(sidebar.getByText('None yet. A run that finishes keeps it.')).toBeVisible();
	expect(await (await request.get('/api/workflows/default-text-basics/zone-state')).json()).toEqual({ states: [], total: 0 });
});
