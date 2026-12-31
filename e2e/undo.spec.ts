/* Undo and redo (docs/editors/window/saving-and-undo.md#undo): the node editor's own, and the
   window's history for changes made through the engine. */

import { addNode, expect, menu, openLayout, overCanvas, test, undoable } from './fixtures.ts';

test('undoes and redoes adding a node', async ({ page }) => {
	await openLayout(page);
	const nodes = page.locator('.svelte-flow__node');
	// Text Basics' links are drawn once its nodes are, so they're all there to count.
	await expect(page.locator('.svelte-flow__edge')).toHaveCount(6);
	const before = await nodes.count();

	await addNode(page, 'Math');
	await expect(nodes).toHaveCount(before + 1);
	await undoable(page, 'Add Node');
	await overCanvas(page, 600, 100);
	await page.keyboard.press('Control+z');
	await expect(nodes).toHaveCount(before);
	await page.keyboard.press('Control+Shift+z');
	await expect(nodes).toHaveCount(before + 1);
});

test('undoes and redoes adding a task from the Edit menu', async ({ page, request }) => {
	const titles = async () =>
		(await (await request.get('/api/tasks')).json()).lists.flatMap(
			(l: { tasks: { title: string }[] }) => l.tasks.map((t) => t.title)
		);

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	const add = page.getByPlaceholder(/^Add a task/);
	await add.fill('Water the plants');
	await add.press('Enter');
	await expect.poll(titles).toContain('Water the plants');

	await menu(page, 'Edit', /^Undo New Task\b/);
	await expect.poll(titles).not.toContain('Water the plants');
	await menu(page, 'Edit', /^Redo New Task\b/);
	await expect.poll(titles).toContain('Water the plants');
});

test('undo inside a group keeps the links outside to the output it brings back', async ({ page }) => {
	await openLayout(page);
	const edges = page.locator('.svelte-flow__edge');
	await expect(edges).toHaveCount(6);
	await page.locator('.svelte-flow__node[data-id="join"]').click();
	await overCanvas(page);
	// Ctrl+G groups Join and enters the group; its output is linked to outside.
	await page.keyboard.press('Control+g');
	const inside = page.locator('.svelte-flow__node[data-id="join"]');
	await expect(inside).toBeVisible();
	await expect(edges).toHaveCount(4);
	// A step of its own, apart from the grouping.
	await page.waitForTimeout(400);

	await page.getByRole('toolbar', { name: 'Node Editor header' }).getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('tab', { name: 'Group' }).click();
	const rows = sidebar.getByRole('tree', { name: 'Interface' }).getByRole('treeitem');
	const count = await rows.count();
	await rows.first().click();
	await sidebar.getByRole('button', { name: 'Remove', exact: true }).click();
	await expect(rows).toHaveCount(count - 1);
	await expect(edges).toHaveCount(3);
	await undoable(page, 'Unlink');
	await overCanvas(page);
	await page.keyboard.press('Control+z');
	await expect(rows).toHaveCount(count);
	await expect(edges).toHaveCount(4);

	// Outside, the link from the group's output is there again.
	await page.keyboard.press('Control+Tab');
	await expect(inside).toHaveCount(0);
	await expect(edges).toHaveCount(6);
});

test('redoing Ctrl+G goes back into the group it made', async ({ page }) => {
	await openLayout(page);
	await expect(page.locator('.svelte-flow__edge')).toHaveCount(6);
	await page.locator('.svelte-flow__node[data-id="join"]').click();
	await overCanvas(page);
	await page.keyboard.press('Control+g');
	const exit = page.getByText('Exit group');
	await expect(exit).toBeVisible();
	await undoable(page, 'Make Group');
	await overCanvas(page);
	await page.keyboard.press('Control+z');
	await expect(exit).toHaveCount(0);
	await page.keyboard.press('Control+Shift+z');
	await expect(exit).toBeVisible();
	await expect(page.locator('.svelte-flow__node[data-id="join"]')).toBeVisible();
});

test('M and Ctrl+H are a step each, and undoing them keeps the lines and links on their sockets (H189)', async ({ page }) => {
	await openLayout(page);
	await expect(page.locator('.svelte-flow__edge')).toHaveCount(6);
	const caseNode = page.locator('.svelte-flow__node[data-id="case"]');
	const handles = caseNode.locator('.svelte-flow__handle');
	/** How far Join's link into Change Case ends from the socket it goes into, in pixels. */
	const gap = () =>
		page.evaluate(() => {
			const path = document.querySelector<SVGPathElement>('.svelte-flow__edge[data-id="l4"] path.svelte-flow__edge-path')!;
			const end = path.getPointAtLength(path.getTotalLength()).matrixTransform(path.getScreenCTM()!);
			const r = document.querySelector('[data-nodeid="case"][data-handleid="in:string"]')!.getBoundingClientRect();
			return Math.hypot(end.x - (r.left + r.width / 2), end.y - (r.top + r.height / 2));
		});
	await expect.poll(gap).toBeLessThan(4);

	await caseNode.locator('.gn-header').click();
	await overCanvas(page);
	await page.keyboard.press('m');
	await expect(caseNode.locator('.gn')).toHaveClass(/gn--muted/);
	// Its input passed through to its output, a line drawn between them.
	await expect(caseNode.locator('.gn-wires path')).toHaveCount(1);
	await undoable(page, 'Toggle Mute');
	await page.keyboard.press('Control+z');
	await expect(caseNode.locator('.gn')).not.toHaveClass(/gn--muted/);
	await expect(caseNode.locator('.gn-wires')).toHaveCount(0);
	await page.keyboard.press('Control+Shift+z');
	await expect(caseNode.locator('.gn-wires path')).toHaveCount(1);
	await page.keyboard.press('Control+z');
	await expect(caseNode.locator('.gn-wires')).toHaveCount(0);

	// Ctrl+H hides the Case menu, which moves the linked input; undoing it brings both back.
	const all = await handles.count();
	const size = (await caseNode.boundingBox())!;
	await caseNode.locator('.gn-header').click();
	await overCanvas(page);
	await page.keyboard.press('Control+h');
	await expect(handles).toHaveCount(all - 1);
	await expect.poll(gap).toBeLessThan(4);
	await undoable(page, 'Toggle Unused Sockets');
	await page.keyboard.press('Control+z');
	await expect(handles).toHaveCount(all);
	await expect.poll(gap).toBeLessThan(4);
	await expect.poll(async () => (await caseNode.boundingBox())!.height).toBeCloseTo(size.height, 0);
});

test('M and Ctrl+H pressed quickly are a step each, named as their menu items are', async ({ page }) => {
	await openLayout(page);
	await expect(page.locator('.svelte-flow__edge')).toHaveCount(6);
	const caseNode = page.locator('.svelte-flow__node[data-id="case"]');
	const handles = caseNode.locator('.svelte-flow__handle');
	const all = await handles.count();
	await caseNode.locator('.gn-header').click();
	await overCanvas(page);
	// Well inside the time an edit takes to settle.
	await page.keyboard.press('m');
	await page.waitForTimeout(150);
	await page.keyboard.press('Control+h');
	await expect(handles).toHaveCount(all - 1);
	await undoable(page, 'Toggle Unused Sockets');
	await page.keyboard.press('Control+z');
	await expect(handles).toHaveCount(all);
	await expect(caseNode.locator('.gn')).toHaveClass(/gn--muted/);
	await undoable(page, 'Toggle Mute');
	await page.keyboard.press('Control+z');
	await expect(caseNode.locator('.gn')).not.toHaveClass(/gn--muted/);

	// H is named too.
	await caseNode.locator('.gn-header').click();
	await overCanvas(page);
	await page.keyboard.press('h');
	await undoable(page, 'Toggle Collapse');
});

test('opening a workflow whose frame is fitted round its nodes makes no step and leaves it saved', async ({ page, request }) => {
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	const root = doc.groups[doc.root];
	// A frame saved without a size or a place that fits: it's fitted as its nodes are measured.
	root.nodes.push({ id: 'box', type: 'core.frame', position: [0, 0], values: {}, properties: {}, ui: { label: 'Box' } });
	for (const n of root.nodes) if (n.id === 'case' || n.id === 'join') n.parent = 'box';
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);

	await openLayout(page);
	await expect(page.locator('.svelte-flow__node[data-id="box"]')).toBeVisible();
	// Longer than an edit takes to become a step.
	await page.waitForTimeout(1000);
	await page.getByRole('button', { name: 'Edit', exact: true }).click();
	await expect(page.getByRole('menuitem', { name: /^Undo\b/ }).first()).toBeDisabled();
	await page.keyboard.press('Escape');
	const header = page.getByRole('toolbar', { name: 'Node Editor header' });
	await expect(header.getByRole('img', { name: 'Unsaved changes' })).toHaveCount(0);

	// An edit to a member, the frame fitted round it again, is still a step.
	await page.locator('.svelte-flow__node[data-id="case"] .gn-header').click();
	await overCanvas(page);
	await page.keyboard.press('Control+h');
	await undoable(page, 'Toggle Unused Sockets');
});

test('moving a node inside a frame is one step, Move, though the frame is fitted round it again', async ({ page, request }) => {
	const url = '/api/workflows/default-text-basics';
	const doc = await (await request.get(url)).json();
	const root = doc.groups[doc.root];
	root.nodes.push({ id: 'box', type: 'core.frame', position: [0, 0], values: {}, properties: {}, ui: { label: 'Box' } });
	for (const n of root.nodes) if (n.id === 'case' || n.id === 'join') n.parent = 'box';
	expect((await request.put(url, { data: doc })).ok()).toBe(true);

	await openLayout(page);
	await expect(page.locator('.svelte-flow__node[data-id="box"]')).toBeVisible();
	await page.waitForTimeout(1000);
	await page.locator('.svelte-flow__node[data-id="case"] .gn-header').click();
	await overCanvas(page, 600, 100);
	await page.keyboard.press('g');
	await overCanvas(page, 700, 250);
	await page.mouse.down();
	await page.mouse.up();
	await undoable(page, 'Move');
});

test('opening a workflow whose frame is only the wrong height fits it without a step', async ({ page, request }) => {
	const url = '/api/workflows/default-text-basics';
	const doc = await (await request.get(url)).json();
	const root = doc.groups[doc.root];
	root.nodes.push({ id: 'box', type: 'core.frame', position: [0, 0], values: {}, properties: {}, ui: { label: 'Box' } });
	for (const n of root.nodes) if (n.id === 'case' || n.id === 'join') n.parent = 'box';
	expect((await request.put(url, { data: doc })).ok()).toBe(true);

	// Fitted as it's opened, then saved with an edit, so its place and width are right.
	await openLayout(page);
	await expect(page.locator('.svelte-flow__node[data-id="box"]')).toBeVisible();
	await page.waitForTimeout(1000);
	await page.locator('.svelte-flow__node[data-id="case"] .gn-header').click();
	await overCanvas(page);
	await page.keyboard.press('m');
	await undoable(page, 'Toggle Mute');
	await page.keyboard.press('Control+s');
	const header = page.getByRole('toolbar', { name: 'Node Editor header' });
	await expect(header.getByRole('img', { name: 'Unsaved changes' })).toHaveCount(0);
	const saved = await (await request.get(url)).json();
	const box = saved.groups[saved.root].nodes.find((n: { id: string }) => n.id === 'box');
	expect(box.ui.height).toBeGreaterThan(0);
	box.ui.height += 200;
	expect((await request.put(url, { data: saved })).ok()).toBe(true);

	await page.reload();
	await expect(page.locator('.svelte-flow__node[data-id="box"]')).toBeVisible();
	await page.waitForTimeout(1000);
	await page.getByRole('button', { name: 'Edit', exact: true }).click();
	await expect(page.getByRole('menuitem', { name: /^Undo\b/ }).first()).toBeDisabled();
	await page.keyboard.press('Escape');
	await expect(header.getByRole('img', { name: 'Unsaved changes' })).toHaveCount(0);
});

test('Ctrl+Z pressed during a slow undo waits its turn: each undoes the step before, in order', async ({ page, request }) => {
	const made: { id: string }[] = [];
	for (const name of ['Turn A', 'Turn B', 'Turn C']) made.push(await (await request.post('/api/calendars', { data: { name } })).json());
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Calendar', exact: true }).click();
	const area = page.getByRole('region', { name: 'Calendar', exact: true });
	const rows = made.map((c) => page.locator(`[data-calendar="${c.id}"]`));
	if (!(await rows[0].isVisible())) await page.getByRole('button', { name: 'Calendars', exact: true }).click();
	for (const row of rows) {
		await row.click({ button: 'right' });
		await page.getByRole('menuitem', { name: 'Delete', exact: true }).click();
		const ask = page.getByRole('dialog');
		if (await ask.isVisible().catch(() => false)) await ask.getByRole('button', { name: 'Delete', exact: true }).click();
		await expect(row).toHaveCount(0);
	}

	// Undoing a deletion makes the calendar again; each answer is held a second.
	const order: string[] = [];
	await page.route('**/api/calendars', async (route) => {
		if (route.request().method() !== 'POST') return route.continue();
		order.push(route.request().postDataJSON().id);
		await new Promise((r) => setTimeout(r, 1000));
		await route.continue();
	});
	await area.hover({ position: { x: 8, y: 8 } });
	for (let i = 0; i < 3; i++) await page.keyboard.press('Control+z');
	await expect(page.locator('.sb-text', { hasText: 'Undoing Delete Calendar… · 2 more waiting' })).toBeVisible();
	await expect(page.locator('.sb-text', { hasText: 'Undoing Delete Calendar… · 1 more waiting' })).toBeVisible();
	await expect.poll(() => order, { timeout: 10_000 }).toEqual([made[2].id, made[1].id, made[0].id]);
	for (const row of rows) await expect(row).toBeVisible();
	await expect(page.locator('.sb-text', { hasText: 'Undoing' })).toHaveCount(0);
	await page.unroute('**/api/calendars');
	// The history is where three undos leave it: Redo redoes the first deletion.
	await menu(page, 'Edit', /^Redo Delete Calendar\b/);
	await expect(rows[0]).toHaveCount(0);
	await expect(rows[1]).toBeVisible();
});

test('an undo refused for good is taken out of the history, and nothing is left Not saved', async ({ page, request }) => {
	const made = await (await request.post('/api/calendars', { data: { name: 'Going' } })).json();
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Calendar', exact: true }).click();
	await page.getByText('Going', { exact: true }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: /^Delete/ }).click();
	await expect(page.getByText('Going', { exact: true })).toHaveCount(0);
	// Its id is taken, so the deletion can never be undone.
	expect((await request.post('/api/calendars', { data: { id: made.id, name: 'Other' } })).ok()).toBe(true);

	await menu(page, 'Edit', /^Undo Delete Calendar\b/);
	await expect(page.getByText("“Going” can't be brought back: another calendar has its id. It's been taken out of the undo history.").first()).toBeVisible();
	await expect(page.getByRole('toolbar', { name: 'Calendar header' }).getByText('Not saved')).toHaveCount(0);
	await page.getByRole('button', { name: 'Edit', exact: true }).click();
	await expect(page.getByRole('menuitem', { name: /^Undo Delete Calendar\b/ })).toHaveCount(0);
});
