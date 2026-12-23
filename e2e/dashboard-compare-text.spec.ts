/* Compare for text (E138), in a dashboard's wiring
   (docs/editors/dashboard/wiring.md#logic-in-the-wiring, docs/nodes/math.md#compare): a Compare
   switched to String in the Wiring view shows its texts' A and B and only Equal and Not Equal, and
   a Select's value in one placement, compared with Weekly, shows and hides another placement's text
   through its Visible; and on a node, its type's sockets and operations. */

import { mkdirSync } from 'node:fs';
import { addNode, expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });
// Pictures to look at, only when asked for, as the other specs take them.
const SHOTS = process.env.JIG_SHOTS ?? '';

test('a Select’s value shows another placement through a String Compare (E138)', async ({ page }) => {
	const post = async (path: string, data: unknown) => {
		const res = await page.request.post(path, { data });
		expect(res.ok(), await res.text()).toBe(true);
		return (await res.json()) as { key: string; id: string };
	};
	const picker = await post('/api/layouts', {
		name: 'Cadence',
		components: [{ id: 'sel', type: 'select', props: { label: s('Cadence'), options: s('Daily, Weekly') } }],
		outputs: [{ id: 'cadence', name: 'Cadence', type: 'string', value: { kind: 'control', component: 'sel' } }]
	});
	const report = await post('/api/layouts', {
		name: 'Report',
		parameters: [{ id: 'show', name: 'Show', type: 'bool', default: false }],
		components: [
			{ id: 't', type: 'text', props: { text: s('Weekly report'), visible: { kind: 'param', param: 'show' } } },
			{ id: 'u', type: 'text', props: { text: s('Always here') } }
		]
	});
	const app = await post('/api/dashboards', {
		name: 'Cadence',
		placements: [
			{ id: 'pick', source: picker.key, x: 0, y: 0, w: 4, h: 3 },
			{ id: 'report', source: report.key, x: 4, y: 0, w: 4, h: 3 }
		],
		logic: [{ id: 'cmp', type: 'logic.compare', values: { operation: 'greater' } }]
	});
	type Saved = { placements: Record<string, unknown>[]; logic: { id: string; type: string; values: Record<string, unknown>; properties: Record<string, string>; bindings: Record<string, unknown> }[] };
	const saved = async () => (await (await page.request.get(`/api/dashboards/${app.id}`)).json()) as Saved;
	const cmp = async () => (await saved()).logic.find((n) => n.id === 'cmp');

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: 'Cadence', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Dashboard header' });
	await header.getByRole('button', { name: 'Edit', exact: true }).click();
	await header.getByRole('button', { name: 'Wiring' }).click();

	// A Compare saved before it had a Data Type is Float: its numbers' A and B, every operation.
	const node = page.locator('.svelte-flow__node[data-id="cmp"]');
	const socket = (handle: string) => node.locator(`.svelte-flow__handle[data-handleid="${handle}"]`);
	await expect(node.getByRole('combobox', { name: /^Data Type/ })).toContainText('Float');
	await expect(node.getByRole('slider', { name: 'B' })).toHaveCount(1);
	await expect(socket('in:b_string')).toHaveCount(0);

	// String: its texts' A and B in their place, and only Equal and Not Equal, Greater Than shown as Equal.
	await node.getByRole('combobox', { name: /^Data Type/ }).click();
	await page.getByRole('option', { name: 'String', exact: true }).click();
	await expect.poll(async () => (await cmp())?.properties).toEqual({ data_type: 'string' });
	await expect(socket('in:b')).toHaveCount(0);
	await expect(socket('in:b_string')).toHaveCount(1);
	const operation = node.getByRole('combobox', { name: /^Operation/ });
	await expect(operation).toContainText('Equal');
	await operation.click();
	await expect(page.getByRole('option')).toHaveText(['Equal', 'Not Equal']);
	await page.getByRole('option', { name: 'Equal', exact: true }).click();
	const b = node.getByRole('textbox', { name: 'B' });
	await b.fill('Weekly');
	await b.press('Enter');
	await expect.poll(async () => (await cmp())?.values).toEqual({ operation: 'equal', b_string: 'Weekly' });
	if (SHOTS) {
		mkdirSync(SHOTS, { recursive: true });
		await node.screenshot({ path: `${SHOTS}/compare-string-node.png` });
	}

	// Wired: the Select's value into A, the result into the report's Show, which its text's Visible reads.
	const full = await saved();
	const patched = await page.request.patch(`/api/dashboards/${app.id}`, {
		data: {
			placements: full.placements.map(({ target: _t, ...p }) => (p.id === 'report' ? { ...p, bindings: { show: { kind: 'placement', placement: 'cmp', output: 'result' } } } : p)),
			logic: full.logic.map((n) => (n.id === 'cmp' ? { ...n, bindings: { a_string: { kind: 'placement', placement: 'pick', output: 'cadence' } } } : n))
		}
	});
	expect(patched.ok(), await patched.text()).toBe(true);
	await expect(page.locator('.svelte-flow__edge')).toHaveCount(2);
	if (SHOTS) await page.locator('.svelte-flow').screenshot({ path: `${SHOTS}/compare-string-wiring.png` });

	// Outside Edit mode, the report's text shows only while Weekly is picked.
	await header.getByRole('button', { name: 'Edit', exact: true }).click();
	await expect(page.getByText('Always here')).toBeVisible();
	await expect(page.getByText('Weekly report')).toHaveCount(0);
	const select = page.getByRole('combobox', { name: /Cadence/ });
	await select.click();
	await page.getByRole('option', { name: 'Weekly', exact: true }).click();
	await expect(page.getByText('Weekly report')).toBeVisible();
	if (SHOTS) await page.screenshot({ path: `${SHOTS}/compare-string-dashboard.png` });
	await select.click();
	await page.getByRole('option', { name: 'Daily', exact: true }).click();
	await expect(page.getByText('Weekly report')).toHaveCount(0);
});

test('Compare’s Data Type shows its type’s A and B and the operations it offers, on a node (E138)', async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Compare');
	const cmp = page.locator('.svelte-flow__node').filter({ hasText: 'Compare' });
	const inputs = () => cmp.locator('.svelte-flow__handle.target').evaluateAll((els) => els.map((e) => e.getAttribute('data-handleid')));
	await expect.poll(inputs).toEqual(['in:operation', 'in:a', 'in:b']);
	await expect(cmp.getByRole('slider', { name: 'B' })).toHaveCount(1);

	await cmp.getByRole('combobox', { name: /^Data Type/ }).click();
	await page.getByRole('option', { name: 'String', exact: true }).click();
	await expect.poll(inputs).toEqual(['in:operation', 'in:a_string', 'in:b_string']);
	await expect(cmp.getByRole('textbox', { name: 'B' })).toHaveCount(1);
	// Greater Than, its default, isn't offered for texts: it's shown, and taken, as Equal.
	const operation = cmp.getByRole('combobox', { name: /^Operation/ });
	await expect(operation).toContainText('Equal');
	await operation.click();
	await expect(page.getByRole('option')).toHaveText(['Equal', 'Not Equal']);
	await page.getByRole('option', { name: 'Not Equal', exact: true }).click();
	await expect(operation).toContainText('Not Equal');
	if (SHOTS) await cmp.screenshot({ path: `${SHOTS}/compare-string-node-editor.png` });

	// Back to Float, every operation again.
	await cmp.getByRole('combobox', { name: /^Data Type/ }).click();
	await page.getByRole('option', { name: 'Float', exact: true }).click();
	await expect.poll(inputs).toEqual(['in:operation', 'in:a', 'in:b']);
	await operation.click();
	await expect(page.getByRole('option')).toHaveCount(6);
	await page.getByRole('option', { name: 'Less Than', exact: true }).click();
	await expect(operation).toContainText('Less Than');
});
