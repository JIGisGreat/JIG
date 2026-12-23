/* Preferences' layout (docs/editors/preferences/layout.md#layout): sections are panels that stay
   closed, lists are tables, Delete Everything asks for the authenticator's code, the engine
   checking it, a search finds panels on every page, Environment lists JIG's own variables first,
   AI's connections are cards that open on their settings, JIG's own runtime offers the build for
   this machine and shows what's installed in one line, System › About shows the machine's state
   while in view (E119), a default model is picked from every connection's, an image model from
   JIG's files. Settings For is in preferences-projects.spec.ts. */

import { rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import type { Page } from '@playwright/test';
import { addNode, expect, menu, openLayout, test } from './fixtures.ts';

async function preferences(page: Page, category: string, tab?: string): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: category, exact: true }).click();
	if (tab) await page.getByRole('tablist', { name: `${category} tabs` }).getByRole('tab', { name: tab, exact: true }).click();
}

test('a section closes, stays closed after a reload, and its header button leaves it open (070d)', async ({ page, request }) => {
	await preferences(page, 'Themes');
	// The Maximized Area section's Outline.
	const outline = page.getByRole('checkbox', { name: 'Outline' });
	await expect(outline).toBeVisible();
	await page.getByText('Maximized Area', { exact: true }).click();
	await expect(outline).toBeHidden();

	// Reset All is in Theme's header; clicking it doesn't close Theme.
	await page.getByRole('combobox', { name: 'Light or Dark', exact: true }).click();
	await page.getByRole('option', { name: /^Dark/ }).click();
	await page.getByRole('button', { name: 'Reset All' }).click();
	await expect(page.getByRole('combobox', { name: 'Light or Dark', exact: true })).toBeVisible();

	// Kept with the area, so it's closed after a reload.
	await expect
		.poll(async () => JSON.stringify(await (await request.get('/api/layout')).json()))
		.toContain('"themes/maximized-area"');
	await page.reload();
	await expect(page.getByText('Maximized Area', { exact: true })).toBeVisible();
	await expect(outline).toBeHidden();
	await page.getByText('Maximized Area', { exact: true }).click();
	await expect(outline).toBeVisible();
});

test('Defaults and the Keymap are tables (070d)', async ({ page }) => {
	await preferences(page, 'Defaults');
	const workflows = page.getByRole('table').filter({ has: page.getByRole('columnheader', { name: 'Workflows' }) });
	await expect(workflows.getByRole('row', { name: /Text Basics\s+Unchanged/ })).toBeVisible();
	await page.getByRole('tab', { name: 'Keymap', exact: true }).click();
	const window = page.getByRole('table').first();
	await expect(window.getByRole('columnheader', { name: 'Shortcut' })).toBeVisible();
	await expect(window.getByRole('row', { name: /Ctrl\+Z\s+Undo/ })).toBeVisible();
});

test('Delete Everything has switches, and asks for the authenticator’s code, which the engine checks (ffae, E105)', async ({ page }) => {
	await preferences(page, 'Defaults', 'Start Over');
	await page.getByRole('button', { name: 'Delete Everything…' }).click();
	const dialog = page.getByRole('dialog', { name: 'Delete everything?' });
	await dialog.locator('label', { has: page.getByRole('checkbox', { name: 'Empty the files folder' }) }).click();
	await expect(dialog.getByRole('checkbox', { name: 'Reset environment variables' })).not.toBeChecked();
	// Signed in with an authenticator: its code, not the words typed.
	await expect(dialog.getByRole('textbox', { name: /to confirm/ })).toHaveCount(0);
	const code = dialog.getByRole('group', { name: 'Code from the authenticator' });
	const told = (await dialog.getByText('To confirm, enter the code from your authenticator app.').boundingBox())!;
	expect((await code.boundingBox())!.y).toBeGreaterThan(told.y);
	const confirm = dialog.getByRole('button', { name: 'Delete Everything' });
	await expect(confirm).toBeDisabled();
	await code.getByRole('textbox').first().click();
	await page.keyboard.type('000000');
	await expect(confirm).toBeEnabled();
	// A wrong one is refused, and the dialog opens again as it was, the code empty.
	await confirm.click();
	await expect(page.getByText(/That code isn't right/).first()).toBeVisible();
	await expect(dialog.getByRole('checkbox', { name: 'Empty the files folder' })).toBeChecked();
	await expect(dialog.getByRole('button', { name: 'Delete Everything' })).toBeDisabled();
	await dialog.getByRole('button', { name: 'Cancel' }).click();
	await expect(dialog).toBeHidden();
});

test('a search shows what matches on every page, under a heading each, and fades the pages with nothing (c866, 070d, E82b)', async ({ page }) => {
	await preferences(page, 'Interface');
	const search = page.getByRole('searchbox', { name: 'Search Preferences' });
	await search.fill('blur');
	await expect(page.getByText('All Editors\' Toolbar & Sidebar')).toBeVisible();
	await expect(page.getByText('Open Editors', { exact: true })).toBeHidden();
	await expect(page.getByRole('tab', { name: 'System', exact: true })).toHaveClass(/is-dim/);
	await expect(page.getByRole('tab', { name: 'Themes', exact: true })).not.toHaveClass(/is-dim/);
	// Themes' match shows beside Interface's, under its heading, saying where it lives.
	await expect(page.getByRole('button', { name: 'Themes', exact: true })).toBeVisible();
	await expect(page.getByRole('button', { name: 'Themes › Background' }).first()).toBeVisible();
	// The page shown doesn't change while searching.
	await expect(page.getByRole('tab', { name: 'Interface', exact: true })).toHaveAttribute('aria-selected', 'true');

	await search.fill('nothing could match this zqxj');
	await expect(page.getByText('Nothing matches “nothing could match this zqxj”.')).toBeVisible();
	await search.blur();
	await page.mouse.move(600, 300);
	await page.keyboard.press('Alt+f');
	await expect(search).toHaveValue('');
	await expect(page.getByRole('tablist', { name: 'Interface tabs' })).toBeVisible();
	// From inside the field too, which keeps every other key (E86).
	await search.fill('blur');
	await expect(page.getByRole('button', { name: 'Themes', exact: true })).toBeVisible();
	await page.keyboard.press('Alt+f');
	await expect(search).toHaveValue('');
	await expect(search).toBeFocused();
	await expect(page.getByRole('button', { name: 'Themes', exact: true })).toHaveCount(0);
});

test('the Resolution Scale sizes the window, and the node editor keeps its spacing (51e8)', async ({ page }) => {
	await openLayout(page);
	const places = () =>
		page.evaluate(() =>
			Object.fromEntries(
				[...document.querySelectorAll<HTMLElement>('.svelte-flow__node')].map((n) => {
					const [, x, y] = /translate\((-?[\d.]+)px, (-?[\d.]+)px\)/.exec(n.style.transform) ?? [];
					return [n.dataset.id, [Number(x), Number(y)]];
				})
			)
		);
	const before = await places();

	await menu(page, 'Edit', /^Preferences/);
	const prefs = page.getByRole('dialog');
	await prefs.getByRole('tab', { name: 'Interface', exact: true }).click();
	await prefs.getByText('1.00', { exact: true }).dblclick();
	await page.keyboard.press('Control+a');
	await page.keyboard.type('1.5');
	await page.keyboard.press('Enter');
	await page.keyboard.press('Escape');
	await expect(prefs).toBeHidden();
	await expect.poll(() => page.evaluate(() => getComputedStyle(document.documentElement).fontSize)).toBe('24px');
	// Places on the canvas grow with the nodes; the document doesn't change.
	const after = await places();
	for (const [id, [x, y]] of Object.entries(before)) {
		expect(after[id][0]).toBeCloseTo(x * 1.5, 0);
		expect(after[id][1]).toBeCloseTo(y * 1.5, 0);
	}
	await expect(page.getByRole('img', { name: 'Unsaved changes' })).toHaveCount(0);
});

test('Environment lists JIG\'s own variables, all on a switch, and says which wait for a restart (0c49, 5cf4)', async ({ page, request }) => {
	await request.put('/api/environment/E7C_OWN', { data: { value: 'x' } });
	await request.put('/api/environment/JIG_LOG_KEEP', { data: { value: '3' } });
	await preferences(page, 'Environment');
	await expect(page.getByText('E7C_OWN', { exact: true })).toBeVisible();
	await expect(page.getByText('PATH', { exact: true })).toBeHidden();
	await expect(page.getByText(/^JIG_LOG_KEEP takes effect when the engine restarts\. JIG can't restart it yet/)).toBeVisible();

	await page.getByText(/^Show All/).click();
	// Every variable the engine has is past 150, so drawn a page at a time as it's scrolled (E115).
	await expect(async () => {
		await page.mouse.wheel(0, 2000);
		await expect(page.getByText('PATH', { exact: true })).toBeAttached({ timeout: 200 });
	}).toPass();
	await page.getByText('PATH', { exact: true }).scrollIntoViewIfNeeded();
	await expect(page.getByText('PATH', { exact: true })).toBeVisible();

	// Removed, it's what the engine started with again: nothing waits.
	await page.getByRole('button', { name: 'Remove JIG_LOG_KEEP' }).click();
	await expect(page.getByText(/takes effect when the engine restarts/)).toBeHidden();
});

test('Desktop Notifications asks the browser, and is kept with the layout (ccfd)', async ({ page, context, request }) => {
	await context.grantPermissions(['notifications']);
	await preferences(page, 'Interface', 'Window');
	const on = page.getByRole('checkbox', { name: 'Desktop Notifications' });
	await expect(on).not.toBeChecked();
	await page.getByText('Desktop Notifications', { exact: true }).click();
	await expect(on).toBeChecked();
	await expect.poll(async () => (await (await request.get('/api/layout')).json()).interface?.system_notifications).toBe(true);
});

test("AI's connections are cards that open on their settings, one added opening on what it needs (fe26, d0dc)", async ({ page, request }) => {
	await preferences(page, 'AI', 'Model Providers');
	const card = (name: string) => page.getByRole('group', { name, exact: true });
	await expect(card('Ollama').getByRole('button', { name: /^Ollama\s+http/ })).toHaveAttribute('aria-expanded', 'false');

	await page.getByRole('button', { name: 'Add Connection' }).click();
	await page.getByRole('menuitem', { name: 'Ollama' }).click();
	const added = page.getByRole('group').filter({ has: page.locator('#cn-ollama-2-address') });
	await expect(page.locator('#cn-ollama-2-address')).toBeFocused();
	const name = added.getByRole('textbox', { name: 'Name', exact: true });
	await expect(name).toHaveValue('Ollama');
	await name.fill('Lab');
	await name.press('Enter');
	await expect(card('Lab').getByRole('button', { name: /^Lab\s+Ollama\s+http/ })).toBeVisible();
	const saved = (await (await request.get('/api/connections')).json()).connections;
	expect(saved.map((c: { id: string; name: string }) => [c.id, c.name])).toEqual([['jig', 'JIG'], ['ollama', 'Ollama'], ['ollama-2', 'Lab']]);

	// The suite's OLLAMA_HOST goes nowhere.
	await card('Lab').getByRole('button', { name: 'Test Connection' }).click();
	await expect(card('Lab').getByRole('status').filter({ hasText: /^Can't reach Lab at/ })).toBeVisible();
	await expect(card('Lab').getByText('Failed')).toBeVisible();

	await card('Lab').getByRole('button', { name: 'Remove Lab' }).click();
	await expect(card('Lab')).toHaveCount(0);

	// Another kind comes with its own address and key's variable, opens on its key, and is
	// tested only once that's set.
	await page.getByRole('button', { name: 'Add Connection' }).click();
	await page.getByRole('menuitem', { name: 'Anthropic' }).click();
	const anthropic = card('Anthropic');
	await expect(anthropic.getByRole('button', { name: /^Anthropic\s+https:\/\/api\.anthropic\.com\s+No key/ })).toBeVisible();
	await expect(page.locator('#cn-anthropic-key')).toBeFocused();
	await expect(anthropic.getByRole('textbox', { name: 'Key Variable' })).toHaveValue('ANTHROPIC_API_KEY');
	await expect(anthropic.getByText(/^Set its key to finish setting it up/)).toBeVisible();
	await anthropic.getByRole('button', { name: 'Test Connection' }).click();
	await expect(anthropic.getByRole('status').filter({ hasText: "Its key's variable, ANTHROPIC_API_KEY, isn't set." })).toBeVisible();
});

test("JIG's own connection is always first, and Runtimes offers the build for this machine (921c)", async ({ page }) => {
	await preferences(page, 'AI', 'Model Providers');
	const jig = page.getByRole('group', { name: 'JIG', exact: true });
	await jig.getByRole('button', { name: /^JIG\s+This machine/ }).click();
	await expect(jig.getByRole('button', { name: /^Remove/ })).toHaveCount(0);
	await jig.getByRole('button', { name: 'Test Connection' }).click();
	await expect(jig.getByRole('status').filter({ hasText: /^No runtime is installed: install llama\.cpp/ })).toBeVisible();
	await page.getByRole('button', { name: 'Add Connection' }).click();
	await expect(page.getByRole('menuitem', { name: 'JIG' })).toHaveCount(0);
	await page.keyboard.press('Escape');

	await page.getByRole('tab', { name: 'System', exact: true }).click(); // Runtimes are System's (E82a).
	await page.getByRole('tablist', { name: 'System tabs' }).getByRole('tab', { name: 'Runtimes', exact: true }).click();
	// The suite's machine has no GPU it can read: the CPU build, saying why, for each runtime.
	for (const name of ['llama.cpp', 'PyTorch']) {
		const runtime = page.getByRole('group', { name, exact: true });
		await expect(runtime.getByRole('combobox', { name: /^Build: CPU/ })).toBeVisible();
		await expect(runtime.getByText(/^No NVIDIA GPU found/)).toBeVisible();
		await expect(runtime.getByRole('button', { name: 'Install', exact: true })).toBeVisible();
	}
	await expect(page.getByRole('group', { name: 'PyTorch', exact: true })).toContainText('Makes pictures with image models');
	// Chromium, which draws layouts, has one build; the suite's engine uses Playwright's (F28a).
	const chromium = page.getByRole('group', { name: 'Chromium', exact: true });
	await expect(chromium).toContainText('Draws layouts to PDFs and pictures');
	await expect(chromium.getByRole('combobox', { name: /^Build: Headless Shell/ })).toBeVisible();
	await expect(chromium.getByText(/^JIG_CHROMIUM names /)).toBeVisible();
});

test("a default model is set from its picker, which lists each connection's models or why it can't (0e41)", async ({ page, request }) => {
	await request.post('/api/connections', { data: { kind: 'google' } });
	await preferences(page, 'AI', 'Default Models');
	const chat = page.getByRole('combobox', { name: 'Chat', exact: true });
	await expect(chat).toHaveAttribute('placeholder', 'None');
	await page.getByRole('button', { name: 'Show all Chat options' }).click();
	const list = page.getByRole('listbox', { name: 'Chat' });
	await expect(list.getByText('Ollama', { exact: true })).toBeVisible();
	await expect(list.getByText(/^Can't reach Ollama at/)).toBeVisible();
	await expect(list.getByText("Its key's variable, GEMINI_API_KEY, isn't set (Preferences › AI)")).toBeVisible();

	await chat.fill('ollama:tiny');
	await expect
		.poll(async () => (await (await request.get('/api/models/defaults')).json()).defaults.chat)
		.toBe('ollama:tiny');
});

test('the default vision model is set from its picker, and kept (F2bt)', async ({ page, request }) => {
	await preferences(page, 'AI', 'Default Models');
	const vision = page.getByRole('combobox', { name: 'Vision', exact: true });
	await expect(vision).toHaveAttribute('placeholder', 'None');
	await vision.fill('ollama:llava');
	const saved = async () => (await (await request.get('/api/models/defaults')).json()).defaults.vision;
	await expect.poll(saved).toBe('ollama:llava');
	await page.reload();
	await page.getByRole('tab', { name: 'AI', exact: true }).click();
	await expect(page.getByRole('combobox', { name: 'Vision', exact: true })).toHaveValue('ollama:llava');
});

test('the default image model is a file, a diffusion model asking for its text encoder and VAE too (E105)', async ({ page, request }) => {
	// Files with only a name: listed by their folders. Delete Everything keeps models, so they go as the test ends.
	const { paths } = await (await request.get('/api/health')).json();
	const files = ['diffusion_models/z.safetensors', 'checkpoints/sd.safetensors', 'text_encoders/qwen.safetensors', 'vae/ae.safetensors'].map((f) => join(paths.data, 'models', f));
	for (const f of files) writeFileSync(f, Buffer.alloc(16));
	try {
		await preferences(page, 'AI', 'Default Models');
		const pick = async (name: string, option: string) => {
			await page.getByRole('combobox', { name, exact: true }).click();
			await page.getByRole('option', { name: option }).click();
		};
		const saved = async () => (await (await request.get('/api/models/defaults')).json()) as { defaults: Record<string, string>; needs: string[] };
		await expect(page.getByRole('combobox', { name: 'Text Encoder', exact: true })).toHaveCount(0);
		await pick('Image', 'z.safetensors');
		await expect.poll(async () => (await saved()).needs).toEqual(['text_encoder', 'vae']);
		await pick('Text Encoder', 'qwen.safetensors');
		await pick('VAE', 'ae.safetensors');
		await expect.poll(async () => (await saved()).defaults).toMatchObject({ image: 'jig:diffusion_models/z.safetensors', text_encoder: 'qwen.safetensors', vae: 'ae.safetensors' });
		if (process.env.JIG_SHOTS) await page.locator('[data-pref$="/default-models"]').screenshot({ path: `${process.env.JIG_SHOTS}/default-models.png` });
		// A checkpoint has its own.
		await pick('Image', 'sd.safetensors');
		await expect(page.getByRole('combobox', { name: 'VAE', exact: true })).toHaveCount(0);
	} finally {
		for (const f of files) rmSync(f, { force: true });
	}
});
test('an image loader’s empty File says the default it loads, as a model field does (E105)', async ({ page, request }) => {
	const { paths } = await (await request.get('/api/health')).json();
	const files = ['diffusion_models/z.safetensors', 'checkpoints/sd.safetensors', 'vae/ae.safetensors'].map((f) => join(paths.data, 'models', f));
	for (const f of files) writeFileSync(f, Buffer.alloc(16));
	const put = (kind: string, model: string) => request.put(`/api/models/defaults/${kind}`, { data: { model } });
	try {
		await put('image', 'jig:diffusion_models/z.safetensors');
		await put('vae', 'ae.safetensors');
		await openLayout(page);
		await addNode(page, 'Load Diffusion Model');
		await addNode(page, 'Load VAE');
		const file = (node: string) => page.locator('.svelte-flow__node').filter({ hasText: node }).getByRole('combobox', { name: 'File' });
		await expect(file('Load Diffusion Model')).toHaveAttribute('placeholder', 'Default (z.safetensors)');
		await expect(file('Load VAE')).toHaveAttribute('placeholder', 'Default (ae.safetensors)');
		// A checkpoint as the default is Load Checkpoint's, so Load Diffusion Model's empty File loads nothing.
		await put('image', 'jig:checkpoints/sd.safetensors');
		await expect(file('Load Diffusion Model')).toHaveAttribute('placeholder', 'No default: the default image model is a checkpoint');
	} finally {
		await put('image', '');
		await put('vae', '');
		for (const f of files) rmSync(f, { force: true });
	}
});

test('Context When Not Set is saved as its variable, 0 for the most that fits (F3e)', async ({ page, request }) => {
	await preferences(page, 'AI');
	const label = 'Context When Not Set (tokens)';
	await page.getByRole('slider', { name: label }).focus();
	await page.keyboard.press('Enter');
	await page.getByRole('textbox', { name: label }).fill('16384');
	await page.keyboard.press('Enter');
	await expect.poll(async () => {
		const all = (await (await request.get('/api/environment')).json()).variables as { name: string; value: string }[];
		return all.find((v) => v.name === 'JIG_DEFAULT_CONTEXT')?.value;
	}).toBe('16384');
});

test("System › About shows the machine's state, read only while it's in view (E119)", async ({ page }) => {
	let asked = 0;
	page.on('request', (r) => { if (r.url().includes('/api/system/state')) asked++; });
	// A GPU the suite's machine may not have, put into the engine's own answer.
	await page.route('**/api/system/state', async (route) => {
		const real = await (await route.fetch()).json();
		const gpu = { name: 'Test GPU', vendor: 'nvidia', total: 8 * 2 ** 30, used: 2 * 2 ** 30, free: 6 * 2 ** 30, use: 42, temperature: 55, temperature_limit: 90, driver: '580.1' };
		await route.fulfill({ json: { ...real, gpus: [gpu], no_gpu: null } });
	});
	await preferences(page, 'System');
	const machine = page.locator('[data-pref="system/machine"]');
	for (const heading of ['Storage', 'CPU', 'Memory', 'GPU']) await expect(machine.getByText(heading, { exact: true }).first()).toBeVisible();
	await expect(machine.getByText(/^Data, Files, Cache(,)? and Models$/)).toBeVisible(); // one volume in the scratch folder
	await expect(machine.getByText(/free of/).first()).toBeVisible();
	await expect(machine.getByText('Test GPU')).toBeVisible();
	// Each bar is named with its value, so none is told apart by colour alone.
	await expect(machine.getByRole('meter', { name: /^Use: 42\s?%$/ })).toBeVisible();
	await expect(machine.getByRole('meter', { name: /^Memory: 2\.0 GB of 8\.0 GB$/ })).toBeVisible();
	await expect(machine.getByRole('meter', { name: /^Temperature: 55\s?°C, slows at 90\s?°C$/ })).toBeVisible();
	await expect(machine.getByText('llama.cpp: not installed')).toBeVisible();
	// It's read again every two seconds while shown…
	await expect.poll(() => asked, { timeout: 6000 }).toBeGreaterThanOrEqual(3);
	// …and not at all on another tab.
	await page.getByRole('tablist', { name: 'System tabs' }).getByRole('tab', { name: 'Runs', exact: true }).click();
	await page.waitForTimeout(500);
	const was = asked;
	await page.waitForTimeout(4500);
	expect(asked).toBe(was);
});

test('Resolution Scale says a value past its range, Backspace puts back its default, and Reset All asks (QA-123, Q-28c)', async ({ page }) => {
	await preferences(page, 'Interface');
	const scale = page.getByRole('slider', { name: 'Resolution Scale' });
	const root = () => page.evaluate(() => getComputedStyle(document.documentElement).fontSize);
	const type = async (v: string) => {
		await page.getByText('1.00', { exact: true }).dblclick();
		await page.keyboard.press('Control+a');
		await page.keyboard.type(v);
		await page.keyboard.press('Enter');
	};
	await type('9');
	await expect(scale).toContainText('4.00');
	await expect(scale).toHaveAttribute('data-tooltip', /9 is outside its range \(0\.25 to 4\), so it’s 4\.00/);
	await expect.poll(root).toBe('64px');
	await scale.hover();
	await page.keyboard.press('Backspace');
	await expect(scale).toContainText('1.00');
	await expect.poll(root).toBe('16px');
	await type('1.5'); // Reset All asks first
	await expect.poll(root).toBe('24px');
	await page.getByRole('button', { name: 'Reset All…' }).click();
	await page.getByRole('dialog', { name: 'Reset every Interface setting?' }).getByRole('button', { name: 'Reset All', exact: true }).click();
	await expect.poll(root).toBe('16px');
	await page.getByRole('tab', { name: 'Themes', exact: true }).click(); // and Themes' too
	const outline = page.getByRole('checkbox', { name: 'Outline', exact: true });
	const was = await outline.isChecked();
	await page.getByText('Outline', { exact: true }).click();
	const themes = page.getByRole('dialog', { name: 'Reset every Themes setting?' });
	await page.getByRole('button', { name: 'Reset All…' }).click();
	await themes.getByRole('button', { name: 'Cancel' }).click();
	await expect(outline).toBeChecked({ checked: !was });
	await page.getByRole('button', { name: 'Reset All…' }).click();
	await themes.getByRole('button', { name: 'Reset All', exact: true }).click();
	await expect(outline).toBeChecked({ checked: was });
});
