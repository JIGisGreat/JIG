/* The node editor's QA fixes (H162): a click on a selected node and on its widget, N's tab, why a link was refused,
   Ctrl+C in the status bar, a number field's refusal, duplicate result names, the Containers
   domain, the rename's dot and a long name, no second Output offered, the Run tooltip and the Input's hint, a deep group
   path, a failed node's Preview, a run kept over a reload, and an empty File kept as saved. */

import type { Page } from '@playwright/test';
import { addNode, expect, make, openLayout, overCanvas, test } from './fixtures.ts';

const nodes = (page: Page) => page.locator('.svelte-flow__node');
const status = (page: Page) => page.getByRole('status');

test('a click on a node already selected with others selects only it (QA-59)', async ({ page }) => {
	await openLayout(page);
	await make(page, 'Workflow');
	await addNode(page, 'String');
	await addNode(page, 'Math');
	await overCanvas(page);
	await page.keyboard.press('a');
	await expect(page.locator('.svelte-flow__node.selected')).not.toHaveCount(1);
	await nodes(page).filter({ hasText: 'Math' }).locator('.gn-header').first().click();
	await expect(page.locator('.svelte-flow__node.selected')).toHaveCount(1);
});

test('a click on a widget of a node selected with others keeps them selected (QA-59)', async ({ page }) => {
	await openLayout(page);
	await make(page, 'Workflow');
	await addNode(page, 'String');
	await addNode(page, 'Math');
	await overCanvas(page);
	await page.keyboard.press('a');
	const selected = page.locator('.svelte-flow__node.selected');
	const all = await selected.count();
	expect(all).toBeGreaterThan(1);
	await nodes(page).filter({ hasText: 'String' }).locator('input, textarea').first().click();
	await expect(selected).toHaveCount(all);
});

test('N with a node selected opens the sidebar on the Node tab (QA-65)', async ({ page }) => {
	await openLayout(page);
	await make(page, 'Workflow');
	await addNode(page, 'String');
	await overCanvas(page);
	await page.keyboard.press('n');
	await page.getByRole('tab', { name: 'Workflow', exact: true }).click();
	await page.keyboard.press('n');
	await expect(page.getByRole('tab', { name: 'Workflow', exact: true })).toHaveCount(0);
	await nodes(page).filter({ hasText: 'String' }).locator('.gn-header').first().click();
	await overCanvas(page);
	await page.keyboard.press('n');
	await expect(page.getByRole('tab', { name: 'Node', exact: true })).toHaveAttribute('aria-selected', 'true');
});

test('a link let go on a socket it does not fit says why in the status bar (Q-18)', async ({ page }) => {
	await openLayout(page);
	await make(page, 'Workflow');
	await addNode(page, 'Change Case');
	await overCanvas(page, 600, 300);
	await addNode(page, 'Change Case');
	const [a, b] = [nodes(page).filter({ hasText: 'Change Case' }).nth(0), nodes(page).filter({ hasText: 'Change Case' }).nth(1)];
	await a.locator('.svelte-flow__handle.source').first().dragTo(b.locator('.svelte-flow__handle.target').first());
	await b.locator('.svelte-flow__handle.source').first().dragTo(a.locator('.svelte-flow__handle.target').first());
	await expect(status(page)).toContainText('That link would make a loop');
});

test('Ctrl+C says what it copied in the status bar only (Q-20e)', async ({ page }) => {
	await openLayout(page);
	await make(page, 'Workflow');
	await addNode(page, 'String');
	await overCanvas(page);
	await page.keyboard.press('Control+c');
	await expect(status(page)).toContainText('Copied 1 node.');
	await expect(page.locator('.toast-message')).toHaveCount(0);
	// Once in sight: the status bar's hidden announcement (role=status) is its twin for screen readers.
	await expect(page.getByText('Copied 1 node.').and(page.locator(':not(.sr-only)'))).toHaveCount(1);
});

test('a number field says what it could not read, and keeps its value (QA-69)', async ({ page }) => {
	await openLayout(page);
	await make(page, 'Workflow');
	await addNode(page, 'Math');
	const field = nodes(page).filter({ hasText: 'Math' }).getByRole('slider').first();
	const before = await field.innerText();
	await field.click();
	await page.keyboard.press('Control+a');
	await page.keyboard.type('1/0');
	await page.keyboard.press('Enter');
	await expect(nodes(page).filter({ hasText: 'Math' }).locator('.nf.is-rejected')).toHaveCount(1);
	await expect(field).toHaveText(before);
});

test('two results with one name are numbered, as Blender names duplicates (Q-20b)', async ({ page }) => {
	await openLayout(page);
	await make(page, 'Workflow');
	await addNode(page, 'String');
	await overCanvas(page, 300, 380);
	await addNode(page, 'String');
	const out = nodes(page).filter({ hasText: 'Output' }).filter({ hasNotText: 'String Input' }).last();
	const strings = nodes(page).filter({ has: page.locator('textarea') });
	for (const i of [0, 1]) await strings.nth(i).locator('.svelte-flow__handle.source').first().dragTo(out.locator('.svelte-flow__handle.target').last());
	await expect(out).toContainText('String.001');
});

test('the Add menu has a Containers domain, not a heading under System (Q-20d)', async ({ page }) => {
	await openLayout(page);
	await overCanvas(page);
	await page.keyboard.press('Shift+A');
	await expect(page.getByRole('tab', { name: 'Containers', exact: true })).toBeVisible();
});

test('renaming a workflow shows the unsaved dot until it is saved (Q-20g)', async ({ page }) => {
	await openLayout(page);
	const header = page.getByRole('toolbar', { name: 'Node Editor header' });
	const name = header.getByRole('textbox', { name: 'Workflow name' });
	await name.fill('Renamed');
	await name.press('Enter');
	await expect(header.getByRole('img', { name: 'Unsaved changes' })).toBeVisible();
});

test('a Load File saved from the editor keeps its empty File, not the old default', async ({ page, request }) => {
	await openLayout(page);
	await addNode(page, 'Load File');
	await overCanvas(page);
	await page.keyboard.press('Control+s');
	type Saved = { groups: Record<string, { nodes: { type: string; values?: Record<string, unknown> }[] }> };
	const load = async () => {
		const doc = (await (await request.get('/api/workflows/default-text-basics')).json()) as Saved;
		return Object.values(doc.groups).flatMap((g) => g.nodes).find((n) => n.type === 'file.load');
	};
	await expect.poll(async () => (await load()) !== undefined).toBe(true);
	expect((await load())?.values?.file ?? '').toBe('');
});

test('a Preview after a node that failed names it (QA-62)', async ({ page, request }) => {
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	const root = doc.groups[doc.root];
	root.interface = { inputs: [], outputs: [{ id: 'name', name: 'Name', type: 'string' }] };
	root.nodes = [
		{ id: 'load', type: 'file.load', position: [-500, 0], values: {} },
		{ id: 'see', type: 'utility.preview', position: [-100, 200] },
		{ id: 'out', type: 'core.group_output', position: [200, 0] }
	];
	root.links = [
		{ id: 'l1', from: ['load', 'name'], to: ['see', 'value'] },
		{ id: 'l2', from: ['load', 'name'], to: ['out', 'name'] }
	];
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await openLayout(page);
	await page.getByRole('button', { name: 'Run', exact: true }).click();
	await expect(nodes(page).filter({ hasText: 'Preview' })).toContainText('Not evaluated: Load File failed');
});

test('after a reload during a run the header offers Cancel (QA-63)', async ({ page, request }) => {
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	const root = doc.groups[doc.root];
	root.interface = { inputs: [], outputs: [{ id: 'v', name: 'Value', type: 'string' }] };
	root.nodes = [
		{ id: 'wait', type: 'logic.wait_for', position: [-300, 0], values: { wait: 'duration', duration: 30, value: 'x' } },
		{ id: 'out', type: 'core.group_output', position: [200, 0] }
	];
	root.links = [{ id: 'l1', from: ['wait', 'value'], to: ['out', 'v'] }];
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await openLayout(page);
	const header = page.getByRole('toolbar', { name: 'Node Editor header' });
	await header.getByRole('button', { name: 'Run', exact: true }).click();
	await expect(header.getByRole('button', { name: /Cancel/ }).first()).toBeVisible();
	await page.reload();
	await expect(header.getByRole('button', { name: /Cancel/ }).first()).toBeVisible();
	await header.getByRole('button', { name: /Cancel/ }).first().click();
});

test('the Add menu does not offer a second Output (QA-67)', async ({ page }) => {
	await openLayout(page);
	await overCanvas(page);
	await page.keyboard.press('Shift+A');
	await page.keyboard.type('Output');
	await expect(page.getByRole('menuitem', { name: /^Read Container Logs/ })).toBeVisible(); // the search ran
	await expect(page.getByRole('menuitem', { name: /^Output( |$)/ })).toHaveCount(0);
});

test('the Run button says where a workflow\u2019s parameters are set (Q-19b)', async ({ page, request }) => {
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	doc.groups[doc.root].interface.inputs = [{ id: 'text', name: 'Text', type: 'string' }];
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await openLayout(page);
	const header = page.getByRole('toolbar', { name: 'Node Editor header' });
	await header.getByRole('button', { name: 'Run', exact: true }).hover();
	await expect(page.getByRole('tooltip')).toContainText('sidebar (N) \u203a Workflow');
});

test('the workflow\u2019s Input points to the sidebar only once it has parameters', async ({ page, request }) => {
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	doc.groups[doc.root].nodes.push({ id: 'gin', type: 'core.group_input', position: [-400, 0] });
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await openLayout(page);
	const input = nodes(page).filter({ hasText: 'Input' }).filter({ has: page.locator('.gn-header') }).first();
	await expect(page.locator('.gn-hint')).toHaveCount(0);
	doc.groups[doc.root].interface.inputs = [{ id: 'text', name: 'Text', type: 'string' }];
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await page.reload();
	await expect(input.locator('.gn-hint')).toBeVisible();
});

test('a long name typed is cut to 256 characters by the engine as it saves (Q-31)', async ({ page, request }) => {
	await openLayout(page);
	const header = page.getByRole('toolbar', { name: 'Node Editor header' });
	const name = header.getByRole('textbox', { name: 'Workflow name' });
	await name.fill('\u{1F3F4}\u{E0067}\u{E0062}\u{E0073}\u{E0063}\u{E0074}\u{E007F} ' + 'x'.repeat(300));
	await name.press('Enter');
	await overCanvas(page);
	await page.keyboard.press('Control+s');
	await expect(header.getByRole('img', { name: 'Unsaved changes' })).toHaveCount(0);
	const saved = await (await request.get('/api/workflows/default-text-basics')).json();
	expect([...saved.name].length).toBe(256);
	expect(saved.name.startsWith('\u{1F3F4}\u{E0067}')).toBe(true);
});

test('a deep group path shows its first group, an ellipsis and its last two (QA-70)', async ({ page }) => {
	await openLayout(page);
	for (let i = 0; i < 5; i++) {
		await addNode(page, 'String');  // the new node is the selection
		await overCanvas(page);
		await page.keyboard.press('Control+g');  // makes the group and goes into it
	}
	const path = page.getByRole('navigation', { name: 'Group path' });
	await expect(path.getByText('…')).toBeVisible();
	await expect(path.getByRole('button')).toHaveCount(3)  // the first, the ellipsis and the one before the current;
});
