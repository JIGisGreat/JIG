/* A layout the window can't use as it is never locks it out, and is never saved over unkept
   (docs/editors/window/workspaces.md#a-layout-that-cant-be-read, QA-27, QA-40, QA-140, QA-141). */

import { expect, openLayout, putLayout, test } from './fixtures.ts';

const info = { kind: 'area', id: 'a-ok', type: 'info', spaces: {} };

test('an editor this JIG lacks, a split missing a part and a repeated id are mended, and a copy is kept', async ({ page, request }) => {
	await openLayout(page);
	await putLayout(page, request, {
		version: 1,
		active: 'w-bad',
		workspaces: [
			null,
			{ id: 'w-bad', name: 'Mended', root: { kind: 'split', id: 's', dir: 'row', ratio: 0.5, a: { kind: 'area', id: 'a-x', type: 'hologram', spaces: {} } } },
			{ id: 'w-bad', name: 'Twin', root: info, maximized: 'nowhere' },
			{ id: 'w-empty', name: 'Empty' }
		]
	});
	await page.reload();
	await expect(page.getByText('Part of your saved layout couldn’t be read')).toBeVisible();
	const tabs = page.getByRole('tablist', { name: 'Workspaces' }).getByRole('tab');
	await expect(tabs.filter({ hasText: 'Mended' })).toBeVisible();
	await expect(tabs.filter({ hasText: 'Twin' })).toBeVisible();
	// The empty one has an Info area to start from, and the area of an unknown editor shows Info.
	await tabs.filter({ hasText: 'Empty' }).click();
	await expect(page.getByRole('toolbar', { name: 'Info header' })).toBeVisible();
	await tabs.filter({ hasText: 'Mended' }).click();
	await expect(page.getByRole('toolbar', { name: 'Info header' })).toBeVisible();
	// A copy was made before the window wrote the mended layout over the file.
	const kept = await (await request.post('/api/layout/set-aside')).json();
	expect(kept.kept).toMatch(/^layout\.json\.bad(-\d+)?$/);
});

test('a layout of a newer version gives way to the startup set, kept beside it, not saved over', async ({ page, request }) => {
	await openLayout(page);
	await putLayout(page, request, { version: 2, active: 'x', workspaces: [{ id: 'x', name: 'From Newer' }] });
	await page.reload();
	await expect(page.getByText('Your saved layout couldn’t be read')).toBeVisible();
	const tabs = page.getByRole('tablist', { name: 'Workspaces' }).getByRole('tab');
	await expect(tabs.filter({ hasText: 'Home' })).toBeVisible();
	await expect(tabs.filter({ hasText: 'Layout' })).toBeVisible();
	await expect(tabs.filter({ hasText: 'From Newer' })).toHaveCount(0);
	// The window saved its own, and the newer one's file is kept.
	await expect.poll(async () => (await (await request.get('/api/layout')).json()).version).toBe(1);
	const kept = await (await request.post('/api/layout/set-aside')).json();
	expect(kept.kept).toMatch(/^layout\.json\.bad(-\d+)?$/);
});
