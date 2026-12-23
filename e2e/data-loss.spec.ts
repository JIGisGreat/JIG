/* What used to be lost without a word (QA-37 to QA-44, QA-133): a layout, dashboard or workflow
   written over by an older copy, a workspace deleted for good, notes left in a field, a dialog
   closed under new recovery codes, and the first character of a composed word. */

import { expect, openLayout, putLayout, test, type Page } from './fixtures.ts';

const tabs = (page: Page) => page.getByRole('toolbar', { name: 'Top bar' });

test('the window takes up a layout another tab wrote, keeping its own change too (QA-41)', async ({ page, request }) => {
	await openLayout(page);
	// Another tab (or an agent) renames the workspace in the saved layout.
	const layout = await (await request.get('/api/layout')).json();
	layout.workspaces = layout.workspaces.map((w: { name: string }) => (w.name === 'Layout' ? { ...w, name: 'Elsewhere' } : w));
	await putLayout(page, request, layout);

	// This window's next change is made over it: both are saved, and nothing is said.
	await tabs(page).getByRole('tab', { name: 'Home' }).click();
	await expect(tabs(page).getByRole('tab', { name: 'Elsewhere' })).toBeVisible();
	await expect(tabs(page).getByRole('tab', { name: 'Layout', exact: true })).toHaveCount(0);
	const home = layout.workspaces.find((w: { home?: boolean }) => w.home).id;
	await expect.poll(async () => (await (await request.get('/api/layout')).json()).active).toBe(home);
	const saved = (await (await request.get('/api/layout')).json()).workspaces.map((w: { name: string }) => w.name);
	expect(saved).toContain('Elsewhere');
	expect(saved).not.toContain('Layout');
	expect(await page.getByText(/changed elsewhere/).count()).toBe(0);
});

test('deleting a workspace is an undo step that brings it back whole (QA-42)', async ({ page }) => {
	await openLayout(page);
	await tabs(page).getByRole('tab', { name: 'Layout', exact: true }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete', exact: true }).click();
	await expect(tabs(page).getByRole('tab', { name: 'Layout', exact: true })).toHaveCount(0);
	await tabs(page).hover();
	await page.keyboard.press('Control+z');
	await expect(tabs(page).getByRole('tab', { name: 'Layout', exact: true })).toBeVisible();
	await expect(page.getByRole('toolbar', { name: 'Node Editor header' }).getByRole('textbox', { name: 'Workflow name' })).toBeVisible();
});

test('a dashboard change is saved only over what was read, and undo never removes another’s (QA-41)', async ({ page, request }) => {
	type Board = { id: string; name: string; gap: number };
	const boards = async () => (await (await request.get('/api/dashboards')).json()).dashboards as Board[];
	const had = new Set((await boards()).map((d) => d.id));
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Dashboard', exact: true }).click();
	await page.getByRole('button', { name: 'Browse dashboards' }).click();
	await page.getByRole('menuitem', { name: /^New/ }).first().click();
	const header = page.getByRole('toolbar', { name: 'Dashboard header' });
	await expect(header.getByRole('button', { name: 'Edit', exact: true })).toBeVisible();
	await header.getByRole('button', { name: 'Sidebar' }).click();
	await page.getByRole('tab', { name: 'Dashboard', exact: true }).click();
	const name = page.getByRole('textbox', { name: 'Name', exact: true });
	const mine = async () => (await boards()).find((d) => !had.has(d.id))!;
	const id = (await mine()).id;

	await name.fill('Mine');
	await name.press('Enter');
	await expect.poll(async () => (await mine()).name).toBe('Mine');
	// An agent changes the spacing (no expect); undoing the rename would write the older copy over it.
	expect((await request.patch(`/api/dashboards/${id}`, { data: { gap: 20 } })).ok()).toBe(true);
	await page.getByRole('toolbar', { name: 'Dashboard header' }).hover();
	await page.keyboard.press('Control+z');
	await expect(page.getByText(/Couldn.t undo “Rename Dashboard”/).first()).toBeVisible();
	const now = await mine();
	expect([now.name, now.gap]).toEqual(['Mine', 20]);
});

test('Ctrl+S asks before replacing a workflow saved elsewhere meanwhile (QA-41)', async ({ page, request }) => {
	await openLayout(page);
	const header = page.getByRole('toolbar', { name: 'Node Editor header' });
	const id = ((await (await request.get('/api/workflows')).json()) as { id: string }[])[0].id;
	const save = async () => {
		await page.getByRole('application').first().hover();
		await page.keyboard.press('Control+s');
	};
	const rename = async (name: string) => {
		await header.getByRole('textbox', { name: 'Workflow name' }).fill(name);
		await header.getByRole('textbox', { name: 'Workflow name' }).press('Enter');
	};
	// Unsaved changes here, then another tab saves it.
	await rename('Mine');
	const other = await (await request.get(`/api/workflows/${id}`)).json();
	expect((await request.put(`/api/workflows/${id}`, { data: { ...other, name: 'Theirs' } })).ok()).toBe(true);
	await expect(page.getByText(/changed elsewhere while you have unsaved changes/).first()).toBeVisible();
	await save();
	const ask = page.getByRole('dialog', { name: /changed elsewhere/ });
	await expect(ask).toBeVisible();
	// Reload shows theirs and drops the unsaved name.
	await ask.getByRole('button', { name: 'Reload' }).click();
	await expect(header.getByRole('textbox', { name: 'Workflow name' })).toHaveValue('Theirs');
	expect((await (await request.get(`/api/workflows/${id}`)).json()).name).toBe('Theirs');

	// Again, and this time Overwrite keeps this tab's.
	await rename('Mine');
	const again = await (await request.get(`/api/workflows/${id}`)).json();
	await request.put(`/api/workflows/${id}`, { data: { ...again, name: 'Theirs again' } });
	await save();
	await ask.getByRole('button', { name: 'Overwrite' }).click();
	await expect.poll(async () => (await (await request.get(`/api/workflows/${id}`)).json()).name).toBe('Mine');
});

test('task notes are saved as they are typed, before the field is left (QA-38)', async ({ page, request }) => {
	await request.post('/api/tasks', { data: { title: 'Plan the trip' } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	await page.getByRole('treeitem').filter({ hasText: 'Plan the trip' }).click();
	const notes = page.getByRole('complementary', { name: 'Task' }).getByRole('textbox', { name: 'Notes' });
	await notes.click();
	await notes.pressSequentially('Book the trains');
	// Still in the field: nothing has blurred it, and the notes are saved all the same.
	await expect(notes).toBeFocused();
	// The header doesn't say Saved while they wait (no longer than the pause), and does once sent.
	const header = page.getByRole('toolbar', { name: 'Tasks header' });
	await expect(header.locator('.ah-saved').first()).not.toHaveText(/^Saved/);
	const saved = async () => {
		const { lists } = (await (await request.get('/api/tasks')).json()) as { lists: { tasks: { title: string; notes: string }[] }[] };
		return lists.flatMap((l) => l.tasks).find((tk) => tk.title === 'Plan the trip')?.notes;
	};
	await expect.poll(saved, { timeout: 5000 }).toBe('Book the trains');
	await expect(header.locator('.ah-saved').first()).toContainText('Saved');
});

test('a dialog with new recovery codes under way stays open on Esc, and shows them (QA-39)', async ({ page }) => {
	// The engine's answer is held back, and made up: the real one would use up the codes.
	await page.route('**/api/account/recovery-codes', async (route) => {
		await new Promise((r) => setTimeout(r, 1500));
		await route.fulfill({ json: { recovery_codes: ['AAAAA-BBBBB', 'CCCCC-DDDDD'] } });
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: 'Account', exact: true }).click();
	await page.getByRole('tab', { name: 'Password & Codes' }).click();
	await page.getByRole('button', { name: /New Recovery Codes/ }).click();
	const dialog = page.getByRole('dialog', { name: 'New Recovery Codes' });
	await dialog.getByLabel('Password', { exact: true }).fill('whatever');
	await dialog.getByRole('button', { name: 'Use a recovery code' }).click();
	await dialog.getByRole('textbox', { name: 'Recovery code' }).fill('AAAAA-AAAAA');
	await dialog.getByRole('button', { name: 'New Recovery Codes' }).click();
	await page.keyboard.press('Escape');
	await expect(dialog).toBeVisible();
	await expect(dialog.getByText('AAAAA-BBBBB')).toBeVisible();
});

test('Esc in a picker closes its list and not the dialog around it (QA-133)', async ({ page }) => {
	await openLayout(page);
	await tabs(page).getByRole('tab', { name: 'Layout', exact: true }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Icon…' }).click();
	const dialog = page.getByRole('dialog', { name: 'Icon for “Layout”' });
	await dialog.getByRole('combobox', { name: 'Colour' }).click();
	await expect(page.getByRole('option', { name: 'Accent' })).toBeVisible();
	await page.keyboard.press('Escape');
	await expect(page.getByRole('option', { name: 'Accent' })).toHaveCount(0);
	await expect(dialog).toBeVisible();
	// The next Esc is the dialog's own.
	await page.keyboard.press('Escape');
	await expect(dialog).toHaveCount(0);
});
