/* A dashboard's parameters (docs/editors/dashboard/apps.md#a-dashboards-parameters): a form's input
   bound to one shows its default, then the value set in the sidebar; nested in another dashboard,
   it's given its area widget's value, and a value wired into that input. */

import { expect, openLayout, test, type Page } from './fixtures.ts';

const show = async (page: Page, name: string) => {
	await page.getByRole('button', { name: 'Browse dashboards' }).first().click();
	await page.getByRole('menuitem', { name, exact: true }).click();
};

test('binds a form to a parameter, set here or given where it’s nested', async ({ page }) => {
	const post = async (path: string, data: unknown) => {
		const res = await page.request.post(path, { data });
		expect(res.ok(), await res.text()).toBe(true);
		return (await res.json()) as { key: string; id: string };
	};
	const inner = await post('/api/dashboards', {
		name: 'Inner',
		parameters: [{ id: 'city', name: 'City', type: 'string', default: 'Oslo' }],
		placements: [{ id: 'form', source: 'lib:default-recall:root', x: 0, y: 0, w: 6, h: 4, bindings: { query: { kind: 'param', param: 'city' } } }]
	});
	const picker = await post('/api/layouts', {
		name: 'Picker',
		components: [{ id: 'tf', type: 'textfield', props: { label: { kind: 'static', value: 'Type' } } }],
		outputs: [{ id: 'typed', type: 'string', value: { kind: 'control', component: 'tf' } }]
	});
	const nested = { dashboard: inner.key, edit: false, selected: null, toolbar: false, sidebar: false, tab: 'dashboard', view: 'grid', wiring: {}, params: { city: 'Rome' } };
	const outer = await post('/api/dashboards', {
		name: 'Outer',
		placements: [{ id: 'nest', source: 'area', x: 0, y: 0, w: 8, h: 6, area: { type: 'dashboard', spaces: { dashboard: nested }, settings: {} } }]
	});

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await show(page, 'Inner');

	// Its default, then the value set in the sidebar.
	const query = page.getByRole('textbox', { name: 'Query' });
	await expect(query).toHaveValue('Oslo');
	await page.getByRole('toolbar', { name: 'Dashboard header' }).getByRole('button', { name: 'Sidebar' }).click();
	await page.getByRole('textbox', { name: 'City' }).fill('Paris');
	await expect(query).toHaveValue('Paris');

	// Nested, it's given its area widget's value.
	await show(page, 'Outer');
	await expect(query).toHaveValue('Rome');

	// A value wired into the area widget's input reaches it.
	const full = (await (await page.request.get(`/api/dashboards/${outer.id}`)).json()) as { placements: Record<string, unknown>[] };
	const placements = [
		...full.placements.map(({ target: _t, ...p }) => ({ ...p, bindings: { city: { kind: 'placement', placement: 'pick', output: 'typed' } } })),
		{ id: 'pick', source: picker.key, x: 8, y: 0, w: 4, h: 2 }
	];
	const patched = await page.request.patch(`/api/dashboards/${outer.id}`, { data: { placements } });
	expect(patched.ok(), await patched.text()).toBe(true);
	await page.getByRole('textbox', { name: 'Type' }).fill('Lisbon');
	await expect(query).toHaveValue('Lisbon');
});
