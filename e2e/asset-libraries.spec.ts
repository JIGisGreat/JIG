/* Asset libraries (docs/library/assets.md#asset-libraries): Essentials, the shipped defaults (here
   the suite's own, e2e/defaults), browsed read only in the Resource Manager's library menu and
   appended from there, and linked from the Add menu's menu for it; a package no trusted signer
   signed asked about before it's added. */

import { expect, openLayout, overCanvas, test } from './fixtures.ts';

test('Essentials is browsed read only and appended from in the Resource Manager', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.locator('label[data-tooltip="List"]').click();
	const list = page.getByRole('listbox', { name: 'Resources' });
	await expect(list.getByRole('option').filter({ hasText: 'Essentials' })).toHaveCount(0);

	await page.getByRole('combobox', { name: 'Asset Library' }).click();
	await page.getByRole('listbox', { name: 'Asset Library' }).getByRole('option', { name: 'Essentials', exact: true }).click();
	const recall = list.getByRole('option').filter({ hasText: 'Recall' }).filter({ hasText: 'Essentials' });
	await expect(recall).toBeVisible();
	await recall.click();
	const side = page.getByRole('complementary', { name: 'Resource' });
	await expect(side.getByText(/In the library “Essentials”, which is read only/)).toBeVisible();
	await expect(side.getByRole('textbox', { name: 'Name' })).toBeDisabled();

	await recall.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Append', exact: true }).click();
	await expect(page.getByText('Appended “Recall”').first()).toBeVisible();
});

test('the Add menu links an asset from Essentials, read only inside', async ({ page }) => {
	await openLayout(page);
	await overCanvas(page);
	await page.keyboard.press('Shift+A');
	await page.getByRole('tab', { name: 'Essentials' }).hover();
	await page.getByRole('menuitem', { name: /^Summarize Text/ }).last().click();
	const node = page.locator('.svelte-flow__node').filter({ hasText: 'Summarize Text' });
	await expect(node).toHaveCount(1);
	await expect(node.getByRole('button', { name: /^Linked from the library “Essentials”/ })).toBeVisible();
	await node.getByText('Summarize Text').first().click();
	await overCanvas(page);
	await page.keyboard.press('Tab');
	await expect(page.getByText('Linked from “Summarize Text” in the library “Essentials”: read-only')).toBeVisible();
	await expect(page.getByRole('button', { name: 'Make Local' })).toBeVisible();
});

test('a package no trusted signer signed is asked about before it\'s added as a library (F50e)', async ({ page, request }) => {
	expect((await request.post('/api/export', { data: { workflows: ['default-text-basics'], path: 'Kit.jig', name: 'Kit' } })).ok()).toBe(true);
	await page.goto('/');
	await page.getByRole('button', { name: 'Edit', exact: true }).first().click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByRole('tab', { name: 'Save & Load', exact: true }).click();
	await prefs.getByRole('tab', { name: 'Assets', exact: true }).click();
	await prefs.getByRole('button', { name: 'Add Library…' }).click();
	const picker = page.getByRole('dialog', { name: 'Add Asset Library' });
	await picker.getByText('Kit.jig', { exact: true }).click();
	await picker.getByRole('button', { name: 'Use', exact: true }).click();

	const ask = page.getByRole('dialog', { name: 'Add “Kit.jig”?' });
	await expect(ask.getByText('Kit.jig: not signed')).toBeVisible();
	const libraries = async () => (await (await request.get('/api/asset-libraries')).json()).libraries.length;
	const before = await libraries();
	await ask.getByRole('button', { name: 'Add Anyway' }).click();
	await expect(ask).toBeHidden();
	await expect.poll(libraries).toBe(before + 1);
});

test('a workspace in a library is labelled as a workspace and appended as a saved one (F53)', async ({ page, request }) => {
	const root = { kind: 'area', id: 'a1', type: 'node', spaces: {} };
	const made = await request.post('/api/workspaces', { data: { id: 'ws-kit', workspace: { id: 'ws-kit', name: 'Kit Desk', root } } });
	expect(made.ok()).toBe(true);
	const key = (await made.json()).key as string;
	expect((await request.patch(`/api/workspaces/${key.replace('workspace:', '')}`, { data: { asset: true } })).ok()).toBe(true);
	expect((await request.post('/api/export', { data: { items: [key], path: 'Desks.jig', name: 'Desks' } })).ok()).toBe(true);
	expect((await request.post('/api/asset-libraries', { data: { path: 'Desks.jig', name: 'Desks', allow_untrusted: true } })).ok()).toBe(true);

	expect((await request.delete(`/api/workspaces/${key.replace('workspace:', '')}`)).ok()).toBe(true);

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.locator('label[data-tooltip="List"]').click();
	await page.getByRole('combobox', { name: 'Asset Library' }).click();
	await page.getByRole('listbox', { name: 'Asset Library' }).getByRole('option', { name: 'Desks', exact: true }).click();
	const list = page.getByRole('listbox', { name: 'Resources' });
	const desk = list.getByRole('option').filter({ hasText: 'Kit Desk' });
	await expect(desk).toContainText('Workspace · Desks');
	await expect(list.getByText('undefined')).toHaveCount(0);
	await desk.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Append', exact: true }).click();
	await expect(page.getByText('Appended “Kit Desk”').first()).toBeVisible();
	const names = async () => ((await (await request.get('/api/workspaces')).json()).workspaces as { name: string; default?: boolean }[]).filter((w) => !w.default && w.name === 'Kit Desk').length;
	await expect.poll(names).toBe(1);
});
