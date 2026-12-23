/* With no default chat model, a new chat offers the first model that can use tools as one (else one
   whose details say nothing of tools, as an online service's), and none while one is set; and the
   Agents editor warns of a model that can't (docs/editors/chat/chat-editor.md#no-model-yet,
   docs/editors/agents.md#body). The engine's models are made up here: the suite's engine has
   none. */

import { expect, openLayout, test } from './fixtures.ts';
import type { Page } from '@playwright/test';

const MODELS = [
	{ name: 'tiny', value: 'ollama:tiny', kinds: ['chat'], detail: '' },
	{ name: 'llama3.2', value: 'ollama:llama3.2', kinds: ['chat'], detail: '' }
];

/** What each made-up model's details say it can do: an online service's say nothing. */
const CAN: Record<string, string[] | null> = { tiny: ['completion'], 'llama3.2': ['completion', 'tools'], 'gpt-5': null };

/** The engine's chat models and their details, made up, with `defaults` as the defaults, given
    `slow` ms late. Returns the defaults set, and the models whose details were asked for. */
async function models(page: Page, defaults: Record<string, string>, { list = MODELS, slow = 0 } = {}): Promise<{ set: string[]; asked: string[] }> {
	const set: string[] = [];
	const asked: string[] = [];
	await page.route((url) => url.pathname === '/api/models' && url.searchParams.get('kind') === 'chat', (route) =>
		route.fulfill({ json: { connections: [{ connection: 'ollama', name: 'Ollama', kind: 'ollama', label: 'Ollama', models: list }], defaults } })
	);
	await page.route((url) => url.pathname === '/api/models/defaults', async (route) => {
		if (slow) await new Promise((done) => setTimeout(done, slow));
		await route.fulfill({ json: { defaults, needs: [], uses: defaults, files: {} } });
	});
	await page.route((url) => url.pathname === '/api/models/info', (route) => {
		const model = new URL(route.request().url()).searchParams.get('model') ?? '';
		const name = model.replace(/^ollama:/, '');
		asked.push(model);
		return route.fulfill({ json: { model: name, capabilities: CAN[name] ?? null } });
	});
	await page.route((url) => url.pathname === '/api/models/defaults/chat', async (route) => {
		const model = (route.request().postDataJSON() as { model: string }).model;
		set.push(model);
		return route.fulfill({ json: { defaults: { chat: model }, needs: [] } });
	});
	return { set, asked };
}

async function workspaceOf(page: Page, editor: string): Promise<void> {
	await page.getByRole('button', { name: 'Add workspace' }).click();
	await page.getByRole('menu', { name: 'Add Workspace' }).getByRole('menuitem', { name: editor, exact: true }).click();
}

test('a new chat with no model offers the first that can use tools as the default chat model', async ({ page }) => {
	const { set } = await models(page, {});
	await openLayout(page);
	await workspaceOf(page, 'Chat');
	await expect(page.getByText(/Assistant has no model yet/)).toBeVisible();
	// tiny can't use tools, so llama3.2 is offered.
	await expect(page.getByText('Use llama3.2 as the default chat model?')).toBeVisible();
	await page.getByRole('button', { name: 'Use llama3.2' }).click();
	await expect.poll(() => set).toEqual(['ollama:llama3.2']);
	await expect(page.getByText(/Assistant has no model yet/)).toHaveCount(0);
});

test('the Agents editor warns when the model an agent uses can’t use tools', async ({ page }) => {
	await models(page, { chat: 'ollama:tiny' });
	await openLayout(page);
	await workspaceOf(page, 'Agents');
	await expect(page.getByRole('toolbar', { name: 'Agents header' }).getByRole('textbox', { name: 'Agent name' })).toHaveValue('Assistant');
	await expect(page.getByText('tiny can’t use tools: this agent can only talk. Choose a model that can, such as qwen3 or llama3.1.')).toBeVisible();
});

test('with only models whose details say nothing of tools, as an online service’s, the first is offered', async ({ page }) => {
	const list = [MODELS[0], { name: 'gpt-5', value: 'ollama:gpt-5', kinds: ['chat'], detail: '' }];
	await models(page, {}, { list });
	await openLayout(page);
	await workspaceOf(page, 'Chat');
	await expect(page.getByText('Use gpt-5 as the default chat model?')).toBeVisible();
});

test('with a default chat model, no offer shows, even before the defaults are read, and no model is asked about', async ({ page }) => {
	const { asked } = await models(page, { chat: 'ollama:llama3.2' }, { slow: 1500 });
	await openLayout(page);
	await workspaceOf(page, 'Chat');
	await expect(page.getByText(/Hi! I'm your assistant/)).toBeVisible();
	await expect(page.getByText(/Assistant has no model yet/)).toHaveCount(0);
	await page.waitForTimeout(2000);
	await expect(page.getByText(/Assistant has no model yet/)).toHaveCount(0);
	await expect(page.getByText(/as the default chat model\?/)).toHaveCount(0);
	expect(asked.filter((m) => m !== 'ollama:llama3.2')).toEqual([]);
});
