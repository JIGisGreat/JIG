/* A widget as a component
   (docs/editors/layout-editor/interface-and-bindings.md#a-widget-in-a-widget): Add › Widget shows
   another widget, its parameter bound in the sidebar; Edit mode selects it whole, with Open in
   Layout Editor; and a widget isn't offered to one it would hold itself in (0b7e). */

import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

test('shows a widget inside another, its parameter bound there (0b7e)', async ({ page }) => {
	await page.request.post('/api/layouts', {
		data: {
			name: 'Greeting',
			parameters: [{ id: 'who', name: 'Who', type: 'string', default: 'nobody' }],
			components: [{ id: 'g', type: 'text', props: { text: { kind: 'param', param: 'who' } } }]
		}
	});
	await page.request.post('/api/layouts', { data: { name: 'Home Card', components: [{ id: 't', type: 'text', props: { text: s('Hello') } }] } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Home Card' }).click();

	// Add › Widget › Greeting: drawn with its parameter's default.
	const header = page.getByRole('toolbar', { name: 'Layout Editor header' });
	await header.getByRole('button', { name: 'Add', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Widget', exact: true }).hover();
	await page.getByRole('menuitem', { name: 'Greeting' }).click();
	const tree = page.getByRole('tree', { name: 'Components' });
	await expect(tree.getByRole('treeitem', { name: /Widget\s*Greeting/ })).toBeVisible();
	await expect(page.locator('.wv').first().getByText('nobody')).toBeVisible();

	// Its parameter bound to a value in the sidebar.
	const field = page.getByRole('textbox', { name: 'Who' });
	await field.fill('Ada');
	await expect(page.locator('.wv').first().getByText('Ada')).toBeVisible();

	// In Edit mode a click inside it selects it whole; its right-click opens it.
	await tree.getByRole('treeitem', { name: /^Text/ }).click();
	const nested = page.locator('.wn--widget');
	await nested.click();
	await expect(tree.getByRole('treeitem', { name: /Widget\s*Greeting/ })).toHaveAttribute('aria-selected', 'true');
	await header.getByRole('button', { name: 'Save', exact: true }).click();
	await expect.poll(async () => {
		const all = (await (await page.request.get('/api/layouts')).json()) as { layouts: { name: string; components: { type: string; params?: unknown }[] }[] };
		return all.layouts.find((w) => w.name === 'Home Card')?.components.find((c) => c.type === 'widget')?.params;
	}).toEqual({ who: s('Ada') });

	await nested.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Open in Layout Editor' }).click();
	await expect(page.getByRole('textbox', { name: 'Layout name' })).toHaveValue('Greeting');

	// Greeting can't show Home Card, which holds it, nor itself; another widget it can.
	await header.getByRole('button', { name: 'Add', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Widget', exact: true }).hover();
	const offered = page.getByRole('menu', { name: 'Widget' });
	await expect(offered.getByRole('menuitem', { name: 'Welcome' })).toBeVisible();
	await expect(offered.getByRole('menuitem', { name: 'Home Card' })).toHaveCount(0);
	await expect(offered.getByRole('menuitem', { name: 'Greeting' })).toHaveCount(0);
});

test('runs a nested widget’s source through the placement, and its own in the editor (0b7e)', async ({ page }) => {
	const inner = (await (
		await page.request.post('/api/layouts', {
			data: {
				name: 'Inner',
				sources: [{ id: 's', name: 'Data', workflow: 'lib:default-text-basics:root', update: 'load' }],
				components: [{ id: 't', type: 'text', props: { text: s('Inside') } }]
			}
		})
	).json()) as { id: string; key: string };
	const outer = (await (await page.request.post('/api/layouts', { data: { name: 'Outer', components: [{ id: 'n', type: 'widget', widget: inner.key }] } })).json()) as { key: string };
	await page.request.post('/api/dashboards', { data: { name: 'Holding', placements: [{ id: 'p', source: outer.key, x: 0, y: 0 }] } });
	const runs: { path: string; body: { path?: string[] } }[] = [];
	page.on('request', (r) => {
		if (r.method() === 'POST' && r.url().endsWith('/run')) runs.push({ path: new URL(r.url()).pathname, body: r.postDataJSON() });
	});

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: 'Holding' }).click();
	await expect(page.getByText('Inside')).toBeVisible();
	await expect.poll(() => runs.length).toBe(1);
	expect(runs[0].path).toMatch(/\/placements\/p\/run$/);
	expect(runs[0].body.path).toEqual(['n']);

	await page.getByRole('button', { name: 'Editor type: Dashboard' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Outer' }).click();
	await expect.poll(() => runs.length).toBe(2);
	expect(runs[1].path).toBe(`/api/layouts/${inner.id}/sources/s/run`);

	// Refresh has something to run, though Outer has no data source of its own.
	await page.getByRole('toolbar', { name: 'Layout Editor header' }).getByRole('button', { name: 'Refresh' }).click();
	await expect.poll(() => runs.length).toBe(3);
	expect(runs[2].path).toBe(`/api/layouts/${inner.id}/sources/s/run`);
});
