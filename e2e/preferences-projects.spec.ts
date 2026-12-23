/* Preferences' Settings For (docs/library/projects.md#settings): a project's own variables edited
   over Preferences', and a project deleted while chosen falling back to All Projects. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

async function preferences(page: Page, category: string): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: category, exact: true }).click();
}

test("Settings For edits a project's variables over Preferences', and Use Preferences' clears one (F8c)", async ({ page, request }) => {
	const project = await (await request.post('/api/projects', { data: { name: 'Pond' } })).json();
	await request.put('/api/environment/F8C_GREETING', { data: { value: 'hello' } });
	await preferences(page, 'Environment');
	await page.getByRole('combobox', { name: 'Settings For' }).click();
	await page.getByRole('option', { name: 'Pond' }).click();
	await expect(page.getByText("The project sets none of its own: its runs use Preferences'. Show All lists them.")).toBeVisible();

	await page.getByRole('textbox', { name: 'Name', exact: true }).fill('F8C_GREETING');
	await page.getByRole('textbox', { name: 'Value', exact: true }).fill('ahoy');
	await page.getByRole('button', { name: 'Add', exact: true }).click();
	await expect(page.getByText('F8C_GREETING', { exact: true })).toBeVisible();
	const value = async (q: string) => {
		const all = (await (await request.get(`/api/environment${q}`)).json()).variables as { name: string; value: string }[];
		return all.find((v) => v.name === 'F8C_GREETING')?.value;
	};
	await expect.poll(() => value(`?project=${project.key}`)).toBe('ahoy');
	expect(await value('')).toBe('hello');

	await page.getByRole('button', { name: "Use Preferences' F8C_GREETING" }).click();
	await expect.poll(() => value(`?project=${project.key}`)).toBe('hello');

	// Another page is Preferences' own again.
	await page.getByRole('tab', { name: 'Themes', exact: true }).click();
	await page.getByRole('tab', { name: 'AI', exact: true }).click();
	await expect(page.getByRole('combobox', { name: 'Settings For' })).toContainText('All Projects');
});

test('a project deleted while Settings For points at it falls back to All Projects without a 404 (QA-119)', async ({ page, request }) => {
	const project = await (await request.post('/api/projects', { data: { name: 'Gone Soon' } })).json();
	await preferences(page, 'Environment');
	await page.getByRole('combobox', { name: 'Settings For' }).click();
	await page.getByRole('option', { name: 'Gone Soon' }).click();
	await expect(page.getByRole('combobox', { name: 'Settings For' })).toContainText('Gone Soon');

	const missing: string[] = [];
	page.on('response', (r) => {
		if (r.status() === 404 && r.url().includes('project=')) missing.push(r.url());
	});
	expect((await request.delete(`/api/projects/${project.id}`)).ok()).toBe(true);
	await expect(page.getByRole('combobox', { name: 'Settings For' })).toContainText('All Projects');
	// Preferences' own settings are shown, with no error.
	await expect(page.getByText('Add', { exact: true }).first()).toBeVisible();
	await page.waitForTimeout(500);
	expect(missing).toEqual([]);
});
