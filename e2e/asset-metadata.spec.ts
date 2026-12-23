/* Asset metadata (docs/library/assets.md#defaults): Preferences' Author, Licence and Copyright for
   new assets, and Copyright for every kind. */

import type { Page } from '@playwright/test';
import { expect, openLayout, overCanvas, test } from './fixtures.ts';

async function preferences(page: Page): Promise<void> {
	await page.getByRole('button', { name: 'Edit', exact: true }).first().click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	await page.getByRole('tab', { name: 'Save & Load' }).click();
	await page.getByRole('tab', { name: 'Assets', exact: true }).click();
}

async function type(page: Page, label: string, value: string): Promise<void> {
	const field = page.getByRole('textbox', { name: label, exact: true });
	await field.fill(value);
	await field.press('Enter');
}

test('Mark as Asset in the node editor starts with the defaults from Preferences (b5dd)', async ({ page, request }) => {
	await openLayout(page);
	await preferences(page);
	await type(page, 'Author', 'Ada');
	await type(page, 'Licence', 'MIT');
	const variable = async (name: string) =>
		((await (await request.get('/api/environment')).json()).variables as { name: string; value: string | null }[]).find((v) => v.name === name)?.value;
	await expect.poll(() => variable('JIG_ASSET_LICENCE')).toBe('MIT');
	expect(await variable('JIG_ASSET_AUTHOR')).toBe('Ada');
	await page.keyboard.press('Escape');

	// The workflow on the canvas, marked in its open document.
	await overCanvas(page);
	await page.keyboard.press('n');
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' }).first();
	await sidebar.getByRole('tab', { name: 'Workflow' }).click();
	const clear = sidebar.getByRole('button', { name: 'Clear Asset' });
	if (await clear.isVisible()) await clear.click();
	await sidebar.getByRole('button', { name: 'Mark as Asset' }).click();
	await expect(sidebar.getByRole('textbox', { name: 'Author', exact: true })).toHaveValue('Ada');
	await expect(sidebar.getByRole('textbox', { name: 'Licence', exact: true })).toHaveValue('MIT');
	await expect(sidebar.getByRole('textbox', { name: 'Copyright', exact: true })).toHaveValue('');
});

test("a prompt's sidebar has Copyright, and a new prompt gets the defaults (97d3 b5dd)", async ({ page, request }) => {
	await request.put('/api/environment/JIG_ASSET_COPYRIGHT', { data: { value: '© 2026 Ada' } });
	const made = await (await request.post('/api/prompts', { data: { name: 'Greeting', template: 'Hello {name}' } })).json();
	expect(made.copyright).toBe('© 2026 Ada');

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Prompts', exact: true }).click();
	const sidebar = page.getByRole('complementary', { name: 'Prompt', exact: true });
	if (!(await sidebar.isVisible())) {
		await page.getByRole('toolbar', { name: 'Prompts header' }).hover();
		await page.keyboard.press('n');
	}
	const field = sidebar.getByRole('textbox', { name: 'Copyright', exact: true });
	await expect(field).toHaveValue('© 2026 Ada');

	// Changed there, it's saved with the prompt.
	await field.fill('© 2026 Bo');
	await field.press('Tab');
	await field.focus();
	await page.keyboard.press('Control+s');
	const id = made.key.replace(/^prompt:/, '');
	await expect.poll(async () => (await (await request.get(`/api/prompts/${id}`)).json()).copyright).toBe('© 2026 Bo');
});
