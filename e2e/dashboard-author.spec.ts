/* The author's state and the viewer's (docs/editors/dashboard/apps.md#the-authors-state): with Keep
   Author's State on, a form's typed values last the session, the next starts from what's saved,
   and Save as Author's State saves what's shown. */

import { expect, openLayout, test, type Page } from './fixtures.ts';

const show = async (page: Page) => {
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: 'App' }).click();
};

test('keeps a viewer’s typed values for the session, and saves the author’s', async ({ page }) => {
	const res = await page.request.post('/api/dashboards', {
		data: {
			name: 'App',
			keep_author: true,
			placements: [{ id: 'form', source: 'lib:default-recall:root', x: 0, y: 0, w: 6, h: 4, update: 'manual', values: { query: 'Saved' } }]
		}
	});
	expect(res.ok(), await res.text()).toBe(true);
	const { id } = (await res.json()) as { id: string };
	const saved = async () => {
		const d = (await (await page.request.get(`/api/dashboards/${id}`)).json()) as { placements: { values: Record<string, unknown> }[] };
		return d.placements[0].values.query;
	};

	await openLayout(page);
	await show(page);
	const query = page.getByRole('textbox', { name: 'Query' });
	await expect(query).toHaveValue('Saved');
	await query.fill('Viewer’s');
	await page.waitForTimeout(1000);
	expect(await saved()).toBe('Saved');

	// The next session starts from what's saved.
	await page.reload();
	await expect(query).toHaveValue('Saved');

	// The author saves what's shown.
	await query.fill('Author’s');
	await page.getByRole('toolbar', { name: 'Dashboard header' }).getByRole('button', { name: 'Sidebar' }).click();
	await expect(page.getByRole('checkbox', { name: 'Keep Author’s State' })).toBeChecked();
	await page.getByRole('button', { name: 'Save as Author’s State' }).click();
	await expect.poll(saved).toBe('Author’s');
	await page.reload();
	await expect(query).toHaveValue('Author’s');
});
