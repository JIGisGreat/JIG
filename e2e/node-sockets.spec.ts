/* Node inputs that help fill themselves (docs/graph/nodes/README.md): a date field's calendar button, who a task is for,
   Format String's and Fill Prompt's inputs following their text, inputs shown only for the menu values that use
   them, and what an empty item socket adds, an output list's too. */

import type { Locator, Page } from '@playwright/test';
import { addNode, expect, make, openLayout, overCanvas, test } from './fixtures.ts';

/** A node's output sockets, by their ids. */
const outputs = (node: Locator) =>
	node.locator('.svelte-flow__handle.source').evaluateAll((els) => els.map((e) => e.getAttribute('data-handleid')));

const createTask = (page: Page) => page.locator('.svelte-flow__node').filter({ hasText: 'Create Task' });

test("Create Task's Due picks a day from its calendar and its Assignee suggests who", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Create Task');
	const due = createTask(page).getByRole('textbox', { name: 'Due' });

	// A time already there is kept.
	await due.fill('2026-10-06T17:00');
	await createTask(page).getByRole('button', { name: 'Choose Due', exact: true }).click();
	await page.getByRole('dialog', { name: 'Date picker' }).getByRole('button', { name: 'October 20, 2026' }).click();
	await expect(due).toHaveValue('2026-10-20T17:00');

	const assignee = createTask(page).getByRole('combobox', { name: 'Assignee' });
	await expect(assignee).toHaveValue('You');
	await createTask(page).getByRole('button', { name: 'Show all Assignee options' }).click();
	await expect(page.getByRole('option', { name: /This Agent/ })).toBeVisible();
});

test("Format String's inputs follow its placeholders, keeping each one's value by name", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Format String');
	const fs = page.locator('.svelte-flow__node').filter({ hasText: 'Format String' });
	const format = fs.getByRole('textbox', { name: 'Format' });
	// The inputs' names, in order, less the Format's.
	const names = () =>
		fs.getByRole('textbox').evaluateAll((els) =>
			els.map((e) => (e as HTMLInputElement).labels?.[0]?.textContent?.trim() ?? '').filter((n) => n !== 'Format')
		);

	// A new one has its default text's.
	await expect(fs.getByRole('textbox', { name: 'name', exact: true })).toBeVisible();
	await fs.getByRole('textbox', { name: 'name', exact: true }).fill('Ada');

	// A new placeholder before it comes first; Name keeps its value.
	await format.fill('{greeting}, {name}!');
	await expect.poll(names).toEqual(['greeting', 'name']);
	await expect(fs.getByRole('textbox', { name: 'name', exact: true })).toHaveValue('Ada');

	// Renamed in place, it's the same input; a placeholder deleted takes its input.
	await format.fill('{greeting}, {who}!');
	await expect(fs.getByRole('textbox', { name: 'who', exact: true })).toHaveValue('Ada');
	await format.fill('{who}!');
	await expect.poll(names).toEqual(['who']);

	// A brace being typed leaves them as they are.
	await format.fill('{who}! {');
	await expect.poll(names).toEqual(['who']);
});

test("Fill Prompt's Variables follow the prompt chosen, with their types and defaults (79e3)", async ({ page, request }) => {
	await request.post('/api/prompts', {
		data: { name: 'Lines', template: 'Write {count} lines about {topic}.', variables: [{ name: 'count', type: 'int', default: 3 }] }
	});
	await openLayout(page);
	await addNode(page, 'Fill Prompt');
	const fp = page.locator('.svelte-flow__node').filter({ hasText: 'Fill Prompt' });
	// The variables' inputs' names, in order.
	const names = () =>
		fp.locator('[role=slider], input:not([role])').evaluateAll((els) =>
			els.map((e) => {
				const by = e.getAttribute('aria-labelledby');
				const label = by ? document.getElementById(by) : (e as HTMLInputElement).labels?.[0];
				return e.getAttribute('aria-label') ?? label?.textContent?.trim() ?? '';
			})
		);

	await fp.getByRole('combobox', { name: 'Prompt' }).click();
	await page.getByRole('button', { name: 'Show all Prompt options' }).click();
	await page.getByRole('option', { name: 'Lines' }).click();
	await expect.poll(names).toEqual(['count', 'topic']);
	await expect(fp.getByRole('slider', { name: 'count', exact: true })).toHaveAttribute('aria-valuenow', '3');
});

test("Save Text shows only the inputs its If Exists uses, on the node and in the Node tab", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Save Text');
	const st = page.locator('.svelte-flow__node').filter({ hasText: 'Save Text' });
	const tab = page.getByRole('complementary', { name: 'Sidebar' }).first();
	await overCanvas(page);
	await page.keyboard.press('n');
	await st.getByText('Save Text', { exact: true }).click();
	const shown = async (where: typeof st, delimiter: boolean, separator: boolean) => {
		await expect(where.getByRole('textbox', { name: 'Delimiter' })).toBeVisible({ visible: delimiter });
		await expect(where.getByRole('slider', { name: 'Padding' })).toBeVisible({ visible: delimiter });
		await expect(where.getByRole('textbox', { name: 'Separator' })).toBeVisible({ visible: separator });
	};
	const choose = async (value: string) => {
		await st.getByRole('combobox', { name: /^If Exists:/ }).click();
		await page.getByRole('option', { name: value, exact: true }).click();
	};

	// Overwrite uses none of them.
	await expect(st.getByRole('textbox', { name: 'File' })).toBeVisible();
	await shown(st, false, false);
	await shown(tab, false, false);

	await choose('Number');
	await shown(st, true, false);
	await shown(tab, true, false);

	await choose('Append');
	await shown(st, false, true);
	await shown(tab, false, true);

	// Linked, If Exists could be any value, so all of them are shown.
	await page.locator('.svelte-flow__node[data-id="a"] .svelte-flow__handle.source').dragTo(st.locator('[data-handleid="in:if_exists"]'));
	await shown(st, true, true);
});

test("a vector input is a field per number, and Dimensions and the operation hide what they don't use", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Separate XYZ');
	const sep = page.locator('.svelte-flow__node').filter({ hasText: 'Separate XYZ' });
	const outs = () => outputs(sep);
	await expect.poll(outs).toEqual(['out:x', 'out:y', 'out:z']);
	await expect(sep.getByRole('slider', { name: 'Vector Z' })).toBeVisible();

	await sep.getByRole('combobox', { name: /^Dimensions/ }).click();
	await page.getByRole('option', { name: '4D', exact: true }).click();
	await expect.poll(outs).toEqual(['out:x', 'out:y', 'out:z', 'out:w']);
	await expect(sep.getByRole('slider', { name: 'Vector W' })).toBeVisible();
	if (process.env.JIG_SHOTS) await sep.screenshot({ path: `${process.env.JIG_SHOTS}/separate-4d.png` });

	await addNode(page, 'Vector Math');
	const vm = page.locator('.svelte-flow__node').filter({ hasText: 'Vector Math' });
	const vmOuts = () => outputs(vm);
	await expect.poll(vmOuts).toEqual(['out:vector']);
	await expect(vm.getByRole('group', { name: 'Vector' })).toHaveCount(2);
	await vm.getByRole('slider', { name: 'Vector X' }).first().click();
	await page.keyboard.type('2.5');
	await page.keyboard.press('Enter');
	await expect(vm.getByRole('slider', { name: 'Vector X' }).first()).toHaveAttribute('aria-valuenow', '2.5');
	if (process.env.JIG_SHOTS) await vm.screenshot({ path: `${process.env.JIG_SHOTS}/vector-math.png` });

	// Length takes one vector and gives a Value.
	await vm.getByRole('combobox', { name: /^Operation/ }).click();
	await page.getByRole('option', { name: 'Length', exact: true }).click();
	await expect.poll(vmOuts).toEqual(['out:value']);
	await expect(vm.getByRole('group', { name: 'Vector' })).toHaveCount(1);
});

test("Map Range's Data Type retypes its values, keeping their defaults, and Interpolation shows Steps", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Map Range');
	const mr = page.locator('.svelte-flow__node').filter({ hasText: 'Map Range' });
	await expect(mr.getByRole('slider', { name: 'From Max' })).toHaveAttribute('aria-valuenow', '1');
	await expect(mr.getByRole('slider', { name: 'Steps' })).toHaveCount(0);

	await mr.getByRole('combobox', { name: /^Data Type/ }).click();
	await page.getByRole('option', { name: 'Vector 3D', exact: true }).click();
	// A number default fills the vector: From Max is 1 in every component.
	await expect(mr.getByRole('slider', { name: 'From Max Z' })).toHaveAttribute('aria-valuenow', '1');
	await expect(mr.getByRole('group', { name: 'Value' })).toBeVisible();

	await mr.getByRole('combobox', { name: /^Interpolation/ }).click();
	await page.getByRole('option', { name: 'Stepped Linear', exact: true }).click();
	await expect(mr.getByRole('slider', { name: 'Steps Y' })).toHaveAttribute('aria-valuenow', '4');
	if (process.env.JIG_SHOTS) await mr.screenshot({ path: `${process.env.JIG_SHOTS}/map-range-vector.png` });
});

test("Index Switch's items are numbered, added on the node and typed by its Type", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Index Switch');
	const sw = page.locator('.svelte-flow__node').filter({ hasText: 'Index Switch' });
	await expect(sw.getByRole('slider', { name: '0', exact: true })).toBeVisible();
	await expect(sw.getByRole('slider', { name: '1', exact: true })).toBeVisible();

	await sw.getByRole('button', { name: 'Add Item' }).click();
	await expect(sw.getByRole('slider', { name: '2', exact: true })).toBeVisible();

	await sw.getByRole('combobox', { name: /^Type/ }).click();
	await page.getByRole('option', { name: 'String', exact: true }).click();
	await expect(sw.getByRole('textbox')).toHaveCount(3);
	await expect(sw.getByRole('slider', { name: '2', exact: true })).toHaveCount(0);
	if (process.env.JIG_SHOTS) await sw.screenshot({ path: `${process.env.JIG_SHOTS}/index-switch.png` });
});

test('A node swapped to a type with starting items gets them, as one added does', async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Index Switch');
	const nodes = page.locator('.svelte-flow__node');
	const swap = async (to: string) => {
		await overCanvas(page);
		await page.keyboard.press('Shift+S');
		// Logic › Logic › the node: the heading is named as its domain, so it's the last item of the name.
		for (const item of ['Logic', 'Logic', to]) await page.getByRole('menuitem', { name: item, exact: true }).last().click();
	};
	await swap('Menu Switch');
	const sw = nodes.filter({ hasText: 'Menu Switch' });
	await expect(sw.getByRole('slider', { name: 'A', exact: true })).toBeVisible();
	await expect(sw.getByRole('slider', { name: 'B', exact: true })).toBeVisible();
	await swap('Index Switch');
	const ix = nodes.filter({ hasText: 'Index Switch' });
	await expect(ix.getByRole('slider', { name: '0', exact: true })).toBeVisible();
	await expect(ix.getByRole('slider', { name: '1', exact: true })).toBeVisible();
});

test("A date's row is two rows tall, its socket by its text", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Date Difference');
	const dd = page.locator('.svelte-flow__node').filter({ hasText: 'Date Difference' });
	await expect(dd.getByRole('textbox', { name: 'End' })).toBeVisible();
	// Each input's socket and controls, top to bottom: Start, End and Unit.
	const box = async (l: Locator) => (await l.boundingBox())!;
	const centre = async (l: Locator) => {
		const b = await box(l);
		return b.y + b.height / 2;
	};
	const socket = (id: string) => centre(dd.locator(`[data-handleid="in:${id}"]`));
	const [start, end, unit] = [await socket('start'), await socket('end'), await socket('unit')];
	// A date is two of Unit's rows: End's socket, on its text's row, is two rows below Start's
	// and one above Unit's.
	expect(end - start).toBeCloseTo(2 * (unit - end), 0);
	for (const [id, at] of [['Start', start], ['End', end]] as const) {
		expect(at).toBeCloseTo(await centre(dd.getByRole('textbox', { name: id })), 0);
	}
	// Each input's controls stay above the next one's.
	const controls = async (name: RegExp) => {
		const boxes = await Promise.all((await dd.getByRole('button', { name }).or(dd.getByRole('textbox', { name })).all()).map(box));
		return { top: Math.min(...boxes.map((b) => b.y)), bottom: Math.max(...boxes.map((b) => b.y + b.height)) };
	};
	const [s1, e1, u1] = [await controls(/Start/), await controls(/End/), await controls(/^Unit/)];
	expect(s1.bottom).toBeLessThanOrEqual(e1.top + 0.5);
	expect(e1.bottom).toBeLessThanOrEqual(u1.top + 0.5);
});

test("Menu Switch's items are its Menu's options, kept chosen as they're renamed, and a group's menu", async ({ page }) => {
	await openLayout(page);
	await make(page, 'Workflow');
	await addNode(page, 'Menu Switch');
	const nodes = page.locator('.svelte-flow__node');
	const sw = nodes.filter({ hasText: 'Menu Switch' });
	await expect(sw.getByRole('slider', { name: 'A', exact: true })).toBeVisible();
	await expect(sw.getByRole('slider', { name: 'B', exact: true })).toBeVisible();

	// Add Item on the node adds an option.
	await sw.getByRole('button', { name: 'Add Item' }).click();
	await expect(sw.getByRole('slider', { name: 'Item', exact: true })).toBeVisible();

	await sw.getByRole('combobox', { name: /^Menu/ }).click();
	await page.getByRole('option', { name: 'B', exact: true }).click();
	await expect(sw.getByRole('combobox', { name: /^Menu/ })).toContainText('B');

	// Renamed in the Node tab, the item stays chosen.
	await overCanvas(page, 600, 100);
	await page.keyboard.press('n');
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' }).first();
	await sidebar.getByRole('tab', { name: 'Node' }).click();
	const second = sidebar.getByRole('textbox', { name: 'Item name' }).nth(1);
	await second.fill('Fast');
	await second.press('Enter');
	await expect(sw.getByRole('combobox', { name: /^Menu/ })).toContainText('Fast');
	await expect(sw.getByRole('slider', { name: 'Fast', exact: true })).toBeVisible();

	// Linked from the Group Input, the workflow's input is a menu of the items.
	const input = nodes.filter({ has: page.locator('[data-handleid^="out:"]') }).filter({ hasNotText: 'Menu Switch' });
	await input.locator('.svelte-flow__handle.source').last().dragTo(sw.locator('[data-handleid="in:menu"]'));
	await expect(page.locator('.svelte-flow__edge')).toHaveCount(1);
	await sidebar.getByRole('tab', { name: 'Workflow' }).click();
	await sidebar.getByRole('combobox', { name: /^Value/ }).click();
	await expect(page.getByRole('option')).toHaveText(['A', 'Fast', 'Item']);

	// The workflow input's value is the item's id, so it follows a rename too.
	await page.getByRole('option', { name: 'Fast', exact: true }).click();
	await sidebar.getByRole('tab', { name: 'Node' }).click();
	await sidebar.getByRole('textbox', { name: 'Item name' }).nth(1).fill('Quick');
	await sidebar.getByRole('textbox', { name: 'Item name' }).nth(1).press('Enter');
	await sidebar.getByRole('tab', { name: 'Workflow' }).click();
	await expect(sidebar.getByRole('combobox', { name: /^Value/ })).toContainText('Quick');
	if (process.env.JIG_SHOTS) await sw.screenshot({ path: `${process.env.JIG_SHOTS}/menu-switch.png` });
});

test("HTTP Request's empty Secret Headers socket says what linking there adds", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'HTTP Request');
	const req = page.locator('.svelte-flow__node').filter({ hasText: 'HTTP Request' });
	await req.getByRole('button', { name: 'Advanced', exact: true }).click({ position: { x: 14, y: 8 } }); // folded at first
	await expect(req.getByText('Link to add a secret header')).toBeVisible();
});

test("Python Script's empty sockets add an input and an output, each named for what it's linked to", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Python Script');
	const script = page.locator('.svelte-flow__node').filter({ hasText: 'Python Script' });
	const caseNode = page.locator('.svelte-flow__node[data-id="case"]');

	await page.locator('.svelte-flow__node[data-id="a"] .svelte-flow__handle.source').dragTo(script.locator('[data-handleid="in:__virtual__:inputs"]'));
	await expect(script.locator('.svelte-flow__handle.target[data-handleid^="in:it"]')).toHaveCount(1);

	// A link out of the empty output socket adds an output item, typed for the input it reaches.
	await script.locator('[data-handleid="out:__virtual__:outputs"]').dragTo(caseNode.locator('[data-handleid="in:string"]'));
	await expect(script.locator('.svelte-flow__handle.source[data-handleid^="out:it"]')).toHaveCount(1);

	await overCanvas(page);
	await page.keyboard.press('n');
	await script.getByText('Python Script', { exact: true }).click();
	const tab = page.getByRole('complementary', { name: 'Sidebar' }).first();
	await expect(tab.getByRole('textbox', { name: 'Item name' })).toHaveCount(2);
	await expect(tab.getByRole('textbox', { name: 'Item name' }).last()).toHaveValue('String');
});

test('Number fields take arithmetic and step with their arrows, and a factor is a slider', async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Math');
	const math = page.locator('.svelte-flow__node').filter({ hasText: 'Math' });
	const value = math.getByRole('slider', { name: 'Value' }).first();
	await value.click();
	await page.keyboard.type('5 * (2+3)');
	await page.keyboard.press('Enter');
	await expect(value).toHaveAttribute('aria-valuenow', '25');
	// Text that isn't arithmetic leaves it as it was.
	await value.click();
	await page.keyboard.type('5 +');
	await page.keyboard.press('Enter');
	await expect(value).toHaveAttribute('aria-valuenow', '25');
	// The arrows at either end step it.
	await value.locator('.nf-arrow.is-end').click();
	await expect(value).toHaveAttribute('aria-valuenow', '25.1');
	await value.locator('.nf-arrow:not(.is-end)').click();
	await value.locator('.nf-arrow:not(.is-end)').click();
	await expect(value).toHaveAttribute('aria-valuenow', '24.9');
	await expect(math.locator('.nf-fill')).toHaveCount(0);

	await addNode(page, 'Random Value');
	const rv = page.locator('.svelte-flow__node').filter({ hasText: 'Random Value' });
	await rv.getByRole('combobox', { name: /^Data Type/ }).click();
	await page.getByRole('option', { name: 'Boolean', exact: true }).click();
	const probability = rv.getByRole('slider', { name: 'Probability' });
	await expect(probability.locator('.nf-fill')).toHaveCount(1);
	await expect(probability.locator('.nf-arrow')).toHaveCount(0);
});

test("A Chat's option its model's connection doesn't send is greyed out, its value kept (bdde)", async ({ page, request }) => {
	await request.post('/api/connections', { data: { kind: 'anthropic' } });
	await openLayout(page);
	await addNode(page, 'Chat');
	const chat = page.locator('.svelte-flow__node').filter({ has: page.getByRole('combobox', { name: /^Model/ }) });
	await chat.getByRole('button', { name: 'Advanced', exact: true }).click({ position: { x: 14, y: 8 } }); // Options is in Advanced
	await chat.getByRole('button', { name: 'Add Option' }).click();
	await page.getByRole('menuitem', { name: 'Temperature', exact: true }).click();
	await chat.getByRole('button', { name: 'Add Option' }).click();
	await page.getByRole('menuitem', { name: 'Max Tokens', exact: true }).click();
	const row = (handle: string) => chat.locator('.gn-row').filter({ has: page.locator(`[data-handleid="${handle}"]`) });

	await chat.getByRole('combobox', { name: /^Model/ }).fill('anthropic:claude-x');
	await page.keyboard.press('Enter');
	await expect(row('in:temperature')).toHaveClass(/gn-row--unused/);
	await expect(row('in:temperature')).toHaveAttribute('data-tooltip', /Not used: Anthropic doesn't use Temperature/);
	await expect(row('in:seed')).toHaveClass(/gn-row--unused/);
	await expect(row('in:max_tokens')).not.toHaveClass(/gn-row--unused/);

	// Add Option offers what Anthropic doesn't use last, under its name, still to be picked.
	await chat.getByRole('button', { name: 'Add Option' }).click();
	await expect(page.locator('.pm-section')).toHaveText("Anthropic doesn't use");
	const names = (await page.getByRole('menuitem').allTextContents()).map((t) => t.trim());
	expect(names.indexOf('Stop')).toBeGreaterThan(-1);
	expect(names.indexOf('Stop')).toBeLessThan(names.indexOf('Logit Bias'));
	await page.keyboard.press('Escape');

	// Back on Ollama, it's used again, with its value: a second change to the field is kept too.
	await chat.getByRole('combobox', { name: /^Model/ }).fill('ollama:tiny');
	await page.keyboard.press('Enter');
	await expect(row('in:temperature')).not.toHaveClass(/gn-row--unused/);
	await expect(row('in:temperature').getByRole('slider', { name: 'Temperature' })).toBeVisible();
});

test("Model Connection's Model follows its Kind, and for JIG's image models offers Image Model Info", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Model Connection');
	const mc = page.locator('.svelte-flow__node').filter({ hasText: 'Model Connection' });
	const model = mc.getByRole('combobox', { name: /^Model/ });
	const kind = async (to: string) => {
		await mc.getByRole('combobox', { name: /^Kind:/ }).click();
		await page.getByRole('option', { name: to, exact: true }).click();
	};
	await expect(model).toHaveAttribute('placeholder', 'No default: choose one');

	// Embedding without a default of its own uses JIG's, as an embedding field does.
	await kind('Embedding');
	await expect(model).toHaveAttribute('placeholder', /^Default \(.*nomic-embed-text/);

	// JIG's image models are files, which Image Model Info reads: the field swaps the node for it.
	await kind('Image');
	await mc.getByRole('button', { name: 'Show all Model options' }).click();
	await page.getByRole('option', { name: 'Swap for Image Model Info' }).click();
	await expect(page.locator('.svelte-flow__node').filter({ hasText: 'Image Model Info' })).toHaveCount(1);
	await expect(mc).toHaveCount(0);
});
