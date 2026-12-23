/* Saving (docs/editors/window/saving-and-undo.md#saving): documents save by hand (Ctrl+S, which the
   browser never gets) or by Auto Save; record editors save as they change, and say so. */

import type { APIRequestContext, Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

/** Show another editor in the Layout workspace's node editor area. */
async function showEditor(page: Page, editor: string): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: editor, exact: true }).click();
	await expect(page.getByRole('toolbar', { name: `${editor} header` })).toBeVisible();
}

async function promptName(request: APIRequestContext): Promise<string> {
	const assets = (await (await request.get('/api/assets')).json()).assets as { type: string; name: string }[];
	return assets.find((a) => a.type === 'prompt')?.name ?? '';
}

async function renamePrompt(page: Page, name: string): Promise<void> {
	const field = page.getByRole('textbox', { name: 'Name', exact: true }).first();
	await expect(field).toHaveValue('Greeting');
	await field.fill(name);
	await field.press('Tab');
}

test('a prompt saves by hand, with Ctrl+S over its editor (55e5)', async ({ page, request }) => {
	await request.post('/api/prompts', { data: { name: 'Greeting', template: 'Hello {name}' } });
	await showEditor(page, 'Prompts');
	await renamePrompt(page, 'Welcome');

	// Unsaved: the engine still has it as it was, and the tab says so.
	await expect(page.getByRole('tab', { name: /Layout/ }).locator('.tb-dirty')).toBeVisible();
	expect(await promptName(request)).toBe('Greeting');

	// Ctrl+S while typing in a field still saves, as in Blender.
	await page.getByRole('textbox', { name: 'Name', exact: true }).first().focus();
	await page.keyboard.press('Control+s');
	await expect.poll(() => promptName(request)).toBe('Welcome');
	await expect(page.getByRole('tab', { name: /Layout/ }).locator('.tb-dirty')).toHaveCount(0);
});

test('a record editor says it saves by itself (55e5)', async ({ page }) => {
	await showEditor(page, 'Tasks');
	const header = page.getByRole('toolbar', { name: 'Tasks header' });
	await expect(header.getByRole('status')).toHaveText('Saved');
	await header.hover();
	await page.keyboard.press('Control+s');
	await expect(page.getByText('Changes to tasks are saved as you make them', { exact: false }).first()).toBeVisible();
});

test('a widget saves by hand, and its canvas shows it unsaved (55e5)', async ({ page, request }) => {
	const made = await (await request.post('/api/layouts', { data: { name: 'Adder' } })).json();
	await showEditor(page, 'Layout Editor');
	await page.getByRole('button', { name: 'Adder', exact: true }).click();
	const name = page.getByRole('textbox', { name: 'Layout name' });
	await name.fill('Summer');
	await name.press('Enter');
	await expect(page.getByRole('tab', { name: /Layout/ }).locator('.tb-dirty')).toBeVisible();
	expect((await (await request.get(`/api/layouts/${made.id}`)).json()).name).toBe('Adder');

	await page.getByRole('toolbar', { name: 'Layout Editor header' }).getByRole('button', { name: 'Save', exact: true }).click();
	await expect.poll(async () => (await (await request.get(`/api/layouts/${made.id}`)).json()).name).toBe('Summer');
});

test('Auto Save saves documents on its timer (55e5)', async ({ page, request }) => {
	await page.clock.install();
	await request.post('/api/prompts', { data: { name: 'Greeting', template: 'Hello {name}' } });
	await showEditor(page, 'Prompts');

	await page.getByRole('button', { name: 'Edit', exact: true }).first().click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	await page.getByRole('tab', { name: 'Save & Load' }).click();
	await page.getByText('Auto Save', { exact: true }).last().click();
	await page.keyboard.press('Escape');

	await renamePrompt(page, 'Welcome');
	expect(await promptName(request)).toBe('Greeting');
	await page.clock.fastForward('02:05');
	await expect.poll(() => promptName(request)).toBe('Welcome');
});

test('Auto Save warns once of a workflow changed elsewhere, not at every try (QA-41)', async ({ page, request }) => {
	await page.clock.install();
	await openLayout(page);
	await page.getByRole('button', { name: 'Edit', exact: true }).first().click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	await page.getByRole('tab', { name: 'Save & Load' }).click();
	await page.getByText('Auto Save', { exact: true }).last().click();
	await page.keyboard.press('Escape');

	const header = page.getByRole('toolbar', { name: 'Node Editor header' });
	await header.getByRole('textbox', { name: 'Workflow name' }).fill('Mine');
	await header.getByRole('textbox', { name: 'Workflow name' }).press('Enter');
	const id = ((await (await request.get('/api/workflows')).json()) as { id: string }[])[0].id;
	const elsewhere = async (name: string) => {
		const doc = await (await request.get(`/api/workflows/${id}`)).json();
		expect((await request.put(`/api/workflows/${id}`, { data: { ...doc, name } })).ok()).toBe(true);
	};
	// Its toast: Info below keeps the message too.
	const warning = page.getByRole('status').filter({ hasText: /was changed elsewhere, so it wasn.t saved/ });
	await elsewhere('Theirs');
	await page.clock.fastForward('02:05');
	await expect(warning.first()).toBeVisible();
	// The next try finds the same version: nothing new is said (the first warning has gone by).
	const tried = page.waitForResponse((r) => r.url().includes(`/api/workflows/${id}`) && r.request().method() === 'PUT');
	await page.clock.fastForward('02:05');
	expect((await tried).status()).toBe(409);
	await page.waitForTimeout(500);
	// Counted once: a toast shown would go by itself in a few seconds.
	expect(await warning.count()).toBe(0);
	// Another saved there since: said again.
	await elsewhere('Theirs again');
	await page.clock.fastForward('02:05');
	await expect(warning.first()).toBeVisible();
});
