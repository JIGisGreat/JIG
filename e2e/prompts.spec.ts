/* Prompts (docs/ai/prompts.md): known by ids, shown by name. */

import { addNode, expect, openLayout, test } from './fixtures.ts';

test('makes as many New Prompts as asked for, named as in Blender (ec83)', async ({ page, request }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Prompts', exact: true }).click();
	const add = page.getByRole('button', { name: 'New prompt', exact: true });
	for (let i = 1; i <= 3; i++) {
		await add.click();
		await expect
			.poll(async () => (await (await request.get('/api/assets')).json()).assets.filter((a: { type: string }) => a.type === 'prompt').length)
			.toBe(i);
	}
	const names = async () => (await (await request.get('/api/assets')).json()).assets.filter((a: { type: string }) => a.type === 'prompt').map((a: { name: string }) => a.name).sort();
	expect(await names()).toEqual(['New Prompt', 'New Prompt.001', 'New Prompt.002']);

	// Renamed to a name that's taken, it's saved as the next free one, and the field shows it.
	await page.getByText('New Prompt.002', { exact: true }).first().click();
	const field = page.getByRole('textbox', { name: 'Name', exact: true }).first();
	await field.fill('New Prompt');
	await field.press('Tab');
	await field.focus();
	await page.keyboard.press('Control+s');
	await expect(field).toHaveValue('New Prompt.002');
	expect(await names()).toEqual(['New Prompt', 'New Prompt.001', 'New Prompt.002']);
});

test("a node's prompt field shows the prompt's name, not its key (ec83)", async ({ page, request }) => {
	const made = await (await request.post('/api/prompts', { data: { name: 'Greeting', template: 'Hello {name}' } })).json();
	await openLayout(page);
	await addNode(page, 'Fill Prompt');
	const field = page.locator('.svelte-flow__node').filter({ hasText: 'Fill Prompt' }).getByRole('combobox', { name: 'Prompt' });

	// Picked from the list.
	await field.click();
	await page.getByRole('button', { name: 'Show all Prompt options' }).click();
	await page.getByRole('option', { name: 'Greeting' }).click();
	await expect(field).toHaveValue('Greeting');
	await expect(field).toHaveAttribute('data-tooltip', made.key);

	// Typed by name: leaving the field picks the one with that name.
	await field.fill('');
	await field.press('Tab');
	await field.fill('greeting');
	await field.press('Tab');
	await expect(field).toHaveValue('Greeting');
	await expect(field).toHaveAttribute('data-tooltip', made.key);
});

test('Try shows the filled-in prompt as Markdown, or as text with Render Markdown off (27ef)', async ({ page, request }) => {
	await request.post('/api/prompts', { data: { name: 'Review', template: '# Review {topic}\n\n- **spelling**' } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Prompts', exact: true }).click();
	await page.getByText('Review', { exact: true }).first().click();
	// With no value, the variable is filled in empty.
	await expect(page.getByRole('heading', { name: 'Review', exact: true })).toBeVisible();
	await expect(page.locator('.pr-result strong')).toHaveText('spelling');
	await page.getByRole('toolbar', { name: 'Prompts header' }).getByRole('button', { name: 'View', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Render Markdown' }).click();
	await expect(page.locator('.pr-result')).toContainText('# Review');
	await expect(page.locator('.pr-result strong')).toHaveCount(0);
});

test('a template being edited shows its problem above it, and the sidebar its size, before saving (QA-127)', async ({ page, request }) => {
	await request.post('/api/prompts', { data: { name: 'Example', template: 'Reply as JSON.' } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Prompts', exact: true }).click();
	await page.getByText('Example', { exact: true }).first().click();
	const template = page.getByRole('textbox', { name: 'Template' });
	await template.click();
	await page.keyboard.press('End');
	await page.keyboard.type(' Like {"a": 1}');
	const problem = page.locator('.pr-problem').first();
	await expect(problem).toContainText('isn’t a variable');
	await problem.getByRole('button', { name: 'Escape Braces' }).click();
	await expect(page.locator('.pr-body .pr-problem')).toHaveCount(0);
	const sidebar = page.getByRole('complementary', { name: 'Prompt', exact: true });
	await expect(sidebar).toContainText('About 8 tokens');
});

test('a saved template with a problem says it in JIG’s words, as one being typed does (H167)', async ({ page, request }) => {
	await request.post('/api/prompts', { data: { name: 'Broken', template: 'Reply like {"a": 1}' } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Prompts', exact: true }).click();
	await page.getByText('Broken', { exact: true }).first().click();
	const problem = page.locator('.pr-body .pr-problem').first();
	await expect(problem).toContainText('isn’t a variable: write {{ and }} for braces in the text');
});
