/* The Sites editor in a project (docs/library/projects.md#being-in-a-project): its browser lists
   the project's sites and it shows the first of them, All Projects in its filters every site. */

import { expect, openLayout, test } from './fixtures.ts';

test('in a project the Sites editor shows and lists its sites, All Projects every one', async ({ page, request }) => {
	await request.post('/api/sites', { data: { name: 'Outside' } });
	await openLayout(page);

	// Into a new project, from the top bar's selector.
	const selector = page.getByRole('group', { name: 'Projects' });
	if (!(await selector.isVisible())) await page.getByRole('button', { name: 'Project', exact: true }).click();
	await selector.getByRole('button', { name: 'New' }).click();
	const name = selector.getByRole('textbox', { name: 'Project name' });
	await expect(name).toHaveValue('Project');
	await name.press('Enter');
	await expect(page.locator('.sb-project')).toHaveText('Project');
	await page.keyboard.press('Escape');

	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Sites', exact: true }).click();
	const area = page.getByRole('region', { name: 'Pages and posts', exact: true });
	await expect(area.getByText('This project has no site yet', { exact: false })).toBeVisible();

	// One made here joins the project and is shown.
	await area.getByRole('button', { name: 'New Site', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Sites header' });
	await expect(header.getByRole('textbox', { name: /site name/i })).toHaveValue('Site');
	await header.getByRole('button', { name: /^Browse sites$/i }).click();
	await expect(page.getByRole('menuitem', { name: 'Site', exact: true })).toBeVisible();
	await expect(page.getByRole('menuitem', { name: 'Outside', exact: true })).toHaveCount(0);
	await page.keyboard.press('Escape');

	// All Projects lists the rest.
	await header.getByRole('button', { name: 'Filter', exact: true }).click();
	await page.getByRole('dialog', { name: 'Filter' }).getByText('All Projects', { exact: true }).click();
	await expect(header.getByRole('button', { name: 'Filter: All Projects' })).toBeVisible();
	await page.keyboard.press('Escape');
	await header.getByRole('button', { name: /^Browse sites$/i }).click();
	await expect(page.getByRole('menuitem', { name: 'Outside', exact: true })).toBeVisible();
});
