/* Preferences › Imports (docs/library/sharing/importing.md#the-imports-list): an import's things
   with their states, Reset and Remove asking first, Forget; and the export dialogs' Include tools'
   catalogues (docs/library/sharing/exporting.md#what-exports-leave-out). */

import type { APIRequestContext, Page } from '@playwright/test';
import { expect, menu, openLayout, test } from './fixtures.ts';

/** A workflow of its own exported to `file`, deleted, and imported back from it. */
async function imported(request: APIRequestContext, id: string, file: string): Promise<void> {
	const wf = await (await request.get('/api/workflows/default-text-basics')).json();
	wf.id = id;
	wf.name = 'Imported Words';
	expect((await request.put(`/api/workflows/${id}`, { data: wf })).ok()).toBe(true);
	expect((await request.post('/api/export', { data: { workflows: [id], path: file } })).ok()).toBe(true);
	expect((await request.delete(`/api/workflows/${id}`)).ok()).toBe(true);
	const res = await request.post('/api/import', { data: { path: file, name: file, conflict: 'keep_both', allow_untrusted: true } });
	expect(res.ok()).toBe(true);
}

async function imports(page: Page): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: 'Imports', exact: true }).click();
}

test('an import lists its things, resets one changed since and is removed, asking first', async ({ page, request }) => {
	await imported(request, 'imp-words', 'Words.jig');
	await imports(page);
	const rec = page.getByRole('group', { name: 'Words.jig' });
	await expect(rec).toContainText('Imported Words');
	await expect(rec).toContainText('As imported');

	// Changed since: Reset asks, since the change is lost.
	const wf = await (await request.get('/api/workflows/imp-words')).json();
	for (const n of wf.groups[wf.root].nodes) n.position = [n.position[0] + 40, n.position[1]];
	expect((await request.put('/api/workflows/imp-words', { data: wf })).ok()).toBe(true);
	await expect(rec).toContainText('Changed');
	await rec.getByRole('button', { name: 'Reset', exact: true }).click();
	const reset = page.getByRole('dialog', { name: 'Reset “Imported Words”?' });
	await expect(reset).toContainText('Changed: “Imported Words”');
	await reset.getByRole('button', { name: 'Reset', exact: true }).click();
	await expect(rec).toContainText('As imported');

	// Remove asks, and deletes what the import added.
	await rec.getByRole('button', { name: 'Remove…' }).click();
	const remove = page.getByRole('dialog', { name: 'Remove the import “Words.jig”?' });
	await remove.getByRole('button', { name: 'Remove', exact: true }).click();
	await expect(rec).toBeHidden();
	await expect.poll(async () => (await request.get('/api/workflows/imp-words')).status()).toBe(404);
});

test('Forget keeps what an import added and drops it from the list', async ({ page, request }) => {
	await imported(request, 'imp-kept', 'Kept.jig');
	await imports(page);
	const rec = page.getByRole('group', { name: 'Kept.jig' });
	await rec.getByRole('button', { name: 'Forget…' }).click();
	await page.getByRole('dialog', { name: 'Forget the import “Kept.jig”?' }).getByRole('button', { name: 'Forget', exact: true }).click();
	await expect(rec).toBeHidden();
	expect((await request.get('/api/workflows/imp-kept')).status()).toBe(200);
	expect((await (await request.get('/api/imports')).json()).imports).toHaveLength(0);
});

test('Export Workspace… and Export Workflow… offer Include tools\' catalogues', async ({ page }) => {
	await openLayout(page);
	await menu(page, 'File', 'Export Workspace…');
	const dialog = page.getByRole('dialog', { name: /^Export “/ });
	const tick = dialog.locator('label').filter({ hasText: "Include tools' catalogues" });
	await expect(tick).toBeVisible();
	await tick.click();
	await expect(dialog.getByRole('checkbox', { name: "Include tools' catalogues" })).toBeChecked();
	await dialog.getByRole('textbox', { name: 'File name' }).fill('Space.jig');
	await dialog.getByRole('button', { name: 'Export', exact: true }).click();
	await expect(dialog).toBeHidden();
	await expect(page.getByText(/^Exported “.*” to .*Space\.jig\.$/)).toBeVisible();

	// Kept for the session; Make Local carries one workflow, so it isn't offered.
	await menu(page, 'File', 'Export Workflow…');
	const wf = page.getByRole('dialog', { name: 'Export “Text Basics”' });
	await expect(wf.getByRole('checkbox', { name: "Include tools' catalogues" })).toBeChecked();
	await wf.getByText('Make Local', { exact: true }).click();
	await expect(wf.getByRole('checkbox', { name: "Include tools' catalogues" })).toHaveCount(0);
});
