/* The Dashboard editor (docs/editors/dashboard/README.md): what Edit mode offers, the background,
   runs and spacing; and the Layout Editor's Close and dragging. */

import { expect, openLayout, test, type Page } from './fixtures.ts';

/** The Layout workspace's top area as a Dashboard editor, showing a new dashboard in Edit mode. */
async function newDashboard(page: Page): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: /^New/ }).first().click();
	// The header's Edit, which is there once the new dashboard is shown; the top bar has an Edit too
	// (B14).
	const header = page.getByRole('toolbar', { name: 'Dashboard header' });
	await expect(header.getByRole('button', { name: 'Edit', exact: true })).toBeVisible();
}

test('turns the toolbar off, and its button, outside Edit mode (144a)', async ({ page }) => {
	await newDashboard(page);
	const header = page.getByRole('toolbar', { name: 'Dashboard header' });
	const toolbar = page.getByRole('complementary', { name: 'Workflows, widgets and editors' });
	// On by default, in Edit mode.
	await expect(toolbar).toBeVisible();
	await header.getByRole('button', { name: 'Edit', exact: true }).click();
	await expect(toolbar).toBeHidden();
	await expect(header.getByRole('button', { name: 'Toolbar' })).toBeDisabled();
	await header.getByRole('button', { name: 'View', exact: true }).click();
	await expect(page.getByRole('menuitem', { name: /^Toolbar/ })).toBeDisabled();
});

test('offers the Widget tab only in Edit mode (c718)', async ({ page }) => {
	await newDashboard(page);
	const header = page.getByRole('toolbar', { name: 'Dashboard header' });
	await header.getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await expect(sidebar.getByRole('tab', { name: 'Widget' })).toBeVisible();
	await header.getByRole('button', { name: 'Edit', exact: true }).click();
	await expect(sidebar.getByRole('tab', { name: 'Widget' })).toHaveCount(0);
	await expect(sidebar.getByRole('tab', { name: 'Dashboard' })).toHaveAttribute('aria-selected', 'true');
});

test('has one background effect, the dashboard’s (e295)', async ({ page }) => {
	await newDashboard(page);
	await page.getByRole('toolbar', { name: 'Dashboard header' }).getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('tab', { name: 'Editor Settings' }).click();
	// The dashboard's Effects, following Preferences', and no area Background beside them.
	await expect(sidebar.getByRole('button', { name: 'Add Effect' })).toHaveCount(1);
	await expect(sidebar.getByRole('list', { name: 'Effects' })).toHaveCount(1);
	await expect(sidebar.getByRole('combobox', { name: /^Background: / })).toHaveCount(0);
	// A layer added is the dashboard's, saved with it.
	await sidebar.getByRole('button', { name: 'Add Effect' }).click();
	await page.getByRole('menuitem', { name: 'Grid', exact: true }).click();
	await expect(page.locator('.bd-layer .grid-wrap')).toHaveCount(1);
	await expect.poll(async () => {
		const { dashboards } = (await (await page.request.get('/api/dashboards')).json()) as { dashboards: { id: string }[] };
		const full = await Promise.all(dashboards.map(async (d) => (await page.request.get(`/api/dashboards/${d.id}`)).json()));
		return JSON.stringify(full.map((d) => d.background));
	}).toContain('"effect":"grid"');
	await page.reload();
	await expect(page.locator('.bd-layer .grid-wrap')).toHaveCount(1);
});

test('runs only the widget pressed, not its other copies (4e45)', async ({ page }) => {
	// One widget whose button runs its data source by hand, placed twice with different values,
	// and shown in the Layout Editor below as well.
	const widget = (await (
		await page.request.post('/api/layouts', {
			data: {
				name: 'Twice',
				sources: [{ id: 's', name: 'Data', workflow: 'lib:default-text-basics:root', update: 'manual' }],
				components: [{ id: 'b', type: 'button', on: { press: { run: ['s'] } } }]
			}
		})
	).json()) as { key: string };
	await page.request.post('/api/dashboards', {
		data: {
			name: 'Copies',
			placements: [
				{ id: 'one', source: widget.key, x: 0, y: 0 },
				{ id: 'two', source: widget.key, x: 4, y: 0 }
			]
		}
	});
	const runs: string[] = [];
	page.on('request', (r) => {
		if (r.method() === 'POST' && r.url().endsWith('/run')) runs.push(new URL(r.url()).pathname);
	});

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Twice' }).click();
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: 'Copies' }).click();

	const buttons = page.getByRole('button', { name: 'Run', exact: true });
	await expect(buttons).toHaveCount(3);
	expect(runs).toEqual([]);
	await buttons.first().click();
	await expect.poll(() => runs.length).toBe(1);
	await page.waitForTimeout(500);
	expect(runs).toEqual([expect.stringMatching(/\/placements\/one\/run$/)]);
});

test('runs a data source when shown, not when its update mode changes (f8c0)', async ({ page }) => {
	// Only when asked to start with, so it hasn't run a moment ago (which would hide a run).
	for (const name of ['Modes', 'Other'])
		await page.request.post('/api/layouts', {
			data: {
				name,
				sources: [{ id: 's', name: 'Data', workflow: 'lib:default-text-basics:root', update: 'manual' }],
				components: [{ id: 't', type: 'text' }]
			}
		});
	const runs: string[] = [];
	page.on('request', (r) => {
		if (r.method() === 'POST' && r.url().endsWith('/run')) runs.push(r.url());
	});
	const browse = async (name: string) => {
		await page.getByRole('button', { name: 'Browse layouts' }).click();
		await page.getByRole('menuitem', { name }).click();
	};

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await browse('Modes');
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('tab', { name: 'Data' }).click();
	for (const mode of ['On a timer, while shown', 'When it’s shown']) {
		await sidebar.getByRole('combobox', { name: /^Runs: / }).click();
		await page.getByRole('option', { name: mode }).click();
		await expect(sidebar.getByRole('combobox', { name: `Runs: ${mode}` })).toBeVisible();
	}
	await page.waitForTimeout(500);
	expect(runs).toEqual([]);

	// Shown again, it runs as its update mode says.
	await browse('Other');
	await browse('Modes');
	await expect.poll(() => runs.length).toBe(1);
});

test('says when a run by hand ends, in a toast and the placement’s outline (7808)', async ({ page }) => {
	const widget = (await (
		await page.request.post('/api/layouts', {
			data: {
				name: 'Pressed',
				sources: [{ id: 's', name: 'Data', workflow: 'lib:default-text-basics:root', update: 'manual' }],
				components: [{ id: 'b', type: 'button', on: { press: { run: ['s'] } } }]
			}
		})
	).json()) as { key: string };
	await page.request.post('/api/dashboards', { data: { name: 'Ends', placements: [{ id: 'one', source: widget.key, x: 0, y: 0 }] } });

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: 'Ends' }).click();
	await page.getByRole('button', { name: 'Run', exact: true }).click();
	await expect(page.getByRole('status').filter({ hasText: '“Pressed” finished' })).toBeVisible();
	await expect(page.getByRole('group', { name: 'Pressed' })).toHaveClass(/is-succeeded/);
});

test('spaces its placements as the dashboard says (8c02)', async ({ page }) => {
	await page.request.post('/api/dashboards', {
		data: { name: 'Spaced', gap: 20, placements: [{ id: 'a', source: 'lib:default-text-basics:root', x: 0, y: 0 }] }
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: 'Spaced' }).click();
	const grid = page.getByRole('group', { name: 'Text Basics' }).locator('..');
	await expect(grid).toHaveCSS('column-gap', '20px');
	await page.getByRole('toolbar', { name: 'Dashboard header' }).getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('tab', { name: 'Dashboard' }).click();
	await expect(sidebar.getByRole('slider', { name: 'Spacing (px)' })).toHaveAttribute('aria-valuenow', '20');
});

test('closes the widget it shows, and drags components into order (3fdd ed1d)', async ({ page }) => {
	await page.request.post('/api/layouts', {
		data: {
			name: 'Ordered',
			components: [
				{ id: 'c', type: 'card' },
				{ id: 't', type: 'text' },
				{ id: 'b', type: 'button' }
			]
		}
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Ordered' }).click();

	const tree = page.getByRole('tree', { name: 'Components' });
	const row = (name: string) => tree.getByRole('treeitem', { name: new RegExp(`^${name}`) });
	const order = () => tree.getByRole('treeitem').evaluateAll((rows) => rows.map((r) => `${r.getAttribute('aria-level')} ${r.textContent?.trim()}`));
	// The Button onto the top of the Text, then the Text into the Card's middle.
	await row('Button').dragTo(row('Text'), { targetPosition: { x: 20, y: 2 } });
	await expect.poll(order).toEqual(['1 Card', '1 Button', '1 Text']);
	const card = await row('Card').boundingBox();
	await row('Text').dragTo(row('Card'), { targetPosition: { x: 20, y: card!.height / 2 } });
	await expect.poll(order).toEqual(['1 Card', '2 Text', '1 Button']);
	// Undo puts it back.
	await page.keyboard.press('Control+z');
	await expect.poll(order).toEqual(['1 Card', '1 Button', '1 Text']);

	await page.getByRole('button', { name: 'Close layout' }).click();
	await expect(page.getByText('Choose a layout to edit.')).toBeVisible();
	// Its unsaved changes are kept.
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await expect(page.getByRole('menuitem', { name: /Ordered.*unsaved/ }).first()).toBeVisible();
});

test('saves a widget’s changes made after a workspace switch (B18)', async ({ page }) => {
	await page.request.post('/api/layouts', {
		data: { name: 'Switched', components: [{ id: 't', type: 'text' }, { id: 'b', type: 'button' }] }
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Switched' }).click();
	// Away and back: the editor that made the widget's draft is gone, and a new one shows it.
	await page.getByRole('tab', { name: 'Home' }).click();
	await page.getByRole('tab', { name: 'Layout' }).click();

	const tree = page.getByRole('tree', { name: 'Components' });
	const row = (name: string) => tree.getByRole('treeitem', { name: new RegExp(`^${name}`) });
	await row('Button').dragTo(row('Text'), { targetPosition: { x: 20, y: 2 } });
	await tree.hover();
	await page.keyboard.press('Control+s');
	const saved = async () => {
		const { layouts } = (await (await page.request.get('/api/layouts')).json()) as { layouts: { name: string; key: string }[] };
		const key = layouts.find((w) => w.name === 'Switched')!.key;
		const full = (await (await page.request.get(`/api/layouts/${encodeURIComponent(key)}`)).json()) as { components: { id: string }[] };
		return full.components.map((c) => c.id);
	};
	await expect.poll(saved).toEqual(['b', 't']);
});
