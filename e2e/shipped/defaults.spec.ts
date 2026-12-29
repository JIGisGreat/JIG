/* Preferences › Defaults on the defaults JIG ships (playwright.shipped.config.ts): the shipped
   workspaces are listed with the rest, and a deleted one is brought back from there. */

import { expect, putLayout, test } from '../fixtures.ts';

test('a deleted shipped workspace is listed under Workspaces in Defaults, and restored from there', async ({ page, request }) => {
	await page.goto('/');
	await expect(page.locator('.tb-tab').first()).toHaveText('Home', { timeout: 60_000 });
	expect((await request.delete('/api/workspaces/ws-calendar')).ok()).toBe(true);
	await page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'File', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Restore Defaults…', exact: true }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	const table = prefs.locator('table', { has: page.getByRole('columnheader', { name: 'Workspaces', exact: true }) });
	const row = table.getByRole('row', { name: /Calendar/ });
	await expect(row).toContainText('Deleted');
	await row.getByRole('button', { name: 'Restore', exact: true }).click();
	await expect(row).toContainText('Unchanged');
	expect((await request.get('/api/workspaces/ws-calendar')).ok()).toBe(true);
});

test('the Workflows workspace’s Resource Manager shows Workflows and Behaviours alone', async ({ page, request }) => {
	await page.goto('/');
	await expect(page.locator('.tb-tab').first()).toHaveText('Home', { timeout: 60_000 });
	await page.getByRole('tab', { name: 'Workflows', exact: true }).click();
	await expect(page.locator('.rm-main')).toBeVisible();
	// Its header is hidden as shipped, so it's shown to read the filter's label.
	type Tree = { kind: string; type?: string; a?: Tree; b?: Tree; settings?: { assets?: { header_hidden?: boolean } } };
	await expect.poll(async () => !!(await (await request.get('/api/layout')).json()).workspaces).toBe(true);
	const layout = await (await request.get('/api/layout')).json();
	const stack: Tree[] = layout.workspaces.map((w: { root: Tree }) => w.root).filter(Boolean);
	while (stack.length) {
		const t = stack.pop()!;
		if (t.kind === 'area' && t.type === 'assets') t.settings!.assets!.header_hidden = false;
		if (t.kind === 'split') stack.push(t.a!, t.b!);
	}
	await putLayout(page, request, layout);
	await page.reload();
	await page.getByRole('tab', { name: 'Workflows', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Resource Manager header' });
	await expect(header.getByRole('button', { name: 'Filter: Workflows, Behaviours' })).toBeVisible();
});
