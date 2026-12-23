/* The Task editor (docs/editors/task.md): one task, shown from the Tasks editor. */

import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, openLayout, test } from './fixtures.ts';

// A 1×1 red PNG.
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg==', 'base64');

test('a task chosen in Tasks shows in a Task editor, which can keep its own', async ({ page, request }) => {
	const made = await (await request.post('/api/tasks', { data: { title: 'Plan the trip', notes: 'Book **trains** first' } })).json();
	await request.post('/api/tasks', { data: { title: 'Pack', parent: made.id } });
	await request.post('/api/tasks', { data: { title: 'Water the plants' } });

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Task', exact: true }).click();
	const task = page.getByRole('region', { name: 'Task', exact: true });
	await expect(task.getByText('No task chosen.')).toBeVisible();

	// Choosing it in Tasks shows it, its notes as Markdown and its subtask.
	await page.getByRole('treeitem').filter({ hasText: 'Plan the trip' }).click();
	await expect(task.getByRole('heading')).toHaveText('Plan the trip');
	await expect(task.locator('.tk-notes strong')).toHaveText('trains');
	await expect(task.getByRole('button', { name: 'Pack' })).toBeVisible();

	// A subtask added here is the task's.
	await task.getByRole('textbox', { name: 'Add a subtask' }).fill('Buy tickets');
	await task.getByRole('textbox', { name: 'Add a subtask' }).press('Enter');
	await expect(task.getByRole('button', { name: 'Buy tickets' })).toBeVisible();
	const lists = (await (await request.get('/api/tasks')).json()).lists;
	const tickets = lists.flatMap((l: { tasks: { title: string; parent: string }[] }) => l.tasks).find((t: { title: string }) => t.title === 'Buy tickets');
	expect(tickets.parent).toBe(made.id);

	// Notes edited here are saved, and render again.
	await task.getByRole('button', { name: 'Edit', exact: true }).click();
	await task.getByRole('textbox', { name: 'Notes' }).fill('- [x] Trains\n- [ ] Hotel');
	await task.getByRole('textbox', { name: 'Notes' }).press('Control+Enter');
	await expect(task.locator('.tk-notes li')).toHaveCount(2);

	// Kept here, it stays when another task is chosen.
	await page.getByRole('button', { name: 'Keep this task here' }).click();
	await page.getByRole('treeitem').filter({ hasText: 'Water the plants' }).click();
	await expect(task.getByRole('heading')).toHaveText('Plan the trip');
	await page.getByRole('button', { name: 'Keep this task here' }).click();
	await expect(task.getByRole('heading')).toHaveText('Water the plants');
});

test('double-clicking a task with no Task editor opens one in a pop-up', async ({ page, request }) => {
	await request.post('/api/tasks', { data: { title: 'Call the bank' } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	await page.getByRole('treeitem').filter({ hasText: 'Call the bank' }).dblclick();
	const popup = page.getByRole('dialog', { name: 'Task' });
	await expect(popup.getByRole('region', { name: 'Task', exact: true }).getByRole('heading')).toHaveText('Call the bank');
	// The Tasks area is still there.
	await expect(page.getByRole('toolbar', { name: 'Tasks header' })).toBeVisible();
});

test('a picture in Markdown loads only when clicked', async ({ page, request }) => {
	// A reply could put what it read in a picture's address: nothing is fetched until a click.
	let fetched = 0;
	await page.route('https://pictures.example/**', (route) => {
		fetched += 1;
		return route.fulfill({ status: 404 });
	});
	await request.post('/api/tasks', { data: { title: 'Look', notes: 'See ![a chart](https://pictures.example/leak?key=1)' } });

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Task', exact: true }).click();
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	await page.getByRole('treeitem').filter({ hasText: 'Look' }).click();
	const task = page.getByRole('region', { name: 'Task', exact: true });
	const show = task.getByRole('button', { name: 'Show picture “a chart” from pictures.example' });
	await expect(show).toBeVisible();
	expect(fetched).toBe(0);
	await show.click();
	await expect(task.locator('.tk-notes img')).toHaveAttribute('src', 'https://pictures.example/leak?key=1');
	await expect.poll(() => fetched).toBe(1);
});

test('with Ask Once per Site, showing a picture allows its site, listed in Preferences', async ({ page, request }) => {
	const fetched: string[] = [];
	for (const site of ['https://pictures.example/**', 'https://elsewhere.example/**'])
		await page.route(site, (route) => {
			fetched.push(route.request().url());
			return route.fulfill({ status: 404 });
		});
	const notes = '![one](https://pictures.example/1.png)\n\n![two](https://pictures.example/2.png)\n\n![three](https://elsewhere.example/3.png)';
	await request.post('/api/tasks', { data: { title: 'Sites', notes } });

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Task', exact: true }).click();
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: 'Interface', exact: true }).click();
	await page.getByRole('combobox', { name: 'Ask before showing a picture' }).click();
	await page.getByRole('option', { name: /^Ask Once per Site/ }).click();
	await expect(page.getByText('No sites allowed yet')).toBeVisible();

	await page.getByRole('button', { name: 'Editor type: Preferences' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	await page.getByRole('treeitem').filter({ hasText: 'Sites' }).click();
	const task = page.getByRole('region', { name: 'Task', exact: true });
	await expect(task.getByRole('button', { name: /^Show picture/ })).toHaveCount(3);
	expect(fetched).toEqual([]);
	await task.getByRole('button', { name: 'Show picture “one” from pictures.example' }).click();
	// Its site's other picture shows too; the other site's still asks.
	await expect(task.locator('.tk-notes img')).toHaveCount(2);
	await expect(task.getByRole('button', { name: 'Show picture “three” from elsewhere.example' })).toBeVisible();
	await expect.poll(() => fetched.every((u) => u.startsWith('https://pictures.example/'))).toBe(true);

	await page.getByRole('button', { name: 'Editor type: Tasks' }).click();
	await page.getByRole('menuitem', { name: 'Preferences', exact: true }).click();
	await page.getByRole('tab', { name: 'Interface', exact: true }).click();
	await page.getByRole('button', { name: 'Remove pictures.example' }).click();
	await expect(page.getByText('No sites allowed yet')).toBeVisible();
});

test('a picture given as a path in a task’s notes shows at once, from any folder (ba28)', async ({ page, request }) => {
	// One outside the files folder, its name with a space, and one in it.
	const outside = join(process.env.JIG_E2E_HOME ?? '', 'Pictures');
	mkdirSync(outside, { recursive: true });
	writeFileSync(join(outside, 'trip one.png'), PNG);
	expect((await request.put('/api/files/raw?path=map.png', { data: PNG })).ok()).toBe(true);
	const notes = `![Trip](<${join(outside, 'trip one.png')}>)\n\n![Map](map.png)`;
	await request.post('/api/tasks', { data: { title: 'Sort photos', notes } });

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Task', exact: true }).click();
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	await page.getByRole('treeitem').filter({ hasText: 'Sort photos' }).click();
	const task = page.getByRole('region', { name: 'Task', exact: true });
	for (const name of ['Trip', 'Map']) {
		const img = task.getByRole('img', { name });
		await expect(img).toBeVisible();
		await expect.poll(() => img.evaluate((el: HTMLImageElement) => el.naturalWidth)).toBe(1);
	}
});

test('Insert Picture writes a resource’s reference at the caret, and a missing one says so (ba28)', async ({ page, request }) => {
	const kept = await (await request.post('/api/resources/images/upload?name=Sky', { data: PNG, headers: { 'content-type': 'image/png' } })).json();
	const made = await (await request.post('/api/tasks', { data: { title: 'Sort photos', notes: 'Before\nAfter' } })).json();

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Task', exact: true }).click();
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	await page.getByRole('treeitem').filter({ hasText: 'Sort photos' }).click();
	const task = page.getByRole('region', { name: 'Task', exact: true });

	await task.getByRole('button', { name: 'Edit', exact: true }).click();
	const field = task.getByRole('textbox', { name: 'Notes' });
	await field.evaluate((el: HTMLTextAreaElement) => el.setSelectionRange(7, 7));
	await task.getByRole('button', { name: 'Insert Picture…' }).click();
	const dialog = page.getByRole('dialog');
	await dialog.getByText('Resources', { exact: true }).click();
	await dialog.getByRole('option').filter({ hasText: 'Sky' }).click();
	await dialog.getByRole('button', { name: 'Insert', exact: true }).click();
	// Still being edited, the reference at the caret, which is after it.
	await expect(field).toHaveValue(`Before\n![Sky](${kept.key})After`);
	await expect.poll(() => field.evaluate((el: HTMLTextAreaElement) => [document.activeElement === el, el.selectionStart])).toEqual([true, 7 + `![Sky](${kept.key})`.length]);
	await field.press('Control+Enter');
	const img = task.getByRole('img', { name: 'Sky' });
	await expect.poll(() => img.evaluate((el: HTMLImageElement) => el.naturalWidth)).toBe(1);
	expect((await (await request.get(`/api/tasks/${made.id}`)).json()).notes).toContain(kept.key);

	await request.patch(`/api/tasks/${made.id}`, { data: { notes: '![Gone](image:0123456789abcdef)' } });
	await expect(task.getByText('Picture not found: “Gone”')).toBeVisible();

	// From the Task menu, a file's path, written after what's there and left to be edited.
	expect((await request.put('/api/files/raw?path=map.png', { data: PNG })).ok()).toBe(true);
	await page.getByRole('toolbar', { name: 'Task header' }).getByRole('button', { name: 'Task', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Insert Picture…' }).click();
	await page.getByRole('dialog').getByText('Files', { exact: true }).click();
	await page.getByRole('dialog').getByText('map.png', { exact: true }).dblclick();
	await expect(field).toHaveValue(/^!\[Gone\]\(image:0123456789abcdef\)!\[map\]\(.*map\.png\)$/);
});

test('a field clicked on the page, or given Enter, is focused in the sidebar (E103)', async ({ page, request }) => {
	await request.post('/api/tasks', { data: { title: 'Fix the gate', tags: ['home'] } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Task', exact: true }).click();
	await page.getByRole('treeitem').filter({ hasText: 'Fix the gate' }).click();
	const task = page.getByRole('region', { name: 'Task', exact: true });
	const area = page.locator('[data-area]').filter({ has: task });
	const sidebar = area.getByRole('complementary', { name: 'Sidebar' });

	// Closed, a click on the title opens it and puts the caret in Title.
	await task.hover();
	await page.keyboard.press('n');
	await expect(sidebar).toBeHidden();
	await task.getByRole('heading').getByRole('button').click();
	await expect(sidebar.getByRole('textbox', { name: 'Title' })).toBeFocused();

	// On Editor Settings, the status goes back to the task's tab and focuses Status.
	await sidebar.getByRole('tab', { name: 'Editor Settings' }).click();
	await task.getByRole('button', { name: 'To Do' }).click();
	await expect(sidebar.getByRole('combobox', { name: /^Status:/ })).toBeFocused();

	// By keyboard: the tag focused and Enter goes to Tags.
	await task.getByRole('button', { name: '#home' }).focus();
	await page.keyboard.press('Enter');
	await expect(sidebar.getByRole('textbox', { name: 'Tags' })).toBeFocused();
});
