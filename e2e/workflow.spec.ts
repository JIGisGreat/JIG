/* Build a workflow from nothing, save it and run it (docs/graph/execution/README.md). */

import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { addNode, expect, make, openLayout, overCanvas, test, undoable } from './fixtures.ts';

test('builds, saves and runs a workflow', async ({ page, request }) => {
	await openLayout(page);
	await make(page, 'Workflow');
	const nodes = page.locator('.svelte-flow__node');
	await expect(nodes).toHaveCount(2); // Group Input and Group Output

	await addNode(page, 'String');
	const text = nodes.filter({ hasText: 'String' });
	const output = nodes.filter({ hasText: 'Output' });
	await text.locator('.svelte-flow__handle.source').dragTo(output.locator('.svelte-flow__handle'));
	await expect(page.locator('.svelte-flow__edge')).toHaveCount(1);
	await text.locator('textarea').fill('hello from the suite');

	const name = page.getByRole('textbox', { name: 'Workflow name' });
	await name.fill('Suite Workflow');
	await name.press('Enter');
	await overCanvas(page, 600, 100);
	await page.keyboard.press('Control+s');
	await expect
		.poll(async () =>
			(await (await request.get('/api/workflows')).json()).map((w: { name: string }) => w.name)
		)
		.toContain('Suite Workflow');

	await page.keyboard.press('Control+Enter');
	const info = page.getByRole('toolbar', { name: 'Info header' }).locator('..');
	await expect(info).toContainText('Results of “Suite Workflow”');
	await expect(info).toContainText('hello from the suite');
});

test('a Seed set to Increment moves before each run and shows the seed it ran with', async ({ page }) => {
	await openLayout(page);
	await make(page, 'Workflow');
	const nodes = page.locator('.svelte-flow__node');
	await addNode(page, 'Seed');
	const seed = nodes.filter({ hasText: 'Each Run' });
	await seed.locator('.svelte-flow__handle.source').dragTo(nodes.filter({ hasText: 'Output' }).locator('.svelte-flow__handle'));
	await seed.getByRole('combobox', { name: /^Each Run/ }).click();
	await page.getByRole('option', { name: 'Increment', exact: true }).click();

	const info = page.getByRole('toolbar', { name: 'Info header' }).locator('..');
	for (const n of ['1', '2']) {
		await overCanvas(page, 600, 100);
		await page.keyboard.press('Control+Enter');
		await expect(seed.getByRole('slider', { name: 'Seed' })).toHaveAttribute('aria-valuenow', n);
	}
	if (process.env.JIG_SHOTS) await seed.screenshot({ path: `${process.env.JIG_SHOTS}/seed.png` });
	await expect(info).toContainText('Results of “Untitled”');

	// Each move is a step of its own: undone, the seed is the one before.
	await undoable(page, 'Move Seeds');
	await overCanvas(page, 600, 100);
	await page.keyboard.press('Control+z');
	await expect(seed.getByRole('slider', { name: 'Seed' })).toHaveAttribute('aria-valuenow', '1');
});

test('a count by Run queues that many runs, the seed moving for each', async ({ page, request }) => {
	await openLayout(page);
	await make(page, 'Workflow');
	const nodes = page.locator('.svelte-flow__node');
	await addNode(page, 'Seed');
	const seed = nodes.filter({ hasText: 'Each Run' });
	await seed.locator('.svelte-flow__handle.source').dragTo(nodes.filter({ hasText: 'Output' }).locator('.svelte-flow__handle'));
	await seed.getByRole('combobox', { name: /^Each Run/ }).click();
	await page.getByRole('option', { name: 'Increment', exact: true }).click();

	const name = page.getByRole('textbox', { name: 'Workflow name' });
	await name.fill('Counted');
	await name.press('Enter');

	const header = page.getByRole('toolbar', { name: 'Node Editor header' });
	await header.getByRole('slider', { name: 'Runs to queue' }).focus();
	await page.keyboard.press('Enter');
	await header.getByRole('textbox', { name: 'Runs to queue' }).fill('3');
	await page.keyboard.press('Enter');
	if (process.env.JIG_SHOTS) await header.screenshot({ path: `${process.env.JIG_SHOTS}/count.png` });
	await header.getByRole('button', { name: 'Run', exact: true }).click();
	await expect(seed.getByRole('slider', { name: 'Seed' })).toHaveAttribute('aria-valuenow', '3');
	type Queued = { workflow: { name: string }; status: string; outputs?: Record<string, unknown> };
	const runs = async () => ((await (await request.get('/api/queue')).json()).runs as Queued[]).filter((r) => r.workflow.name === 'Counted');
	await expect.poll(async () => (await runs()).filter((r) => r.status === 'succeeded').length).toBe(3);
});

test('Wait For waits for a duration, the queue showing until when', async ({ page }) => {
	await openLayout(page);
	await make(page, 'Workflow');
	const nodes = page.locator('.svelte-flow__node');
	await addNode(page, 'Wait For');
	const wait = nodes.filter({ hasText: 'After' });
	await wait.locator('.svelte-flow__handle.source').dragTo(nodes.filter({ hasText: 'Output' }).locator('.svelte-flow__handle'));
	await expect(wait.getByRole('slider', { name: 'Duration' })).toHaveCount(0);
	await wait.getByRole('combobox', { name: /^Wait/ }).click();
	await page.getByRole('option', { name: 'For a Duration', exact: true }).click();
	const duration = wait.getByRole('slider', { name: 'Duration' });
	await expect(duration).toBeVisible();
	await expect(wait.getByText('Time', { exact: true })).toHaveCount(0);
	await duration.focus();
	await page.keyboard.press('Enter');
	await wait.getByRole('textbox', { name: 'Duration' }).fill('3');
	await page.keyboard.press('Enter');

	await overCanvas(page, 600, 100);
	await page.keyboard.press('Control+Enter');
	await page.getByRole('button', { name: 'Run queue' }).click();
	await expect(page.getByText(/Wait For · Until \d\d:\d\d:\d\d/)).toBeVisible();
	if (process.env.JIG_SHOTS) await page.screenshot({ path: `${process.env.JIG_SHOTS}/wait.png` });
	const info = page.getByRole('toolbar', { name: 'Info header' }).locator('..');
	await expect(info).toContainText('Results of “Untitled”', { timeout: 10_000 });
});

test('runs the default workflow', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Run', exact: true }).click();
	const info = page.getByRole('toolbar', { name: 'Info header' }).locator('..');
	await expect(info).toContainText('Results of “Text Basics”');
	await expect(info).toContainText('JIG JOINS STRINGS');
});

test('a save says what changed, saving again records nothing, and repeats fold', async ({ page, request }) => {
	await openLayout(page);
	const info = page.getByRole('toolbar', { name: 'Info header' }).locator('..');
	const saves = info.locator('.ie-message').filter({ hasText: 'Saved “Text Basics”' });
	// Info keeps what earlier tests did: start it empty.
	await request.delete('/api/log');
	await expect(info.locator('.ie-row')).toHaveCount(0);
	await overCanvas(page, 600, 100);
	await page.keyboard.press('Control+s');
	await expect(page.getByText('“Text Basics” is already saved')).toBeVisible();
	await expect(saves).toHaveCount(0);

	await addNode(page, 'Math');
	await expect(page.locator('.svelte-flow__node').filter({ hasText: 'Math' })).toHaveCount(1);
	await overCanvas(page, 600, 100);
	await page.keyboard.press('Control+s');
	await expect(saves).toHaveText([/Saved “Text Basics”: added Math\b/]);
	await page.keyboard.press('Control+s');
	await expect(page.getByText('“Text Basics” is already saved').last()).toBeVisible();
	await expect(saves).toHaveCount(1);

	// Made once, then saved over three times: one row with a count, opening to each time.
	const folder = ((await (await request.get('/api/health')).json()) as { paths: { files: string } }).paths.files;
	mkdirSync(folder, { recursive: true });
	for (let i = 0; i < 4; i++) {
		await request.put('/api/files/text', { data: { path: 'note.txt', text: `try ${i}`, overwrite: true } });
	}
	const row = info.locator('.ie-row').filter({ hasText: /Saved .*note\.txt/ });
	await expect(row).toHaveCount(1);
	await expect(row.locator('.ie-count')).toHaveText('3');
	await row.getByRole('button', { name: 'Show each time' }).click();
	await expect(row.locator('.ie-times > div')).toHaveCount(3);
});

test('a run dims the route a Switch skipped until the next run or the button clears it', async ({ page, request }) => {
	// Text Basics, the workflow the Layout opens, becomes: Yes and No into a Switch, a Preview on No.
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	const text = (id: string, label: string, y: number) => ({
		id, type: 'input.string', position: [-400, y], values: { string: label.toLowerCase() }, properties: {}, ui: { label }
	});
	const link = (id: string, from: [string, string], to: [string, string]) => ({ id, from, to });
	doc.groups[doc.root].nodes = [
		text('yes', 'Yes', -100),
		text('no', 'No', 100),
		{ id: 's', type: 'logic.switch', position: [-100, 0], values: { switch: true }, properties: { data_type: 'string' } },
		{ id: 'view', type: 'utility.preview', position: [-100, 250] },
		{ id: 'out', type: 'core.group_output', position: [200, 0] }
	];
	doc.groups[doc.root].links = [
		link('l1', ['yes', 'string'], ['s', 'true']),
		link('l2', ['no', 'string'], ['s', 'false']),
		link('l3', ['no', 'string'], ['view', 'value']),
		link('l4', ['s', 'output'], ['out', 'text'])
	];
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await openLayout(page);

	const nodes = page.locator('.svelte-flow__node');
	const yes = nodes.filter({ hasText: 'Yes' });
	const no = nodes.filter({ hasText: 'No' }).filter({ hasNotText: 'Preview' });
	await overCanvas(page, 600, 100);
	await page.keyboard.press('Control+Enter');
	const info = page.getByRole('toolbar', { name: 'Info header' }).locator('..');
	await expect(info).toContainText('yes');

	await expect(no.locator('.gn')).toHaveClass(/gn--skipped/);
	await expect(no).toContainText('skipped');
	await expect(yes.locator('.gn')).not.toHaveClass(/gn--skipped/);
	await expect(page.locator('.se--skipped')).toHaveCount(2); // No into the Switch and the Preview
	await expect(nodes.filter({ hasText: 'Preview' })).toContainText("on a route a switch didn't take");
	if (process.env.JIG_SHOTS) await page.locator('.svelte-flow').first().screenshot({ path: `${process.env.JIG_SHOTS}/skipped.png` });

	// Clearing the cache leaves the dimming; the header's button, lit while there is some, clears it.
	const header = page.getByRole('toolbar', { name: 'Node Editor header' });
	await header.getByRole('button', { name: 'Cache' }).click();
	await page.getByRole('menuitem', { name: /^Clear This Workflow's Results/ }).click();
	await expect(no.locator('.gn')).toHaveClass(/gn--skipped/);
	const undim = header.getByRole('button', { name: 'Clear skipped dimming' });
	await undim.click();
	await expect(undim).toBeDisabled();
	await expect(no.locator('.gn')).not.toHaveClass(/gn--skipped/);
	await expect(page.locator('.se--skipped')).toHaveCount(0);

	// Off, the Switch takes No, and Yes is the one dimmed.
	await nodes.filter({ hasText: 'Switch' }).locator('label.switch').click();
	await overCanvas(page, 600, 100);
	await page.keyboard.press('Control+Enter');
	await expect(yes.locator('.gn')).toHaveClass(/gn--skipped/);
	await expect(no.locator('.gn')).not.toHaveClass(/gn--skipped/);
	await expect(page.locator('.se--skipped')).toHaveCount(1);
	const preview = nodes.filter({ hasText: 'Preview' });
	await expect(preview.locator('.gn-preview')).toContainText('no');

	// On again, the Preview that had No's value says it wasn't evaluated, not the old value.
	await nodes.filter({ hasText: 'Switch' }).locator('label.switch').click();
	await overCanvas(page, 600, 100);
	await page.keyboard.press('Control+Enter');
	await expect(no.locator('.gn')).toHaveClass(/gn--skipped/);
	await expect(preview).toContainText("on a route a switch didn't take");
});

test('a link out of a group dims when the output it comes from was skipped', async ({ page, request }) => {
	// Text Basics becomes a group giving Yes and No, both into a Switch that takes Yes.
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	const text = (id: string, label: string, y: number) => ({
		id, type: 'input.string', position: [-400, y], values: { string: label.toLowerCase() }, properties: {}, ui: { label }
	});
	const link = (id: string, from: [string, string], to: [string, string]) => ({ id, from, to });
	const sock = (id: string) => ({ id, name: id, type: 'string' });
	doc.groups.pair = {
		name: 'Pair',
		interface: { inputs: [], outputs: [sock('a'), sock('b')] },
		nodes: [text('yes', 'Yes', -100), text('no', 'No', 100), { id: 'out', type: 'core.group_output', position: [0, 0] }],
		links: [link('p1', ['yes', 'string'], ['out', 'a']), link('p2', ['no', 'string'], ['out', 'b'])]
	};
	doc.groups[doc.root].nodes = [
		{ id: 'p', type: 'core.group', group: 'pair', position: [-400, 0] },
		{ id: 's', type: 'logic.switch', position: [-100, 0], values: { switch: true }, properties: { data_type: 'string' } },
		{ id: 'out', type: 'core.group_output', position: [200, 0] }
	];
	doc.groups[doc.root].links = [
		link('l1', ['p', 'a'], ['s', 'true']),
		link('l2', ['p', 'b'], ['s', 'false']),
		link('l3', ['s', 'output'], ['out', 'text'])
	];
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await openLayout(page);

	await overCanvas(page, 600, 100);
	await page.keyboard.press('Control+Enter');
	const info = page.getByRole('toolbar', { name: 'Info header' }).locator('..');
	await expect(info).toContainText('yes');
	// The group ran in part, so it isn't dimmed, but its No output's link is.
	await expect(page.locator('.svelte-flow__node').filter({ hasText: 'Pair' }).locator('.gn')).not.toHaveClass(/gn--skipped/);
	await expect(page.locator('.se--skipped')).toHaveCount(1);
	await expect(page.locator('.svelte-flow__edge').filter({ has: page.locator('.se--skipped') })).toHaveAttribute('data-id', 'l2');
});

test('an open workflow reloads when another program changes its file (Q29 36ca)', async ({ page, request }) => {
	await openLayout(page);
	const name = page.getByRole('textbox', { name: 'Workflow name' });
	await expect(name).toHaveValue('Text Basics');
	const { paths } = await (await request.get('/api/health')).json();
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	// Written until it's heard: what Delete Everything did before the test is JIG's own for a moment.
	let n = 0;
	await expect(async () => {
		writeFileSync(join(paths.workflows, 'default-text-basics.json'), JSON.stringify({ ...doc, name: `Edited ${++n}` }));
		await expect(name).toHaveValue(`Edited ${n}`, { timeout: 2000 });
	}).toPass();
	await expect(page.getByRole('toolbar', { name: 'Info header' }).locator('..')).toContainText('it was changed elsewhere');
});

test('a run follows into an open workflow as an undo step, never over unsaved changes (Q2)', async ({ page, request }) => {
	await openLayout(page);
	const name = page.getByRole('textbox', { name: 'Workflow name' });
	await expect(name).toHaveValue('Text Basics');
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	// A workflow whose Save Workflow saves over the one open, as an agent's would.
	const saving = (named: string) => ({
		id: 'runner',
		name: 'Runner',
		root: 'main',
		groups: {
			main: {
				name: 'Runner',
				interface: { inputs: [], outputs: [{ id: 'so_1', name: 'Workflow', type: 'string' }] },
				nodes: [
					{ id: 'save', type: 'workflows.save', values: { document: { ...doc, name: named }, workflow: 'default-text-basics' } },
					{ id: 'out', type: 'core.group_output' }
				],
				links: [{ id: 'l1', from: ['save', 'workflow'], to: ['out', 'so_1'] }]
			}
		}
	});
	expect((await request.post('/api/run', { data: { workflow: saving('Saved by Run') } })).ok()).toBe(true);
	// Without unsaved changes it follows, one step named for who saved.
	await expect(name).toHaveValue('Saved by Run');
	await undoable(page, 'Save by “Runner');
	await overCanvas(page);
	await page.keyboard.press('Control+z');
	await expect(name).toHaveValue('Text Basics');
	await expect(page.getByRole('img', { name: 'Unsaved changes' })).toBeVisible();
	// Now it has unsaved changes, so the next run's save is refused and nothing changes.
	await expect(async () => {
		expect((await request.post('/api/run', { data: { workflow: saving('Saved Again') } })).ok()).toBe(true);
		await expect(page.getByRole('toolbar', { name: 'Info header' }).locator('..')).toContainText('open with unsaved changes', { timeout: 2000 });
	}).toPass();
	expect((await (await request.get('/api/workflows/default-text-basics')).json()).name).toBe('Saved by Run');
	await expect(name).toHaveValue('Text Basics');
});

test('a workflow open without unsaved changes that a run locks is shown locked', async ({ page, request }) => {
	await openLayout(page);
	await expect(page.getByRole('textbox', { name: 'Workflow name' })).toHaveValue('Text Basics');
	const locking = {
		id: 'locker',
		name: 'Locker',
		root: 'main',
		groups: {
			main: {
				name: 'Locker',
				interface: { inputs: [], outputs: [{ id: 'so_1', name: 'Workflow', type: 'string' }] },
				nodes: [
					{ id: 'lock', type: 'workflows.lock', values: { workflow: 'default-text-basics' } },
					{ id: 'out', type: 'core.group_output' }
				],
				links: [{ id: 'l1', from: ['lock', 'workflow'], to: ['out', 'so_1'] }]
			}
		}
	};
	expect((await request.post('/api/run', { data: { workflow: locking } })).ok()).toBe(true);
	await expect(page.getByRole('note').filter({ hasText: 'Locked: read-only' })).toBeVisible();
	expect((await (await request.get('/api/workflows/default-text-basics')).json()).locked).toBe(true);
});
