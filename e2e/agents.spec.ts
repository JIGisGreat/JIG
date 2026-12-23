/* The Agents editor (docs/editors/agents.md): its pickers open and change the agent, and its sidebar says what the model costs to run, on a Mac in Apple's one pool. */

import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, openLayout, test } from './fixtures.ts';
import { gguf } from './model-files.ts';
import type { Page } from '@playwright/test';

async function openAssistant(page: Page): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Agents', exact: true }).click();
	// A new install files it in AI › Agents (docs/library/assets.md#folders).
	const tree = page.getByRole('tree', { name: 'Agents' });
	await tree.getByRole('treeitem', { name: /^AI\b/ }).click();
	await tree.getByRole('treeitem', { name: /^Agents\b/ }).click();
	await tree.getByRole('treeitem', { name: /^Assistant/ }).click();
}

interface Agent {
	id: string;
	name: string;
	icon: string | null;
	icon_colour?: string | null;
	values: Record<string, unknown>;
	prompt: string | null;
	prompt_variables: Record<string, unknown>;
	tool_approval: string;
	background_blur: number;
}

/** The default install's one agent, as the engine has it. */
async function assistant(page: Page): Promise<Agent> {
	const res = await page.request.get('/api/agents');
	const { agents } = (await res.json()) as { agents: Agent[] };
	return agents.find((a) => a.name === 'Assistant')!;
}

test('adds a node as a tool (8636)', async ({ page }) => {
	await openAssistant(page);
	await page.getByRole('button', { name: 'Add Node' }).click();
	await page.getByRole('menuitem', { name: 'Text', exact: true }).hover();
	await page.getByRole('menuitem', { name: /^Format String/ }).click();
	await expect(async () => {
		const tools = (await assistant(page)).values.agent_tools as { kind: string; ref: string }[];
		expect(tools.some((t) => t.kind === 'node' && t.ref === 'text.format')).toBe(true);
	}).toPass();
});

test('chooses an icon, from the grid or by name (98ed)', async ({ page }) => {
	await openAssistant(page);
	for (const [query, icon] of [['rocket', 'lucide:rocket'], ['mdi:home', 'mdi:home']]) {
		await page.getByRole('button', { name: 'Icon', exact: true }).click();
		await page.getByRole('searchbox', { name: 'Search icons' }).fill(query);
		await page.getByRole('option', { name: icon.split(':')[1].replace('-', ' ') }).first().click();
		await page.getByRole('button', { name: 'Done' }).click();
		await expect(async () => expect((await assistant(page)).icon).toBe(icon)).toPass();
	}
	// The dialog stays in the window, and its foot takes the icon away (a798).
	await page.getByRole('button', { name: 'Icon', exact: true }).click();
	const box = (await page.getByRole('dialog', { name: 'Icon for “Assistant”' }).boundingBox())!;
	expect(box.x + box.width).toBeLessThanOrEqual(page.viewportSize()!.width);
	await page.getByRole('button', { name: 'No Icon' }).click();
	await page.getByRole('button', { name: 'Done' }).click();
	await expect(async () => expect((await assistant(page)).icon ?? null).toBe(null)).toPass();
});

test('keeps the cursor where it is typing in the system prompt (138f)', async ({ page }) => {
	await openAssistant(page);
	const prompt = page.getByRole('textbox', { name: 'System Prompt' });
	await prompt.click();
	await page.keyboard.press('Control+Home');
	await page.keyboard.type('A');
	// Saved once typing settles; the field must keep the cursor through it.
	await expect(async () => expect(String((await assistant(page)).values.agent_system)).toMatch(/^A/)).toPass();
	await page.keyboard.type('B');
	await expect(prompt).toHaveValue(/^AB/);
});

test("a page-wide form puts labels above fields and a section's description under its header (8de5 d4c9 ae2f)", async ({ page }) => {
	await openAssistant(page);
	const box = async (l: ReturnType<Page['getByText']>) => (await l.boundingBox())!;
	const label = await box(page.locator('.ab').getByText('Name', { exact: true }));
	const field = await box(page.getByRole('textbox', { name: 'Name', exact: true }));
	expect(label.y + label.height).toBeLessThanOrEqual(field.y);
	expect(label.x).toBeCloseTo(field.x, 0);

	const description = await box(page.getByText('Your own notes on it', { exact: false }));
	const add = await box(page.getByRole('button', { name: 'Add Note' }));
	expect(description.y).toBeLessThan(add.y);

	// The Skills editor's too.
	await page.request.post('/api/skills', { data: { name: 'Summarize', description: '', instructions: '' } });
	await page.locator('[data-area] button[aria-label="Editor type: Agents"]').click();
	await page.getByRole('menuitem', { name: 'Skills', exact: true }).click();
	await page.getByRole('tree', { name: 'Skills' }).getByRole('treeitem', { name: /^Summarize/ }).click();
	const skill = await box(page.locator('.sk-body').getByText('Name', { exact: true }));
	expect(skill.y + skill.height).toBeLessThanOrEqual((await box(page.getByRole('textbox', { name: 'Name', exact: true }))).y);
});

test("a prompt asset as the system prompt, the tools' approval, and notes (5927 a996 Q10)", async ({ page }) => {
	await page.request.post('/api/prompts', {
		data: { name: 'Brief', template: 'Answer in {words} words.', variables: [{ name: 'words', type: 'int', default: 20 }] }
	});
	await openAssistant(page);
	const written = String((await assistant(page)).values.agent_system);

	// The prompt is shown as it's sent, with its variables' defaults, and not edited here.
	await page.getByRole('combobox', { name: 'System Prompt' }).click();
	await page.getByRole('option', { name: /^Brief/ }).click();
	const sent = page.getByRole('textbox', { name: 'The prompt as it’s sent' });
	await expect(sent).toHaveValue('Answer in 20 words.');
	await expect(sent).not.toBeEditable();
	// Typing into it says where it's changed.
	await sent.press('a');
	await expect(page.locator('.field-msg-helper.is-nudged')).toContainText('Change the text in the Prompts editor');
	await expect(async () => expect((await assistant(page)).prompt).toMatch(/^prompt:/)).toPass();
	// Written Here brings its own text back.
	await page.getByRole('combobox', { name: 'System Prompt' }).click();
	await page.getByRole('option', { name: /^Written Here/ }).click();
	await expect(page.getByRole('textbox', { name: 'System Prompt' })).toHaveValue(written);
	await expect(async () => expect((await assistant(page)).prompt).toBeNull()).toPass();

	await page.getByRole('combobox', { name: 'Approval', exact: true }).click();
	await page.getByRole('option', { name: /^Never Ask/ }).click();
	await expect(async () => expect((await assistant(page)).tool_approval).toBe('never')).toPass();

	await page.getByRole('button', { name: 'Add Note' }).click();
	await expect(page.getByRole('textbox', { name: 'Note name' })).toHaveValue('Note');
});

test("a dropdown's long descriptions wrap inside their options, not over the next (d971)", async ({ page }) => {
	const long = 'Takes raw seeds of feature ideas and turns them into polished vision statements that say how new features will work and feel. '.repeat(2);
	for (const name of ['Idea Clean Up', 'Proofreader', 'Summarize', 'Feedback Clean Up', 'Translator', 'Critic', 'Planner'])
		await page.request.post('/api/prompts', { data: { name, template: 'x', description: long } });
	await openAssistant(page);
	await page.getByRole('combobox', { name: 'System Prompt' }).click();
	const options = page.getByRole('option');
	await expect(options).toHaveCount(8);
	// Each option is as tall as what it holds, so the one under it starts below its text.
	for (const option of await options.all()) {
		const { scroll, client } = await option.evaluate((el) => ({ scroll: el.scrollHeight, client: el.clientHeight }));
		expect(scroll).toBeLessThanOrEqual(client);
	}
});

test("the chat background's Dim and Blur are the agent's (3ced)", async ({ page, request }) => {
	// A 1×1 PNG in the scratch engine's files folder, as its chat background.
	const { paths } = await (await request.get('/api/health')).json();
	mkdirSync(paths.files, { recursive: true });
	writeFileSync(join(paths.files, 'sky.png'), Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64'));
	await request.put(`/api/agents/${(await assistant(page)).id}/pictures/background`, { data: { path: 'sky.png' } });
	await openAssistant(page);
	// The editor shows it behind itself, as its chats do, so the pair is seen as it's set.
	const area = page.locator('[data-area]').filter({ has: page.getByRole('toolbar', { name: 'Agents header' }) });
	await expect(area.locator('.bd-picture')).toHaveAttribute('style', /\/api\/agents\//);
	const body = page.locator('.ab');
	await body.getByRole('slider', { name: 'Blur (px)' }).focus();
	await page.keyboard.press('Enter');
	await body.getByRole('textbox', { name: 'Blur (px)' }).fill('12');
	await page.keyboard.press('Enter');
	await expect.poll(async () => (await assistant(page)).background_blur).toBe(12);
	await expect(area.locator('.bd-picture')).toHaveAttribute('style', /blur\(12px\)/);
});

test("dragging the chat background's Dim saves it once it settles, one request (B20)", async ({ page, request }) => {
	// Playwright's mouse under a pointer lock moves nonsensically (editors.spec.ts): scrub without one.
	await page.addInitScript(() => {
		Element.prototype.requestPointerLock = () => Promise.reject(new Error('not in tests'));
	});
	const { paths } = await (await request.get('/api/health')).json();
	mkdirSync(paths.files, { recursive: true });
	writeFileSync(join(paths.files, 'sky.png'), Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64'));
	const agent = await assistant(page);
	await request.put(`/api/agents/${agent.id}/pictures/background`, { data: { path: 'sky.png' } });
	await openAssistant(page);
	const patches: string[] = [];
	page.on('request', (r) => {
		if (r.method() === 'PATCH' && new URL(r.url()).pathname === `/api/agents/${agent.id}`) patches.push(r.postData() ?? '');
	});
	const field = page.locator('.ab').getByRole('slider', { name: 'Dim (%)' });
	await expect(field).toHaveAttribute('aria-valuenow', '50');
	// The editor's taller than its area: dragged where it's shown, not under the area below.
	await field.evaluate((el) => el.scrollIntoView({ block: 'center' }));
	const box = (await field.boundingBox())!;
	await page.mouse.move(box.x + 10, box.y + box.height / 2);
	await page.mouse.down();
	for (let i = 1; i <= 12; i++) await page.mouse.move(box.x + 10 + i * 6, box.y + box.height / 2);
	await page.mouse.up();
	// The field follows the drag at once; the agent gets the value it ended on, once.
	const shown = Number(await field.getAttribute('aria-valuenow'));
	expect(shown).toBeGreaterThan(50);
	await expect.poll(async () => (await assistant(page)).background_dim).toBe(shown);
	await page.waitForTimeout(700);
	expect(patches).toHaveLength(1);
});

test("a prompt's variables are set for the agent, under the menu, the rest its defaults (found after E4b)", async ({ page }) => {
	await page.request.post('/api/prompts', {
		data: {
			name: 'Brief',
			template: 'Answer in {words} words as {who}.',
			variables: [{ name: 'words', type: 'int', default: 20 }, { name: 'who', default: 'a friend' }]
		}
	});
	await openAssistant(page);
	await page.getByRole('combobox', { name: 'System Prompt' }).click();
	await page.getByRole('option', { name: /^Brief/ }).click();
	const sent = page.getByRole('textbox', { name: 'The prompt as it’s sent' });
	await expect(sent).toHaveValue('Answer in 20 words as a friend.');

	// Filled with the defaults; one set is kept, and shown in the prompt as it's sent.
	const who = page.locator('.ab').getByRole('textbox', { name: 'who' });
	await expect(who).toHaveValue('a friend');
	// Two fill the row between them, as the tuning fields under them do (found after E4c).
	const words = page.locator('.ab').getByRole('slider', { name: 'words' });
	const [w, h, row] = [(await words.boundingBox())!, (await who.boundingBox())!, (await sent.boundingBox())!];
	expect(h.x + h.width - w.x).toBeGreaterThan(row.width * 0.9);
	await who.fill('a pirate');
	await who.press('Enter');
	await expect(sent).toHaveValue('Answer in 20 words as a pirate.');
	await expect.poll(async () => (await assistant(page)).prompt_variables).toEqual({ who: 'a pirate' });

	// Undo takes it back to the prompt's default.
	await page.getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: /^Undo Change Prompt Variable/ }).click();
	await expect.poll(async () => (await assistant(page)).prompt_variables).toEqual({});
	await expect(sent).toHaveValue('Answer in 20 words as a friend.');
});

test('an agent’s icon takes a colour, shown on its avatar (E45)', async ({ page }) => {
	await openAssistant(page);
	await page.getByRole('button', { name: 'Icon', exact: true }).click();
	const dialog = page.getByRole('dialog', { name: 'Icon for “Assistant”' });
	await dialog.getByRole('searchbox', { name: 'Search icons' }).fill('rocket');
	await dialog.getByRole('option', { name: 'rocket', exact: true }).click();
	await dialog.getByRole('combobox', { name: 'Colour' }).click();
	await page.getByRole('option', { name: 'Accent' }).click();
	await dialog.getByRole('button', { name: 'Done' }).click();
	await expect.poll(async () => {
		const a = await assistant(page);
		return [a.icon, a.icon_colour];
	}).toEqual(['lucide:rocket', 'accent']);
	// Its row's avatar shows it in that colour (it has no picture).
	const row = page.getByRole('tree', { name: 'Agents' }).getByRole('treeitem', { name: /^Assistant/ });
	const accent = await page.evaluate(() => {
		const probe = document.createElement('span');
		probe.style.color = 'var(--colour-accent)';
		document.body.appendChild(probe);
		const out = getComputedStyle(probe).color;
		probe.remove();
		return out;
	});
	await expect.poll(() => row.locator('.avatar svg').first().evaluate((el) => getComputedStyle(el).color)).toBe(accent);
	// One undo step puts both back.
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await assistant(page)).icon_colour ?? null).toBeNull();
});

test("the sidebar says where the agent's model came from, and the notes on it (F2bt)", async ({ page }) => {
	expect((await page.request.put('/api/store/upload?name=tiny-Q4_K_M.gguf', { data: gguf('1B') })).ok()).toBe(true);
	expect((await page.request.put('/api/store/notes', { data: { name: 'tiny-Q4_K_M', notes: 'Quick, for testing.' } })).ok()).toBe(true);
	const { id } = await assistant(page);
	expect((await page.request.patch(`/api/agents/${id}`, { data: { values: { agent_model: 'jig:tiny-Q4_K_M' } } })).ok()).toBe(true);
	// Delete Everything keeps JIG's models, so it goes as the test ends.
	try {
		await openAssistant(page);
		const sidebar = page.getByRole('complementary', { name: 'What it costs to run' });
		await expect(sidebar).toContainText('tiny-Q4_K_M');
		await expect(sidebar.getByText('Uploaded as tiny-Q4_K_M.gguf')).toBeVisible();
		await expect(sidebar.getByText(/^on \w/)).toBeVisible();
		await expect(sidebar.getByText('Quick, for testing.', { exact: true })).toBeVisible();
	} finally {
		await page.request.delete('/api/store/models/tiny-Q4_K_M');
	}
});

test('on a Mac, the sidebar counts the model in Apple’s one pool, none of it spilling', async ({ page }) => {
	const gb = 1 << 30;
	const info = {
		model: 'tiny', value: 'jig:tiny', connection: 'JIG', kind: 'jig', size: 4 * gb, family: 'llama', parameters: '7B',
		quantization: 'Q4_K_M', format: 'gguf', capabilities: ['completion', 'tools'], context_length: 8192,
		kv_per_token: 131072, kv_fixed: null, kv_type: 'f16', gpu_size: 3 * gb, origin: null, notes: '', local: true,
		gpus: [{ name: 'Apple M4', vendor: 'apple', unified: true, total: 16 * gb, used: 6 * gb, free: 10 * gb }],
		memory: { total: 24 * gb, available: 10 * gb }, other_models: 0,
		loaded: { size: 4 * gb, vram: 3 * gb, ram: gb, context: 8192, until: null }
	};
	const fit = { budget: 4 * gb, context: 8192, whole: true, weights_fit: true, on_cpu: false, limit: 'gpu' };
	await page.route('**/api/models/info?*', (route) => route.fulfill({ json: { ...info, fit: { ...fit, alone: fit, limited: false } } }));
	const { id } = await assistant(page);
	expect((await page.request.patch(`/api/agents/${id}`, { data: { values: { agent_model: 'jig:tiny' } } })).ok()).toBe(true);
	await openAssistant(page);
	const sidebar = page.getByRole('complementary', { name: 'What it costs to run' });
	// Loaded, it's in the one memory, all four GB of it counted on the bar, and none past its end.
	await expect(sidebar.getByText('In memory', { exact: true })).toBeVisible();
	await expect(sidebar.getByText('In VRAM')).toHaveCount(0);
	await expect(sidebar.getByText('Part of it runs on the CPU', { exact: false })).toHaveCount(0);
	const bar = sidebar.getByRole('img', { name: /This Model/ });
	await expect(bar).toHaveAttribute('aria-label', /This Model: 4(\.0)? GB/);
	await expect(bar).not.toHaveAttribute('aria-label', /In System Memory/);
	await expect(sidebar.getByText('Apple’s GPU has no memory of its own', { exact: false })).toBeVisible();
});
