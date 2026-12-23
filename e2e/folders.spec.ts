/* Folders in the Agents, Prompts and Skills toolbars (docs/library/assets.md#folders): catalogues,
   filed by dragging. */

import { expect, openLayout, test, undoable } from './fixtures.ts';
import type { APIRequestContext, Page } from '@playwright/test';

const promptCatalogue = async (request: APIRequestContext, key: string) =>
	(await (await request.get('/api/assets')).json()).assets.find((a: { key: string }) => a.key === key)?.catalogue ?? null;

async function openPrompts(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Prompts', exact: true }).click();
}

test('prompts are filed in folders by dragging, and undo takes them out (175f)', async ({ page, request }) => {
	const made = await (await request.post('/api/prompts', { data: { name: 'Greeting', template: 'Hello {name}' } })).json();
	const writing = (await (await request.post('/api/catalogues', { data: { path: 'Writing' } })).json()).catalogue;
	await openPrompts(page);
	const tree = page.getByRole('tree', { name: 'Prompts' });

	// An empty folder shows, and a prompt dragged onto it is filed there.
	const folder = tree.getByRole('treeitem', { name: 'Writing' });
	await tree.getByRole('treeitem', { name: /Greeting/ }).dragTo(folder);
	await expect.poll(() => promptCatalogue(request, made.key)).toBe(writing.id);
	await expect(folder).toContainText('1');
	await expect(folder).toHaveAttribute('aria-expanded', 'true');

	// Undo takes it out again.
	await page.mouse.move(400, 400);
	await page.keyboard.press('Control+z');
	await expect.poll(() => promptCatalogue(request, made.key)).toBe(null);
});

test('a prompt viewed earlier moves at once when dragged into a folder (175f)', async ({ page, request }) => {
	// Viewing a prompt keeps a draft of it; one without unsaved changes mustn't hold its old folder.
	await request.post('/api/prompts', { data: { name: 'Alpha', template: 'A' } });
	await request.post('/api/prompts', { data: { name: 'Beta', template: 'B' } });
	await request.post('/api/catalogues', { data: { path: 'Writing' } });
	await openPrompts(page);
	const tree = page.getByRole('tree', { name: 'Prompts' });
	const alpha = tree.getByRole('treeitem', { name: /Alpha/ });
	await alpha.click();
	await tree.getByRole('treeitem', { name: /Beta/ }).click();
	await expect(alpha).toHaveAttribute('aria-level', '1');
	await alpha.dragTo(tree.getByRole('treeitem', { name: 'Writing' }));
	await expect(alpha).toHaveAttribute('aria-level', '2');
});

test('a new folder is named in place, and new prompts go in the selected one (175f)', async ({ page, request }) => {
	await openPrompts(page);
	const tree = page.getByRole('tree', { name: 'Prompts' });
	await page.getByRole('button', { name: 'New Folder', exact: true }).click();
	const field = tree.getByRole('textbox', { name: 'Folder name' });
	await field.fill('Drafts');
	await field.press('Enter');
	await expect(tree.getByRole('treeitem', { name: 'Drafts' })).toBeVisible();
	const drafts = (await (await request.get('/api/assets')).json()).catalogues.find((c: { path: string }) => c.path === 'Drafts');
	expect(drafts).toBeTruthy();

	await page.getByRole('button', { name: 'New prompt', exact: true }).click();
	await expect
		.poll(async () => (await (await request.get('/api/assets')).json()).assets.filter((a: { type: string; catalogue: string | null }) => a.type === 'prompt' && a.catalogue === drafts.id).length)
		.toBe(1);
});

test('folders holding only other kinds show with Show All Folders (175f)', async ({ page, request }) => {
	await request.post('/api/prompts', { data: { name: 'Greeting', template: 'Hello' } });
	const tools = (await (await request.post('/api/catalogues', { data: { path: 'Only Agents' } })).json()).catalogue;
	const agent = await (await request.post('/api/agents', { data: { name: 'Filed Agent' } })).json();
	await request.put('/api/resources/catalogue', { data: { key: agent.key, catalogue: tools.id } });
	await openPrompts(page);
	const tree = page.getByRole('tree', { name: 'Prompts' });
	await expect(tree.getByRole('treeitem', { name: /Greeting/ })).toBeVisible();
	await expect(tree.getByRole('treeitem', { name: 'Only Agents' })).toHaveCount(0);

	await page.getByRole('toolbar', { name: 'Prompts header' }).getByRole('button', { name: 'View', exact: true }).click();
	await page.getByRole('menuitem', { name: /^Show All Folders/ }).click();
	await expect(tree.getByRole('treeitem', { name: 'Only Agents' })).toBeVisible();
});

test('several agents are selected by Shift- and Ctrl+click or a box, filed and deleted together, one undo step each (8aaa)', async ({ page, request }) => {
	for (const name of ['Zed A', 'Zed B', 'Zed C']) expect((await request.post('/api/agents', { data: { name } })).ok()).toBe(true);
	const crew = (await (await request.post('/api/catalogues', { data: { path: 'Crew' } })).json()).catalogue.id as string;
	const zeds = async () =>
		((await (await request.get('/api/agents')).json()).agents as { name: string; catalogue?: string | null }[])
			.filter((a) => a.name.startsWith('Zed'))
			.map((a) => a.catalogue ?? null);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Agents', exact: true }).click();
	await page.getByRole('searchbox', { name: 'Search agents' }).fill('Zed');
	const tree = page.getByRole('tree', { name: 'Agents' });
	const item = (name: string) => tree.getByRole('treeitem', { name: new RegExp(name) });
	const selected = tree.getByRole('treeitem', { selected: true });

	await item('Zed A').click();
	await item('Zed C').click({ modifiers: ['Shift'] });
	await expect(selected).toHaveCount(3);
	await item('Zed B').click({ modifiers: ['Control'] });
	await expect(selected).toHaveCount(2);
	// Shift+click shows the one clicked; Ctrl+click taking another away leaves it.
	await expect(page.getByRole('toolbar', { name: 'Agents header' }).getByRole('textbox')).toHaveValue('Zed C');

	await item('Zed C').click({ button: 'right' });
	await page.getByRole('menuitem', { name: /^Move to Folder/ }).click();
	await page.getByRole('menuitem', { name: 'Crew', exact: true }).click();
	await expect.poll(zeds).toEqual(expect.arrayContaining([crew, crew, null]));
	await undoable(page, 'Move to Catalogue');
	await page.keyboard.press('Control+z');
	await expect.poll(zeds).toEqual([null, null, null]);

	// Alt+A leaves the one shown; a box from the space below the rows takes them all.
	await page.mouse.move(150, 400);
	await page.keyboard.press('Alt+a');
	await expect(selected).toHaveCount(1);
	const last = (await item('Zed C').boundingBox())!;
	const first = (await item('Zed A').boundingBox())!;
	await page.mouse.move(last.x + last.width - 10, last.y + last.height + 30);
	await page.mouse.down();
	await page.mouse.move(first.x + first.width - 20, first.y + 5, { steps: 5 });
	await page.mouse.up();
	await expect(selected).toHaveCount(3);

	// A click on the space below the rows leaves the one shown; A takes them all again.
	await page.mouse.click(last.x + last.width - 10, last.y + last.height + 30);
	await expect(selected).toHaveCount(1);
	await page.keyboard.press('a');
	await expect(selected).toHaveCount(3);

	// X deletes them without asking, as it does one agent: undo brings them all back.
	await page.keyboard.press('x');
	await expect.poll(async () => (await zeds()).length).toBe(0);
	await undoable(page, 'Delete 3 Agents');
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await zeds()).length).toBe(3);
});
