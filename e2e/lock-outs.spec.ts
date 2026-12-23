/* Saved documents that used to take the window down (docs/editors/window/workspaces.md#a-layout-that-cant-be-read,
   docs/editors/dashboard/wiring.md#logic-in-the-wiring; QA-27, QA-28): a placement a logic node reads
   removed, and an editor that throws as it's drawn, which fails in its own area. */

import { expect, openLayout, putLayout, test } from './fixtures.ts';

test('removing a placement a wiring logic node reads leaves the window working (QA-28)', async ({ page }) => {
	const thermo = (await (await page.request.post('/api/layouts', {
		data: {
			name: 'Thermo',
			components: [{ id: 'tf', type: 'textfield', props: { label: { kind: 'static', value: 'Temperature' } } }],
			outputs: [{ id: 'temp', name: 'Temperature', type: 'float', value: { kind: 'control', component: 'tf' } }]
		}
	})).json()) as { key: string };
	const note = { id: 'note', source: 'area', area: { type: 'text' }, x: 4, y: 0, w: 6, h: 4, bindings: { text: { kind: 'placement', placement: 'cmp', output: 'result' } } };
	const made = (await (await page.request.post('/api/dashboards', {
		data: {
			name: 'Gone',
			placements: [{ id: 'thermo', source: thermo.key, x: 0, y: 0, w: 4, h: 3 }, note],
			logic: [{ id: 'cmp', type: 'logic.compare', values: {}, properties: {}, bindings: { a: { kind: 'placement', placement: 'thermo', output: 'temp' } } }]
		}
	})).json()) as { id: string };

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: 'Gone', exact: true }).click();
	await expect(page.getByRole('textbox', { name: 'Temperature' })).toBeVisible();

	// In Edit mode the form is selected and removed with X, while the Compare still reads it: the
	// editor's copy has the wire for a moment before the engine drops it.
	const header = page.getByRole('toolbar', { name: 'Dashboard header' });
	await header.getByRole('button', { name: 'Edit', exact: true }).click();
	const form = page.getByRole('group', { name: 'Thermo', exact: true });
	await form.click();
	await form.hover();
	await page.keyboard.press('x');
	await expect.poll(async () => ((await (await page.request.get(`/api/dashboards/${made.id}`)).json()) as { placements: unknown[] }).placements.length).toBe(1);
	await expect(header).toBeVisible();
	await expect(page.locator('.cm-content')).toBeVisible();
});

test('an editor that throws as it is drawn fails in its own area, and the rest of the window works (QA-27)', async ({ page, request, errors }) => {
	await openLayout(page);
	const files = { kind: 'area', id: 'a-files', type: 'files', spaces: { files: { path: 5 } } };
	const info = { kind: 'area', id: 'a-info', type: 'info', spaces: {} };
	await putLayout(page, request, {
		version: 1,
		active: 'w-b',
		workspaces: [{ id: 'w-b', name: 'Broken', root: { kind: 'split', id: 's', dir: 'row', ratio: 0.5, a: files, b: info } }]
	});
	await page.reload();
	const broken = page.getByTestId('area-broken');
	await expect(broken).toBeVisible();
	await expect(broken).toContainText('couldn’t be drawn');
	// The other area and the tabs work.
	await expect(page.getByRole('toolbar', { name: 'Info header' })).toBeVisible();
	await expect(page.getByRole('tab', { name: 'Broken' })).toBeVisible();
	await broken.getByRole('button', { name: 'Try Again' }).click();
	await expect(broken).toBeVisible();
	await broken.getByRole('button', { name: 'Show Info Instead' }).click();
	await expect(broken).toHaveCount(0);
	await expect(page.getByRole('toolbar', { name: 'Info header' })).toHaveCount(2);
	// Svelte reports the throw it caught; that is the boundary working.
	expect(errors.length).toBeGreaterThan(0);
	await page.waitForTimeout(500);
	errors.length = 0;
});
