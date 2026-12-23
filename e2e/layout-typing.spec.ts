/* Typing in a Layout Editor sidebar field settles after a pause: Save and a switch of layout
   take what's typed at once, and never put it on another layout
   (docs/editors/layout-editor/interface-and-bindings.md#bindings). */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

async function made(page: Page, name: string): Promise<string> {
	const res = await page.request.post('/api/layouts', {
		data: { type: 'widget', name, parameters: [{ id: 'title', name: 'Title', type: 'string', default: '' }], components: [{ id: 'txt', type: 'text' }] }
	});
	expect(res.ok(), await res.text()).toBe(true);
	return ((await res.json()) as { key: string }).key;
}

async function defaultOf(page: Page, key: string) {
	const w = (await (await page.request.get(`/api/layouts/${encodeURIComponent(key)}`)).json()) as { parameters: { default: unknown }[] };
	return w.parameters[0].default;
}

test('what is typed in a sidebar field is saved and kept with its own layout, with no pause', async ({ page }) => {
	const a = await made(page, 'Alpha');
	const b = await made(page, 'Beta');
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Layout Editor header' });
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	const tab = page.locator('.wp');
	const open = async (name: string) => {
		await page.getByRole('button', { name: 'Browse layouts' }).click();
		await page.getByRole('menuitem', { name: new RegExp(`^${name}`) }).click();
	};
	const field = () => tab.getByRole('textbox', { name: 'Default', exact: true });
	const reveal = async () => {
		await sidebar.getByRole('tab', { name: 'Layout', exact: true }).click();
		await tab.getByText('Title (String)', { exact: true }).waitFor();
		if (!(await field().isVisible())) await tab.getByText('Title (String)', { exact: true }).click();
		await field().waitFor();
	};
	const typeDefault = async (words: string) => {
		await reveal();
		await field().fill(words);
	};

	// Typed, then Save at once.
	await open('Alpha');
	await typeDefault('first words');
	await header.getByRole('button', { name: 'Save', exact: true }).click();
	await expect.poll(() => defaultOf(page, a)).toBe('first words');

	// Typed, then another layout at once: the editor draws it, and each keeps its own.
	await typeDefault('second words');
	await open('Beta');
	await expect(page.locator('[data-wc="txt"]')).toBeVisible();
	await typeDefault('beta words');
	await open('Alpha');
	await expect(page.locator('[data-wc="txt"]')).toBeVisible();
	await reveal();
	await expect(field()).toHaveValue('second words');
	await header.getByRole('button', { name: 'Save', exact: true }).click();
	await expect.poll(() => defaultOf(page, a)).toBe('second words');
	await open('Beta');
	await header.getByRole('button', { name: 'Save', exact: true }).click();
	await expect.poll(() => defaultOf(page, b)).toBe('beta words');
	expect(await defaultOf(page, a)).toBe('second words');
});
