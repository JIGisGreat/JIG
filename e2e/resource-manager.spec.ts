/* The Resource Manager (docs/editors/resource-manager.md). */

import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { addNode, expect, menu, openLayout, overCanvas, test, undoable } from './fixtures.ts';

// A 1×1 PNG.
const PNG = Buffer.from(
	'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==',
	'base64'
);

test('the list shows and sorts by users, which the sidebar names, and Unused Only hides what’s used (6696, a10c, eaf9)', async ({ page, request }) => {
	// The default behaviour has the default Assistant as a user; a new dashboard has none.
	expect((await request.post('/api/dashboards', { data: { name: 'Spare Dashboard' } })).ok()).toBe(true);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Resource Manager header' });

	await page.locator('label[data-tooltip="List"]').click();
	const list = page.getByRole('listbox', { name: 'Resources' });
	const behaviour = list.getByRole('option').filter({ hasText: 'Default Behaviour' });
	await expect(behaviour.locator('[data-column="users"]')).not.toHaveText(/^(0|)$/);

	// Users the other way: the most used first.
	await page.getByRole('button', { name: 'Users', exact: true }).click();
	await page.getByRole('button', { name: 'Users', exact: true }).click();
	await expect(list.getByRole('option').first().locator('[data-column="users"]')).not.toHaveText(/^(0|)$/);

	await behaviour.click();
	const side = page.getByRole('complementary', { name: 'Resource' });
	await expect(side.getByText('Assistant', { exact: true })).toBeVisible();

	await header.getByRole('button', { name: 'Filter', exact: true }).click();
	const panel = page.getByRole('dialog', { name: 'Filter' });
	await expect(panel.getByRole('radio', { name: 'Unmarked' })).toBeAttached();
	await panel.getByText('Unused Only').click();
	await expect(behaviour).toBeHidden();
	await expect(list.getByRole('option').filter({ hasText: 'Spare Dashboard' })).toBeVisible();
});

test('the sidebar’s Catalogue offers New Catalogue…, which makes one and files it there (Q-26a)', async ({ page, request }) => {
	expect((await request.post('/api/dashboards', { data: { name: 'Spare Dashboard' } })).ok()).toBe(true);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.locator('label[data-tooltip="List"]').click();
	await page.getByRole('listbox', { name: 'Resources' }).getByRole('option').filter({ hasText: 'Spare Dashboard' }).click();
	const side = page.getByRole('complementary', { name: 'Resource' });
	await side.getByRole('combobox', { name: /^Catalogue/ }).first().click();
	await page.getByRole('option', { name: 'New Catalogue…' }).click();
	const ask = page.getByRole('dialog', { name: 'New Catalogue' });
	// A / makes one inside another; making them and filing it there is one undo step.
	await ask.getByRole('textbox', { name: 'Name' }).fill('Kitchen/Recipes');
	await ask.getByRole('button', { name: 'Make and File' }).click();
	await expect(side.getByRole('combobox', { name: 'Catalogue: Kitchen › Recipes' }).first()).toBeVisible();
	const cats = async () => ((await (await request.get('/api/assets')).json()) as { catalogues: { path: string }[] }).catalogues.map((c) => c.path).filter((p) => p.startsWith('Kitchen')).sort();
	await expect.poll(cats).toEqual(['Kitchen', 'Kitchen/Recipes']);
	await undoable(page, 'New Catalogue');
	await page.keyboard.press('Control+z');
	await expect.poll(cats).toEqual([]);
	await expect(side.getByRole('combobox', { name: 'Catalogue: Unassigned' }).first()).toBeVisible();
	await page.keyboard.press('Control+Shift+z');
	await expect.poll(cats).toEqual(['Kitchen', 'Kitchen/Recipes']);
	await expect(side.getByRole('combobox', { name: 'Catalogue: Kitchen › Recipes' }).first()).toBeVisible();
});

test('the filter shows some kinds together, within the tree’s choice, and says which (E18)', async ({ page, request }) => {
	expect((await request.post('/api/dashboards', { data: { name: 'Spare Dashboard' } })).ok()).toBe(true);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Resource Manager header' });
	await page.locator('label[data-tooltip="List"]').click();
	const list = page.getByRole('listbox', { name: 'Resources' });
	const behaviour = list.getByRole('option').filter({ hasText: 'Default Behaviour' });
	const dashboard = list.getByRole('option').filter({ hasText: 'Spare Dashboard' });
	await expect(behaviour).toBeVisible();

	// Only workflows and behaviours.
	await header.getByRole('button', { name: 'Filter', exact: true }).click();
	const panel = page.getByRole('dialog', { name: 'Filter' });
	// All Kinds turns every kind off, then two come back on.
	await panel.getByText('All Kinds', { exact: true }).click();
	await expect(behaviour).toBeHidden();
	for (const kind of ['Workflows', 'Behaviours']) await panel.getByText(kind, { exact: true }).click();
	await expect(dashboard).toBeHidden();
	await expect(behaviour).toBeVisible();
	await page.keyboard.press('Escape');
	await expect(header.getByRole('button', { name: 'Filter: Workflows, Behaviours' })).toBeVisible();

	// The tree's choice narrows it further: Workflows' tree shows no behaviours.
	await page.getByRole('tree', { name: 'Catalogues' }).getByText('Workflows', { exact: true }).click();
	await expect(behaviour).toBeHidden();

	// With any kind off, All Kinds turns them all back on.
	await header.getByRole('button', { name: 'Filter: Workflows, Behaviours' }).click();
	await panel.getByText('All Kinds', { exact: true }).click();
	await expect(header.getByRole('button', { name: 'Filter', exact: true })).toBeVisible();
	await page.getByRole('tree', { name: 'Catalogues' }).getByText('All', { exact: true }).click();
	await expect(dashboard).toBeVisible();
});

test('the Catalogues panel’s head has the New menu as a button per kind (E21, F29f, F34g)', async ({ page, request }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	const head = page.getByRole('group', { name: 'New' });
	const kinds = ['Workflow', 'Behaviour', 'Agent', 'Skill', 'Prompt', 'Dashboard', 'Widget', 'Layout', 'Document Template', 'Page', 'Web Template', 'Theme', 'Catalogue', 'Collection'].map((k) => `New ${k}`);
	await expect(head.getByRole('button')).toHaveCount(kinds.length + 2);
	for (const name of [...kinds, 'Add Font…', 'Import Image…']) await expect(head.getByRole('button', { name, exact: true })).toBeVisible();

	const dashboards = async () => ((await (await request.get('/api/dashboards')).json()) as { dashboards: unknown[] }).dashboards.length;
	const before = await dashboards();
	await head.getByRole('button', { name: 'New Dashboard', exact: true }).click();
	await expect.poll(dashboards).toBe(before + 1);

	// A new theme opens in the Theme Editor, where it's changed (Q-26f).
	await head.getByRole('button', { name: 'New Theme', exact: true }).click();
	await expect(page.getByRole('toolbar', { name: 'Theme Editor header' })).toBeVisible();
	await expect(page.getByRole('toolbar', { name: 'Theme Editor header' }).getByRole('textbox', { name: 'Theme name' })).toHaveValue('New Theme');
});

test('the built-in themes are listed read only, Duplicate makes one to change, and its delete is undone (F29b)', async ({ page, request }) => {
	const mine = async () => ((await (await request.get('/api/themes')).json()) as { themes: { name: string; built_in: boolean }[] }).themes.filter((x) => !x.built_in).map((x) => x.name);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.locator('label[data-tooltip="List"]').click();
	const list = page.getByRole('listbox', { name: 'Resources' });
	const slate = list.getByRole('option').filter({ has: page.getByText('Slate', { exact: true }) });
	await expect(list.getByRole('option').filter({ hasText: 'JIG Default' })).toBeVisible();

	// A built-in one can't be deleted, only duplicated.
	await slate.click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'Delete Theme' })).toBeDisabled();
	await page.getByRole('menuitem', { name: 'Duplicate Theme' }).click();
	await expect.poll(mine).toEqual(['Slate Copy']);
	const copy = list.getByRole('option').filter({ hasText: 'Slate Copy' });
	await expect(copy).toBeVisible();

	await copy.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete Theme' }).click();
	// Its own question, never a skill's (QA-115).
	await expect(page.getByRole('dialog')).toContainText('Delete the theme “Slate Copy”?');
	await expect(page.getByRole('dialog')).toContainText('Undo brings it back.');
	await expect(page.getByRole('dialog')).not.toContainText('SKILL.md');
	await page.getByRole('dialog').getByRole('button', { name: 'Delete', exact: true }).click();
	await expect.poll(mine).toEqual([]);
	await undoable(page, 'Delete Theme');
	await menu(page, 'Edit', /^Undo Delete Theme\b/);
	await expect.poll(mine).toEqual(['Slate Copy']);
	await expect(copy).toBeVisible();
});

test('a workflow is deleted from its right-click, after a confirm naming what uses it, and undo brings it back (E16a)', async ({ page, request }) => {
	const saved = async () => ((await (await request.get('/api/workflows')).json()) as { name: string }[]).map((w) => w.name);
	expect(await saved()).toContain('Default Behaviour');
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.locator('label[data-tooltip="List"]').click();
	const list = page.getByRole('listbox', { name: 'Resources' });

	await list.getByRole('option').filter({ hasText: 'Default Behaviour' }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete Behaviour' }).click();
	const confirm = page.getByRole('dialog', { name: 'Delete the workflow “Default Behaviour”?' });
	await expect(confirm.getByText('Assistant', { exact: true })).toBeVisible();
	await confirm.getByRole('button', { name: 'Delete', exact: true }).click();
	await expect(list.getByRole('option').filter({ hasText: 'Default Behaviour' })).toBeHidden();
	expect(await saved()).not.toContain('Default Behaviour');

	await undoable(page, 'Delete Workflow');
	await menu(page, 'Edit', /^Undo Delete Workflow\b/);
	await expect(list.getByRole('option').filter({ hasText: 'Default Behaviour' })).toBeVisible();
	expect(await saved()).toContain('Default Behaviour');
});

test('the node editor deletes the workflow it shows from the Node menu, and shows none (E16a)', async ({ page, request }) => {
	await openLayout(page);
	const header = page.getByRole('toolbar', { name: 'Node Editor header' });
	await header.getByRole('button', { name: 'Node', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Delete Workflow…' }).click();
	const confirm = page.getByRole('dialog', { name: 'Delete the workflow “Text Basics”?' });
	await confirm.getByRole('button', { name: 'Delete', exact: true }).click();
	await expect(page.getByText('No workflow', { exact: true })).toBeVisible();
	const names = ((await (await request.get('/api/workflows')).json()) as { name: string }[]).map((w) => w.name);
	expect(names).not.toContain('Text Basics');
});

test('several are selected by Ctrl+click or a box, moved to a catalogue and deleted together, one undo step each (23a9)', async ({ page, request }) => {
	for (const name of ['Zebra One', 'Zebra Two']) expect((await request.post('/api/dashboards', { data: { name } })).ok()).toBe(true);
	const cat = (await (await request.post('/api/catalogues', { data: { path: 'Boards' } })).json()).catalogue.id as string;
	const filed = async () =>
		((await (await request.get('/api/dashboards')).json()).dashboards as { name: string; catalogue: string | null }[])
			.filter((d) => d.name.startsWith('Zebra'))
			.map((d) => d.catalogue ?? null);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.getByRole('searchbox', { name: 'Search resources' }).fill('Zebra');
	const grid = page.getByRole('listbox', { name: 'Resources' });
	const one = grid.getByRole('option').filter({ hasText: 'Zebra One' });
	const two = grid.getByRole('option').filter({ hasText: 'Zebra Two' });

	await one.click();
	await two.click({ modifiers: ['Control'] });
	await expect(grid.getByRole('option', { selected: true })).toHaveCount(2);
	await expect(page.getByText('2 resources selected.')).toBeVisible();

	// None, then both again by a box from empty space below them.
	await page.keyboard.press('Alt+a');
	await expect(grid.getByRole('option', { selected: true })).toHaveCount(0);
	const a = (await one.boundingBox())!;
	const b = (await two.boundingBox())!;
	await page.mouse.move(Math.max(a.x, b.x) + 40, Math.max(a.y + a.height, b.y + b.height) + 40);
	await page.mouse.down();
	await page.mouse.move(Math.min(a.x, b.x) + 10, Math.min(a.y, b.y) + 10, { steps: 5 });
	await page.mouse.up();
	await expect(grid.getByRole('option', { selected: true })).toHaveCount(2);

	await two.click({ button: 'right' });
	await page.getByRole('menuitem', { name: /^Move to Catalogue/ }).click();
	await page.getByRole('menuitem', { name: 'Boards', exact: true }).click();
	await expect.poll(filed).toEqual([cat, cat]);

	await undoable(page, 'Move to Catalogue');
	await page.keyboard.press('Control+z');
	await expect.poll(filed).toEqual([null, null]);

	// X deletes them all after one question, and one undo brings both back.
	await page.keyboard.press('a');
	await page.keyboard.press('x');
	await page.getByRole('dialog', { name: 'Delete 2 resources?' }).getByRole('button', { name: 'Delete', exact: true }).click();
	await expect.poll(filed).toEqual([]);
	await undoable(page, 'Delete 2 Resources');
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await filed()).length).toBe(2);
});

test('pictures dropped on it are kept as images, shown on their tiles, renamed and deleted with undo (F2au)', async ({ page, request }) => {
	const images = async () => ((await (await request.get('/api/resources/images')).json()) as { images: { name: string }[] }).images.map((i) => i.name);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	const files = await page.evaluateHandle((b64) => {
		const dt = new DataTransfer();
		dt.items.add(new File([Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))], 'red dot.png', { type: 'image/png' }));
		return dt;
	}, PNG.toString('base64'));
	await page.locator('.rm-main').dispatchEvent('drop', { dataTransfer: files });
	await expect.poll(images).toEqual(['red dot']);

	// Its tile shows the picture itself, and its sidebar renames it.
	const tile = page.getByRole('listbox', { name: 'Resources' }).getByRole('option').filter({ hasText: 'red dot' });
	await expect.poll(() => tile.locator('img').evaluate((img: HTMLImageElement) => img.naturalWidth)).toBe(1);
	await tile.click();
	const name = page.getByRole('complementary', { name: 'Resource' }).getByRole('textbox', { name: 'Name' });
	await name.fill('Dot');
	await name.press('Enter');
	await expect.poll(images).toEqual(['Dot']);

	// Found again by its new name: the old one may still match until the tile is drawn again (B46).
	const renamed = page.getByRole('listbox', { name: 'Resources' }).getByRole('option').filter({ hasText: /Dot/ });
	await expect(tile).toHaveCount(0);
	await renamed.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete Image' }).click();
	await page.getByRole('dialog', { name: 'Delete the image “Dot”?' }).getByRole('button', { name: 'Delete', exact: true }).click();
	await expect.poll(images).toEqual([]);
	await undoable(page, 'Delete Image');
	await menu(page, 'Edit', /^Undo Delete Image\b/);
	await expect.poll(images).toEqual(['Dot']);
});

test('font files dropped on it join their family’s font, drawn in the window, and its files are removed and deleted with undo (F29f)', async ({ page, request }) => {
	const fonts = async () => ((await (await request.get('/api/fonts')).json()) as { fonts: { name: string; files: { file: string }[] }[] }).fonts.map((f) => `${f.name}: ${f.files.map((x) => x.file).join(', ')}`);
	const folder = join(process.cwd(), 'node_modules', 'pdfjs-dist', 'standard_fonts');
	const read = (name: string) => readFileSync(join(folder, name)).toString('base64');
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.locator('label[data-tooltip="List"]').click();
	const files = await page.evaluateHandle((given) => {
		const dt = new DataTransfer();
		for (const [name, b64] of given) dt.items.add(new File([Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))], name, { type: 'font/ttf' }));
		return dt;
	}, [['LiberationSans-Regular.ttf', read('LiberationSans-Regular.ttf')], ['LiberationSans-Bold.ttf', read('LiberationSans-Bold.ttf')]]);
	await page.locator('.rm-main').dispatchEvent('drop', { dataTransfer: files });
	await expect.poll(fonts).toEqual(['Liberation Sans: LiberationSans-Regular.ttf, LiberationSans-Bold.ttf']);

	// The window draws with it: its faces are on the page, and load.
	await expect.poll(() => page.evaluate(async () => (await document.fonts.load('700 16px "Liberation Sans"')).length)).toBeGreaterThan(0);

	// Its sidebar lists its files; one removed comes back with undo.
	const font = page.getByRole('listbox', { name: 'Resources' }).getByRole('option').filter({ hasText: 'Liberation Sans' });
	await font.click();
	const side = page.getByRole('complementary', { name: 'Resource' });
	await expect(side.locator('[data-file]')).toHaveCount(2);
	await side.getByRole('button', { name: 'Remove LiberationSans-Bold.ttf' }).click();
	await expect.poll(fonts).toEqual(['Liberation Sans: LiberationSans-Regular.ttf']);
	await undoable(page, 'Remove Font File');
	await menu(page, 'Edit', /^Undo Remove Font File\b/);
	await expect.poll(fonts).toEqual(['Liberation Sans: LiberationSans-Regular.ttf, LiberationSans-Bold.ttf']);

	// Deleted, undo adds its files again. Its question says which themes name it (QA-115).
	expect((await request.post('/api/themes', { data: { name: 'Reading', tokens: { 'font-family-body': ['Liberation Sans'] } } })).ok()).toBe(true);
	await expect(page.getByRole('listbox', { name: 'Resources' }).getByRole('option').filter({ hasText: 'Reading' })).toBeVisible();
	await font.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete Font' }).click();
	await expect(page.getByRole('dialog')).toContainText('Delete the font “Liberation Sans”?');
	await expect(page.getByRole('dialog')).toContainText('The theme “Reading” names it');
	await expect(page.getByRole('dialog')).not.toContainText('SKILL.md');
	await page.getByRole('dialog').getByRole('button', { name: 'Delete', exact: true }).click();
	await expect.poll(fonts).toEqual([]);
	await undoable(page, 'Delete Font');
	await menu(page, 'Edit', /^Undo Delete Font\b/);
	await expect.poll(fonts).toEqual(['Liberation Sans: LiberationSans-Regular.ttf, LiberationSans-Bold.ttf']);
});

test('renaming or filing an open workflow is saved at once, its unsaved edits kept, and a later save keeps both (E157)', async ({ page, request }) => {
	const cat = (await (await request.post('/api/catalogues', { data: { path: 'Pantry' } })).json()).catalogue.id as string;
	type Saved = { id: string; name: string; catalogue?: string | null; groups: Record<string, { nodes: unknown[] }>; root: string };
	const id = ((await (await request.get('/api/workflows')).json()) as { id: string; name: string }[]).find((w) => w.name === 'Text Basics')!.id;
	const saved = async () => (await (await request.get(`/api/workflows/${id}`)).json()) as Saved;
	const nodes = async () => { const d = await saved(); return d.groups[d.root].nodes.length; };
	const before = await nodes();
	await openLayout(page);
	const nodeHeader = page.getByRole('toolbar', { name: 'Node Editor header' });
	const unsaved = nodeHeader.getByRole('img', { name: 'Unsaved changes' });
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.locator('label[data-tooltip="List"]').click();
	await page.getByRole('listbox', { name: 'Resources' }).getByRole('option').filter({ hasText: 'Text Basics' }).click();
	const side = page.getByRole('complementary', { name: 'Resource' });

	// Renamed with no edits: saved, and the open one takes it, still saved.
	const name = side.getByRole('textbox', { name: 'Name' });
	await name.fill('Pantry Basics');
	await name.press('Enter');
	await expect.poll(async () => (await saved()).name).toBe('Pantry Basics');
	await expect(nodeHeader.getByRole('textbox', { name: 'Workflow name' })).toHaveValue('Pantry Basics');
	await expect(unsaved).toHaveCount(0);
	await undoable(page, 'Rename Workflow');

	// An edit, unsaved; filed meanwhile, the edit stays unsaved and isn't saved with it.
	await addNode(page, 'Join Strings');
	await expect(unsaved).toHaveCount(1);
	await side.getByRole('combobox', { name: /^Catalogue/ }).first().click();
	await page.getByRole('option', { name: 'Pantry', exact: true }).click();
	await expect.poll(async () => (await saved()).catalogue).toBe(cat);
	expect(await nodes()).toBe(before);
	await expect(unsaved).toHaveCount(1);

	// Saved, the edit goes with the new name and catalogue, with no question.
	await overCanvas(page);
	await page.keyboard.press('Control+s');
	await expect(unsaved).toHaveCount(0);
	await expect.poll(nodes).toBe(before + 1);
	expect((await saved()).name).toBe('Pantry Basics');
	expect((await saved()).catalogue).toBe(cat);

	// Undo takes the filing back, saved, and then the edit, which leaves the name.
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await saved()).catalogue ?? null).toBeNull();
	await expect(unsaved).toHaveCount(0);
	await page.keyboard.press('Control+z');
	await expect(unsaved).toHaveCount(1);
	await expect(nodeHeader.getByRole('textbox', { name: 'Workflow name' })).toHaveValue('Pantry Basics');
});

test('another window with the workflow open and unsaved takes a rename without asking Overwrite or Reload (E157)', async ({ page, request }) => {
	const id = ((await (await request.get('/api/workflows')).json()) as { id: string; name: string }[]).find((w) => w.name === 'Text Basics')!.id;
	const saved = async () => (await (await request.get(`/api/workflows/${id}`)).json()) as { name: string; groups: Record<string, { nodes: unknown[] }>; root: string };
	const other = await page.context().newPage();
	await openLayout(other);
	await addNode(other, 'Join Strings');
	const otherHeader = other.getByRole('toolbar', { name: 'Node Editor header' });
	await expect(otherHeader.getByRole('img', { name: 'Unsaved changes' })).toHaveCount(1);

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.locator('label[data-tooltip="List"]').click();
	await page.getByRole('listbox', { name: 'Resources' }).getByRole('option').filter({ hasText: 'Text Basics' }).click();
	const name = page.getByRole('complementary', { name: 'Resource' }).getByRole('textbox', { name: 'Name' });
	await name.fill('Larder Basics');
	await name.press('Enter');
	await expect.poll(async () => (await saved()).name).toBe('Larder Basics');

	await expect(otherHeader.getByRole('textbox', { name: 'Workflow name' })).toHaveValue('Larder Basics');
	await expect(otherHeader.getByRole('img', { name: 'Unsaved changes' })).toHaveCount(1);
	await overCanvas(other);
	await other.keyboard.press('Control+s');
	await expect(otherHeader.getByRole('img', { name: 'Unsaved changes' })).toHaveCount(0);
	await expect(other.getByRole('dialog')).toHaveCount(0);
	const doc = await saved();
	expect(doc.name).toBe('Larder Basics');
	expect(doc.groups[doc.root].nodes.some((n) => (n as { type: string }).type.includes('join'))).toBe(true);
});
