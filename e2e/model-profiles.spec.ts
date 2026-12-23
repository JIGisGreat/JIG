/* Model profiles (docs/ai/models/nodes.md#model-profiles): made and edited in Preferences › AI ›
   Model Profiles, its options the Chat node's own; the Profile menu on a Chat node offering those
   for its model; and an agent's picked in the Agents editor. A few hundred profiles at once, as a
   long list. */

import type { APIRequestContext, Page } from '@playwright/test';
import { addNode, expect, openLayout, test } from './fixtures.ts';

interface Profile { id: string; name: string; models: string[]; options: Record<string, unknown> }

async function listed(request: APIRequestContext): Promise<Profile[]> {
	return (await (await request.get('/api/models/profiles')).json()).profiles;
}

async function openProfiles(page: Page) {
	await page.goto('/');
	await page.getByRole('button', { name: 'Edit', exact: true }).first().click();
	await page.getByRole('menuitem', { name: 'Preferences…' }).click();
	const prefs = page.getByRole('dialog', { name: 'Preferences' });
	await prefs.getByRole('tab', { name: 'AI', exact: true }).click();
	await prefs.getByRole('tab', { name: 'Model Profiles', exact: true }).click();
	return prefs;
}

test('a profile is made, named, given a model and options, and deleted (E108)', async ({ page, request }) => {
	const prefs = await openProfiles(page);
	await expect(prefs.getByText('No model profiles yet. New makes one.')).toBeVisible();
	await prefs.getByRole('button', { name: 'New', exact: true }).click();
	await expect.poll(async () => (await listed(request)).length).toBe(1);

	const name = prefs.getByRole('textbox', { name: 'Name' });
	await name.fill('Qwen Thinking');
	await name.press('Enter');
	await expect.poll(async () => (await listed(request))[0]?.name).toBe('Qwen Thinking');
	await expect(prefs.getByRole('combobox', { name: 'Profile' })).toHaveText(/Qwen Thinking/);

	await prefs.getByRole('button', { name: 'Add Model' }).click();
	const model = prefs.getByRole('combobox', { name: 'Model' });
	await model.fill('jig:qwen3');
	await model.press('Enter');
	await expect.poll(async () => (await listed(request))[0]?.models).toEqual(['jig:qwen3']);

	// Add Option offers the Chat node's options, each drawn with its widget.
	await prefs.getByRole('button', { name: 'Add Option' }).click();
	await page.getByRole('menuitem', { name: 'Top K', exact: true }).click();
	await expect.poll(async () => (await listed(request))[0]?.options).toEqual({ top_k: 40 });
	// A number field is edited by clicking it, as Blender's are.
	await prefs.getByRole('slider', { name: 'Top K' }).click();
	await page.keyboard.type('20');
	await page.keyboard.press('Enter');
	await expect.poll(async () => (await listed(request))[0]?.options).toEqual({ top_k: 20 });
	await prefs.getByRole('button', { name: 'Add Option' }).click();
	await expect(page.getByRole('menuitem', { name: 'Top K', exact: true })).toHaveCount(0);
	await page.getByRole('menuitem', { name: 'Temperature', exact: true }).click();
	await expect.poll(async () => (await listed(request))[0]?.options).toEqual({ top_k: 20, temperature: 0.8 });

	await prefs.getByRole('button', { name: 'Delete Profile' }).click();
	await expect.poll(async () => (await listed(request)).length).toBe(0);
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await listed(request)).map((p) => p.id)).toEqual(['new-profile']);
});

test('the Profile menu offers a model’s profiles, among hundreds (E108)', async ({ page, request }) => {
	for (let i = 0; i < 300; i++) {
		await request.post('/api/models/profiles', { data: { name: `Gemma ${String(i).padStart(3, '0')}`, models: ['jig:gemma3'] } });
	}
	await request.post('/api/models/profiles', { data: { name: 'Qwen Coding', models: ['jig:qwen3'], options: { temperature: 0.3 } } });

	// Preferences' menu of them opens and picks one at once.
	const prefs = await openProfiles(page);
	await prefs.getByRole('combobox', { name: 'Profile' }).click();
	const started = Date.now();
	await page.getByRole('searchbox').last().fill('Gemma 250');
	await page.getByRole('option', { name: 'Gemma 250' }).click();
	expect(Date.now() - started).toBeLessThan(3000);
	await expect(prefs.getByRole('textbox', { name: 'Name' })).toHaveValue('Gemma 250');
	await page.keyboard.press('Escape');

	// On a Chat node: only the profiles for its Model.
	await openLayout(page);
	await addNode(page, 'Chat');
	const chat = page.locator('.svelte-flow__node').filter({ hasText: 'System Prompt' }).first();
	const model = chat.getByRole('combobox', { name: /^Model/ });
	await model.fill('jig:qwen3');
	await model.press('Enter');
	await chat.getByRole('button', { name: 'Show all Profile options' }).click();
	await expect(page.getByRole('option', { name: 'Qwen Coding' })).toBeVisible();
	await expect(page.getByRole('option', { name: /^Gemma/ })).toHaveCount(0);
	await page.getByRole('option', { name: 'Qwen Coding' }).click();
	await expect(chat.getByRole('combobox', { name: /^Profile/ })).toHaveValue('Qwen Coding');
});

test('an agent’s profile is picked in the Agents editor (E108)', async ({ page, request }) => {
	await request.post('/api/models/profiles', { data: { name: 'Qwen Coding', models: ['jig:qwen3'], options: { temperature: 0.3 } } });
	await request.post('/api/models/profiles', { data: { name: 'Gemma Writing', models: ['jig:gemma3'] } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Agents', exact: true }).click();
	const tree = page.getByRole('tree', { name: 'Agents' });
	await tree.getByRole('treeitem', { name: /^AI\b/ }).click();
	await tree.getByRole('treeitem', { name: /^Agents\b/ }).click();
	await tree.getByRole('treeitem', { name: /^Assistant/ }).click();

	const model = page.getByRole('combobox', { name: 'Model', exact: true });
	await model.fill('jig:qwen3');
	await model.press('Enter');
	await page.getByRole('combobox', { name: 'Profile' }).click();
	await expect(page.getByRole('option', { name: 'Gemma Writing' })).toHaveCount(0);
	await page.getByRole('option', { name: 'Qwen Coding' }).click();
	await expect.poll(async () => {
		const agents = (await (await request.get('/api/agents')).json()).agents as { name: string; values: Record<string, unknown> }[];
		return agents.find((a) => a.name === 'Assistant')?.values.agent_profile;
	}).toBe('qwen-coding');
	// Its Temperature is the profile's until the agent sets its own.
	await expect(page.getByRole('slider', { name: 'Temperature' })).toHaveAttribute('aria-valuenow', '0.3');
});
