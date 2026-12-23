/* Preferences › AI › Agents › Web Search (docs/nodes/web.md#search-providers): with no provider
   set up a search says how to set one up, DuckDuckGo's page is labelled for what it is, and
   Tavily's key goes to its variable, a secret, and leaves the field (H140). */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

async function preferences(page: Page, category: string, tab: string): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: category, exact: true }).click();
	await page.getByRole('tablist', { name: `${category} tabs` }).getByRole('tab', { name: tab, exact: true }).click();
}

test("Web Search's provider: none set up says how, and Tavily's key is kept as a secret (H140)", async ({ page, request }) => {
	const variable = async (name: string) =>
		((await (await request.get('/api/environment')).json()).variables as { name: string; value: string | null; secret: boolean }[]).find((v) => v.name === name);
	try {
		await preferences(page, 'AI', 'Agents');
		const provider = page.getByRole('combobox', { name: 'Search Provider', exact: true });
		await expect(provider).toContainText('Automatic');
		// Nothing set up: no search, and a message saying where to set one up.
		await page.getByRole('button', { name: 'Test Search' }).click();
		await expect(page.getByRole('status').filter({ hasText: 'No search provider' })).toContainText('No search provider is set up: choose one in Preferences › AI › Agents › Web Search');

		// DuckDuckGo's page says plainly what it is.
		await provider.click();
		await expect(page.getByRole('option', { name: /DuckDuckGo's Results Page \(not an official API, may break\)/ })).toBeVisible();
		await page.getByRole('option', { name: /^Tavily/ }).click();
		await expect.poll(async () => (await variable('JIG_SEARCH_PROVIDER'))?.value).toBe('tavily');
		await expect(page.getByRole('textbox', { name: 'SearXNG Server' })).toBeHidden();

		const key = page.getByLabel('Tavily API Key');
		await key.fill('tvly-e2e');
		await key.press('Enter');
		await expect.poll(async () => (await variable('JIG_TAVILY_API_KEY'))?.secret).toBe(true);
		await expect(key).toHaveValue('');
		await expect(key).toHaveAttribute('placeholder', 'Set: type to replace it');

		// Clear Key removes it, and the field says it's not set.
		await page.getByRole('button', { name: 'Clear Key' }).click();
		await expect(key).toHaveAttribute('placeholder', 'Not set');
		await expect(page.getByRole('button', { name: 'Clear Key' })).toBeHidden();
		await expect.poll(async () => (await variable('JIG_TAVILY_API_KEY'))?.value ?? null).toBeNull();
	} finally {
		for (const name of ['JIG_SEARCH_PROVIDER', 'JIG_TAVILY_API_KEY']) await request.post(`/api/environment/${name}/reset`);
	}
});
