/* A dashboard's wires carried (docs/editors/dashboard/wiring.md#wires): a value typed in one widget
   reaches another's parameter, and a press runs a form through its placement, once. */

import { expect, openLayout, test } from './fixtures.ts';

test('carries a typed value to a wired widget, and a press runs a form once', async ({ page }) => {
	const post = async (path: string, data: unknown) => {
		const res = await page.request.post(path, { data });
		expect(res.ok(), await res.text()).toBe(true);
		return (await res.json()) as { key: string };
	};
	const picker = await post('/api/layouts', {
		name: 'Picker',
		components: [
			{ id: 'tf', type: 'textfield', props: { label: { kind: 'static', value: 'Type' } } },
			{ id: 'b', type: 'button', props: { label: { kind: 'static', value: 'Go' } } }
		],
		outputs: [{ id: 'typed', type: 'string', value: { kind: 'control', component: 'tf' } }],
		events: [{ id: 'press', component: 'b', event: 'press' }]
	});
	const shower = await post('/api/layouts', {
		name: 'Shower',
		parameters: [{ id: 'city', type: 'string' }],
		components: [{ id: 't', type: 'text', props: { text: { kind: 'param', param: 'city' } } }]
	});
	await post('/api/dashboards', {
		name: 'App',
		placements: [
			{
				id: 'pick',
				source: picker.key,
				x: 0,
				y: 0,
				actions: [
					{ event: 'press', placement: 'form', do: 'run' },
					{ event: 'press', placement: 'form', do: 'run' }
				]
			},
			{ id: 'show', source: shower.key, x: 4, y: 0, bindings: { city: { kind: 'placement', placement: 'pick', output: 'typed' } } },
			{ id: 'form', source: 'lib:default-text-basics:root', x: 8, y: 0, update: 'manual' }
		]
	});
	const runs: string[] = [];
	page.on('request', (r) => {
		if (r.method() === 'POST' && r.url().endsWith('/run')) runs.push(new URL(r.url()).pathname);
	});

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: 'App' }).click();

	const show = page.getByRole('group', { name: 'Shower' });
	await page.getByRole('textbox', { name: 'Type' }).fill('Lisbon');
	await expect(show.getByText('Lisbon')).toBeVisible();

	await page.getByRole('button', { name: 'Go' }).click();
	await expect.poll(() => runs.length).toBe(1);
	await page.waitForTimeout(500);
	expect(runs).toEqual([expect.stringMatching(/\/dashboards\/[^/]+\/placements\/form\/run$/)]);
});

test('wires a placement in the Widget tab, and selects a wire’s other end', async ({ page }) => {
	const post = async (path: string, data: unknown) => {
		const res = await page.request.post(path, { data });
		expect(res.ok(), await res.text()).toBe(true);
		return (await res.json()) as { key: string; id: string };
	};
	const picker = await post('/api/layouts', {
		name: 'Picker',
		components: [
			{ id: 'tf', type: 'textfield', props: { label: { kind: 'static', value: 'Type' } } },
			{ id: 'b', type: 'button', props: { label: { kind: 'static', value: 'Go' } } }
		],
		outputs: [{ id: 'typed', name: 'Typed', type: 'string', value: { kind: 'control', component: 'tf' } }],
		events: [{ id: 'press', name: 'Pressed', component: 'b', event: 'press' }]
	});
	const shower = await post('/api/layouts', {
		name: 'Shower',
		parameters: [{ id: 'city', name: 'City', type: 'string' }],
		components: [{ id: 't', type: 'text', props: { text: { kind: 'param', param: 'city' } } }]
	});
	const app = await post('/api/dashboards', {
		name: 'Wiring',
		placements: [
			{ id: 'pick', source: picker.key, x: 0, y: 0 },
			{ id: 'show', source: shower.key, x: 4, y: 0 }
		]
	});

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: 'Wiring' }).click();
	const header = page.getByRole('toolbar', { name: 'Dashboard header' });
	await header.getByRole('button', { name: 'Edit', exact: true }).click();
	await header.getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });

	// The Shower's City from the Picker's Typed.
	await page.getByRole('group', { name: 'Shower' }).click({ position: { x: 20, y: 40 } });
	await sidebar.getByRole('button', { name: 'Where City comes from' }).click();
	await page.getByRole('menuitem', { name: 'Placement' }).click();
	await expect(sidebar.getByRole('combobox', { name: /^City: Picker › Typed/ })).toBeVisible();
	const saved = async () => (await (await page.request.get(`/api/dashboards/${app.id}`)).json()) as { placements: { id: string; bindings: unknown; actions: unknown[] }[] };
	await expect.poll(async () => (await saved()).placements.find((p) => p.id === 'show')?.bindings).toEqual({
		city: { kind: 'placement', placement: 'pick', output: 'typed' }
	});
	await expect(page.getByRole('group', { name: 'Shower' })).toBeVisible();

	// Its other end selected from there: the Picker, whose Typed is named as going to the Shower.
	await sidebar.getByRole('button', { name: 'Select the placement it comes from' }).click();
	await expect(sidebar.getByText('Typed goes to Shower › City')).toBeVisible();

	// The Picker's press refreshes the Shower.
	await sidebar.getByRole('button', { name: 'Add what Pressed does' }).click();
	await page.getByRole('menuitem', { name: 'Shower' }).hover();
	await page.getByRole('menuitem', { name: 'Refresh' }).click();
	await expect(sidebar.getByText('Shower › Refresh')).toBeVisible();
	await expect.poll(async () => (await saved()).placements.find((p) => p.id === 'pick')?.actions).toEqual([
		{ event: 'press', placement: 'show', do: 'refresh' }
	]);
});

test('draws and cuts wires in the Wiring view', async ({ page }) => {
	const post = async (path: string, data: unknown) => {
		const res = await page.request.post(path, { data });
		expect(res.ok(), await res.text()).toBe(true);
		return (await res.json()) as { key: string; id: string };
	};
	const picker = await post('/api/layouts', {
		name: 'Picker',
		components: [
			{ id: 'tf', type: 'textfield', props: { label: { kind: 'static', value: 'Type' } } },
			{ id: 'b', type: 'button', props: { label: { kind: 'static', value: 'Go' } } }
		],
		outputs: [{ id: 'typed', name: 'Typed', type: 'string', value: { kind: 'control', component: 'tf' } }],
		events: [{ id: 'press', name: 'Pressed', component: 'b', event: 'press' }]
	});
	const shower = await post('/api/layouts', {
		name: 'Shower',
		parameters: [{ id: 'city', name: 'City', type: 'string' }],
		components: [{ id: 't', type: 'text', props: { text: { kind: 'param', param: 'city' } } }]
	});
	const app = await post('/api/dashboards', {
		name: 'Board',
		placements: [
			{ id: 'pick', source: picker.key, x: 0, y: 0 },
			{ id: 'show', source: shower.key, x: 4, y: 0 }
		]
	});
	const saved = async () => (await (await page.request.get(`/api/dashboards/${app.id}`)).json()) as { placements: { id: string; bindings: unknown; actions: unknown[] }[] };
	const of = async (id: string) => (await saved()).placements.find((p) => p.id === id);

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: 'Board', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Dashboard header' });
	await header.getByRole('button', { name: 'Edit', exact: true }).click();
	await header.getByRole('button', { name: 'Sidebar' }).click();
	await header.getByRole('button', { name: 'Wiring' }).click();

	const node = (id: string) => page.locator(`.svelte-flow__node[data-id="${id}"]`);
	const socket = (id: string, handle: string) => node(id).locator(`.svelte-flow__handle[data-handleid="${handle}"]`);
	await expect(node('pick')).toContainText('Picker');
	await expect(node('show')).toContainText('City');

	const link = async (from: string, fh: string, to: string, th: string) => {
		const a = (await socket(from, fh).boundingBox())!;
		const b = (await socket(to, th).boundingBox())!;
		await page.mouse.move(a.x + a.width / 2, a.y + a.height / 2);
		await page.mouse.down();
		await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: 10 });
		await page.mouse.up();
	};

	// An output into an input binds it; an event into an action adds what it does.
	await link('pick', 'out:typed', 'show', 'in:city');
	await expect.poll(async () => (await of('show'))?.bindings).toEqual({ city: { kind: 'placement', placement: 'pick', output: 'typed' } });
	await link('pick', 'ev:press', 'show', 'do:refresh');
	await expect.poll(async () => (await of('pick'))?.actions).toEqual([{ event: 'press', placement: 'show', do: 'refresh' }]);
	await expect(page.locator('.svelte-flow__edge')).toHaveCount(2);

	// Clicking a node selects its placement for the Widget tab.
	await node('show').locator('.wn-header').click();
	await expect(page.getByRole('complementary', { name: 'Sidebar' }).getByRole('combobox', { name: /^City: Picker › Typed/ })).toBeVisible();

	// Ctrl+right-drag across both cuts them.
	const p = (await node('pick').boundingBox())!;
	const s = (await node('show').boundingBox())!;
	const x = (p.x + p.width + s.x) / 2;
	await page.mouse.move(x, Math.min(p.y, s.y) - 20);
	await page.keyboard.down('Control');
	await page.mouse.down({ button: 'right' });
	await page.mouse.move(x, Math.max(p.y + p.height, s.y + s.height) + 20, { steps: 10 });
	await page.mouse.up({ button: 'right' });
	await page.keyboard.up('Control');
	await expect.poll(async () => [(await of('show'))?.bindings, (await of('pick'))?.actions]).toEqual([{}, []]);
	await expect(page.locator('.svelte-flow__edge')).toHaveCount(0);
});

test('View › Arrange lays the Wiring view out from the wires again', async ({ page }) => {
	const post = async (path: string, data: unknown) => {
		const res = await page.request.post(path, { data });
		expect(res.ok(), await res.text()).toBe(true);
		return (await res.json()) as { key: string; id: string };
	};
	const picker = await post('/api/layouts', {
		name: 'Picker',
		components: [{ id: 'tf', type: 'textfield', props: { label: { kind: 'static', value: 'Type' } } }],
		outputs: [{ id: 'typed', name: 'Typed', type: 'string', value: { kind: 'control', component: 'tf' } }]
	});
	const shower = await post('/api/layouts', {
		name: 'Shower',
		parameters: [{ id: 'city', name: 'City', type: 'string' }],
		components: [{ id: 't', type: 'text', props: { text: { kind: 'param', param: 'city' } } }]
	});
	await post('/api/dashboards', {
		name: 'Board',
		placements: [
			{ id: 'show', source: shower.key, x: 0, y: 0, bindings: { city: { kind: 'placement', placement: 'pick', output: 'typed' } } },
			{ id: 'pick', source: picker.key, x: 4, y: 0 }
		]
	});

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: 'Board', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Dashboard header' });
	await header.getByRole('button', { name: 'Edit', exact: true }).click();
	await header.getByRole('button', { name: 'Wiring' }).click();

	const node = (id: string) => page.locator(`.svelte-flow__node[data-id="${id}"]`);
	const left = async (id: string) => (await node(id).boundingBox())!.x;
	// What gives is left of what takes.
	await expect(node('show')).toContainText('City');
	expect(await left('pick')).toBeLessThan(await left('show'));

	// Moved left of what feeds it, it stays there.
	const h = (await node('show').locator('.wn-header').boundingBox())!;
	const to = (await left('pick')) - 200;
	await page.mouse.move(h.x + 10, h.y + h.height / 2);
	await page.mouse.down();
	await page.mouse.move(to, h.y + h.height / 2, { steps: 10 });
	await page.mouse.up();
	expect(await left('show')).toBeLessThan(await left('pick'));

	// Arrange puts it back right of what feeds it.
	await header.getByRole('button', { name: 'View', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Arrange' }).click();
	await expect.poll(async () => (await left('show')) > (await left('pick'))).toBe(true);
});
