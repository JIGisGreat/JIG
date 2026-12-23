/* Placing on a dashboard and what a placement shows (docs/editors/dashboard/dashboards.md#layout): a
   placement landing below the fold is scrolled to and outlined, the user's own widgets are in Add, a
   form's title follows its workflow's name, a failed run doesn't show or carry the last run's results, and
   deleting the dashboard Home shows asks first, unless the Resource Manager has. */

import type { APIRequestContext } from '@playwright/test';
import { expect, openLayout, test, undoable, type Page } from './fixtures.ts';

async function showDashboard(page: Page, name: string): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name, exact: true }).click();
}

const header = (page: Page) => page.getByRole('toolbar', { name: 'Dashboard header' });

/** A workflow listing a folder's names, its Folder a parameter: a folder that isn't there fails. */
async function peekWorkflow(request: APIRequestContext): Promise<void> {
	const data = {
		format: 'jig.workflow',
		version: 4,
		id: 'peek',
		name: 'Peek',
		root: 'root',
		groups: {
			root: {
				name: 'Peek',
				interface: {
					inputs: [{ id: 'folder', name: 'Folder', type: 'string', default: '', description: '' }],
					outputs: [{ id: 'names', name: 'Names', type: 'json', default: null, description: '' }]
				},
				nodes: [
					{ id: 'in', type: 'core.group_input', position: [-400, 0] },
					{ id: 'lf', type: 'file.load_folder', position: [0, 0] },
					{ id: 'out', type: 'core.group_output', position: [400, 0] }
				],
				links: [
					{ id: 'l1', from: ['in', 'folder'], to: ['lf', 'folder'] },
					{ id: 'l2', from: ['lf', 'names'], to: ['out', 'names'] }
				]
			}
		}
	};
	const res = await request.put('/api/workflows/peek', { data });
	expect(res.ok(), await res.text()).toBe(true);
}

test('scrolls to and outlines what’s placed below the fold', async ({ page }) => {
	await page.request.post('/api/dashboards', {
		data: { name: 'Tall', placements: [{ id: 'big', source: 'area', area: { type: 'info' }, x: 0, y: 0, w: 12, h: 30 }] }
	});
	await showDashboard(page, 'Tall');
	await header(page).getByRole('button', { name: 'Edit', exact: true }).click();
	const toolbar = page.getByRole('complementary', { name: 'Workflows, widgets and editors' });
	await toolbar.getByRole('button', { name: 'Text Basics', exact: true }).click();
	const placed = page.getByRole('group', { name: 'Text Basics' });
	await expect(placed).toBeInViewport();
	await expect(placed).toHaveClass(/is-placed/);
	// Tall enough for its results (QA-170).
	const boards = (await (await page.request.get('/api/dashboards')).json()) as { dashboards: { name: string; placements: { source: string; h: number }[] }[] };
	expect(boards.dashboards.find((d) => d.name === 'Tall')!.placements.find((p) => p.source !== 'area')!.h).toBe(5);
});

test('lists the user’s own widgets in Add, under Others', async ({ page }) => {
	await page.request.post('/api/layouts', { data: { name: 'Mine', components: [{ id: 't', type: 'text' }] } });
	await page.request.post('/api/dashboards', { data: { name: 'Board' } });
	await showDashboard(page, 'Board');
	await header(page).getByRole('button', { name: 'Edit', exact: true }).click();
	await header(page).getByRole('button', { name: 'Add', exact: true }).click();
	const menu = page.getByRole('menu', { name: 'Add' });
	await menu.getByRole('tab', { name: 'Widgets' }).click();
	await expect(menu.getByRole('group', { name: 'Others' })).toBeVisible();
	await menu.getByRole('menuitem', { name: 'Mine', exact: true }).click();
	await expect(page.getByRole('group', { name: 'Mine' })).toBeVisible();
});

test('a form follows its workflow’s new name, and a failed run shows no old results', async ({ page, request }) => {
	await peekWorkflow(request);
	expect((await request.put('/api/files/raw?path=Peeked/a-note.txt', { data: 'hello' })).ok()).toBe(true);
	const shower = await request.post('/api/layouts', {
		data: {
			name: 'Shower',
			parameters: [{ id: 'names', type: 'string' }],
			components: [{ id: 't', type: 'text', props: { text: { kind: 'param', param: 'names' } } }]
		}
	});
	const { key } = (await shower.json()) as { key: string };
	const wired = { names: { kind: 'placement', placement: 'f', output: 'names' } };
	await request.post('/api/dashboards', {
		data: {
			name: 'Forms',
			placements: [
				{ id: 'f', source: 'lib:peek:root', x: 0, y: 0, w: 6, h: 4, values: { folder: 'Peeked' } },
				{ id: 's', source: key, x: 6, y: 0, w: 6, h: 2, bindings: wired }
			]
		}
	});
	await showDashboard(page, 'Forms');
	const form = page.getByRole('group', { name: 'Peek' });
	const shown = page.getByRole('group', { name: 'Shower' });
	await form.getByRole('button', { name: 'Run', exact: true }).click();
	await expect(form.getByText('a-note.txt')).toBeVisible();
	await expect(shown.getByText('a-note.txt')).toBeVisible();

	// A run that fails shows its error, not the names of the run before.
	await form.getByRole('textbox', { name: 'Folder' }).fill('Not There');
	await form.getByRole('textbox', { name: 'Folder' }).press('Enter');
	await form.getByRole('button', { name: 'Run', exact: true }).click();
	await expect(page.getByRole('status').filter({ hasText: '“Peek” failed' })).toBeVisible();
	await expect(form.getByText('a-note.txt')).toHaveCount(0);
	// Nor does what's wired to its results carry them.
	await expect(shown.getByText('a-note.txt')).toHaveCount(0);

	// Renamed, the form's title is the new name, without the dashboard saved again.
	const doc = await (await request.get('/api/workflows/peek')).json();
	expect((await request.put('/api/workflows/peek', { data: { ...doc, name: 'Peek Renamed' } })).ok()).toBe(true);
	await expect(page.getByRole('group', { name: 'Peek Renamed' })).toBeVisible();
});

test('asks before deleting the dashboard Home shows', async ({ page }) => {
	await showDashboard(page, 'Home');
	await header(page).getByRole('button', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Delete', exact: true }).click();
	const asked = page.getByRole('dialog', { name: 'Delete “Home”, the dashboard Home shows?' });
	await expect(asked).toBeVisible();
	await asked.getByRole('button', { name: 'Cancel' }).click();
	expect((await page.request.get('/api/dashboards/home')).ok()).toBe(true);
	// Another dashboard is deleted without asking, Undo bringing it back.
	await page.request.post('/api/dashboards', { data: { name: 'Spare' } });
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: 'Spare', exact: true }).click();
	await header(page).getByRole('button', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Delete', exact: true }).click();
	await expect(page.getByRole('dialog')).toHaveCount(0);
	await expect.poll(async () => ((await (await page.request.get('/api/dashboards')).json()) as { dashboards: { name: string }[] }).dashboards.map((d) => d.name)).not.toContain('Spare');
});

test('the Resource Manager deleting Home’s dashboard, with another or alone, asks once', async ({ page }) => {
	expect((await page.request.post('/api/dashboards', { data: { name: 'Homely Spare' } })).ok()).toBe(true);
	const names = async () => ((await (await page.request.get('/api/dashboards')).json()) as { dashboards: { name: string }[] }).dashboards.map((d) => d.name).filter((n) => n.startsWith('Home')).sort();
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.getByRole('searchbox', { name: 'Search resources' }).fill('Home');
	const grid = page.getByRole('listbox', { name: 'Resources' });
	await grid.getByRole('option').filter({ hasText: /Home Dashboard/ }).click();
	await grid.getByRole('option').filter({ hasText: 'Homely Spare' }).click({ modifiers: ['Control'] });
	await expect(grid.getByRole('option', { selected: true })).toHaveCount(2);
	await page.keyboard.press('x');
	await page.getByRole('dialog', { name: 'Delete 2 resources?' }).getByRole('button', { name: 'Delete', exact: true }).click();
	// Its question was the one asked: Home's isn't asked again.
	await expect.poll(names).toEqual([]);
	await expect(page.getByRole('dialog')).toHaveCount(0);
	await undoable(page, 'Delete 2 Resources');
	await page.keyboard.press('Control+z');
	await expect.poll(names).toEqual(['Home', 'Homely Spare']);

	// Alone, too: its own question, and not Home's after it.
	await grid.getByRole('option').filter({ hasText: /Home Dashboard/ }).click();
	await expect(grid.getByRole('option', { selected: true })).toHaveCount(1);
	await page.keyboard.press('x');
	await page.getByRole('dialog', { name: 'Delete “Home”, the dashboard Home shows?' }).getByRole('button', { name: 'Delete', exact: true }).click();
	await expect.poll(names).toEqual(['Homely Spare']);
	await expect(page.getByRole('dialog')).toHaveCount(0);
});

test('a deleted widget’s placement is titled Widget, as on a wall that reads it afresh (QA-167)', async ({ page, request }) => {
	const made = (await (await request.post('/api/layouts', { data: { name: 'Light', components: [{ id: 't', type: 'text' }] } })).json()) as { id: string; key: string };
	await request.post('/api/dashboards', { data: { name: 'Lights', placements: [{ id: 'w', source: made.key, x: 0, y: 0, w: 6, h: 2 }] } });
	await showDashboard(page, 'Lights');
	await expect(page.getByRole('group', { name: 'Light', exact: true })).toBeVisible();
	expect((await request.delete(`/api/layouts/${made.id}`)).ok()).toBe(true);
	await expect(page.getByRole('group', { name: 'Widget', exact: true })).toBeVisible();
	await expect(page.getByText('The widget is missing. Undo its delete, or remove it in Edit mode.')).toBeVisible();
});
