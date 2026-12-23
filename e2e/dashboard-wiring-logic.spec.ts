/* Logic in a dashboard's wiring, and an editor fed from it
   (docs/editors/dashboard/wiring.md#logic-in-the-wiring, #area-widgets): Compare and Switch added
   in the Wiring view, set in place and wired from a widget's output into a Text Editor's input,
   which shows what Switch picks as it changes. */

import { expect, openLayout, test } from './fixtures.ts';

test('a Compare and a Switch decide what a Text Editor on the dashboard shows (E109)', async ({ page }) => {
	const post = async (path: string, data: unknown) => {
		const res = await page.request.post(path, { data });
		expect(res.ok(), await res.text()).toBe(true);
		return (await res.json()) as { key: string; id: string };
	};
	const thermo = await post('/api/layouts', {
		name: 'Thermo',
		components: [{ id: 'tf', type: 'textfield', props: { label: { kind: 'static', value: 'Temperature' } } }],
		outputs: [{ id: 'temp', name: 'Temperature', type: 'float', value: { kind: 'control', component: 'tf' } }]
	});
	const app = await post('/api/dashboards', {
		name: 'Weather',
		placements: [
			{ id: 'thermo', source: thermo.key, x: 0, y: 0, w: 4, h: 3 },
			{ id: 'note', source: 'area', area: { type: 'text' }, x: 4, y: 0, w: 6, h: 4 }
		]
	});
	type Saved = { placements: { id: string; bindings: Record<string, unknown> }[]; logic: { id: string; type: string; values: Record<string, unknown>; properties: Record<string, string>; bindings: Record<string, unknown> }[] };
	const saved = async () => (await (await page.request.get(`/api/dashboards/${app.id}`)).json()) as Saved;

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: 'Weather', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Dashboard header' });
	await header.getByRole('button', { name: 'Edit', exact: true }).click();
	await header.getByRole('button', { name: 'Wiring' }).click();

	// The Text Editor takes Text and File; Add › Logic adds Compare and Switch in the view.
	const node = (id: string) => page.locator(`.svelte-flow__node[data-id="${id}"]`);
	const socket = (id: string, handle: string) => node(id).locator(`.svelte-flow__handle[data-handleid="${handle}"]`);
	await expect(node('note')).toContainText('Text');
	await expect(socket('note', 'in:text')).toHaveCount(1);
	for (const name of ['Compare', 'Switch']) {
		await header.getByRole('button', { name: 'Add', exact: true }).click();
		const menu = page.getByRole('menu', { name: 'Add' });
		await menu.getByRole('tab', { name: 'Logic' }).click();
		await menu.getByRole('menuitem', { name: new RegExp(`^${name}\\b`) }).first().click();
		await expect.poll(async () => (await saved()).logic.map((n) => n.type)).toContain(`logic.${name.toLowerCase()}`);
	}
	const logic = await saved();
	const cmp = logic.logic.find((n) => n.type === 'logic.compare')!.id;
	const sw = logic.logic.find((n) => n.type === 'logic.switch')!.id;
	await expect(node(cmp)).toContainText('Compare');

	// Set in place: Compare's B, Switch's Type and its two values.
	await node(cmp).getByRole('slider', { name: 'B' }).focus();
	await page.keyboard.press('Enter');
	await node(cmp).getByRole('textbox', { name: 'B' }).fill('20');
	await page.keyboard.press('Enter');
	await expect.poll(async () => (await saved()).logic.find((n) => n.id === cmp)?.values).toEqual({ b: 20 });
	await node(sw).getByRole('combobox', { name: /^Type/ }).click();
	await page.getByRole('option', { name: 'String', exact: true }).click();
	await expect.poll(async () => (await saved()).logic.find((n) => n.id === sw)?.properties).toEqual({ data_type: 'string' });
	for (const [name, value] of [['True', 'Warm'], ['False', 'Cold']]) {
		const field = node(sw).getByRole('textbox', { name });
		await field.fill(value);
		await field.press('Enter');
	}
	await expect.poll(async () => (await saved()).logic.find((n) => n.id === sw)?.values).toEqual({ true: 'Warm', false: 'Cold' });

	const link = async (from: string, fh: string, to: string, th: string) => {
		const a = (await socket(from, fh).boundingBox())!;
		const b = (await socket(to, th).boundingBox())!;
		await page.mouse.move(a.x + a.width / 2, a.y + a.height / 2);
		await page.mouse.down();
		await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: 10 });
		await page.mouse.up();
	};
	// The logic nodes went in the view's middle; all of it in view to draw the links.
	await page.getByRole('button', { name: 'Fit View' }).click();
	await link('thermo', 'out:temp', cmp, 'in:a');
	await expect.poll(async () => (await saved()).logic.find((n) => n.id === cmp)?.bindings).toEqual({ a: { kind: 'placement', placement: 'thermo', output: 'temp' } });
	await link(cmp, 'out:result', sw, 'in:switch');
	await expect.poll(async () => (await saved()).logic.find((n) => n.id === sw)?.bindings).toEqual({ switch: { kind: 'placement', placement: cmp, output: 'result' } });
	await link(sw, 'out:output', 'note', 'in:text');
	await expect.poll(async () => (await saved()).placements.find((p) => p.id === 'note')?.bindings).toEqual({ text: { kind: 'placement', placement: sw, output: 'output' } });
	await expect(page.locator('.svelte-flow__edge')).toHaveCount(3);

	// Outside Edit mode, what the Text Editor shows follows the temperature typed.
	await header.getByRole('button', { name: 'Edit', exact: true }).click();
	const text = page.locator('.cm-content');
	await expect(text).toContainText('Cold');
	await page.getByRole('textbox', { name: 'Temperature' }).fill('25');
	await expect(text).toContainText('Warm');
	await page.getByRole('textbox', { name: 'Temperature' }).fill('12');
	await expect(text).toContainText('Cold');

	// Removing the Compare, with X over the view, takes the wire it gave, and undo brings both back.
	await header.getByRole('button', { name: 'Edit', exact: true }).click();
	await node(cmp).locator('.wn-header').click();
	await node(cmp).hover();
	await page.keyboard.press('x');
	await expect.poll(async () => (await saved()).logic.map((n) => n.id)).toEqual([sw]);
	expect((await saved()).logic[0].bindings).toEqual({});
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await saved()).logic.find((n) => n.id === sw)?.bindings).toEqual({ switch: { kind: 'placement', placement: cmp, output: 'result' } });
});
