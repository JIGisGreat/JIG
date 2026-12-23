/* Images (docs/graph/images/README.md): a Preview of an image shows the picture, which opens full
   size and saves through Save As; the chat composer takes pictures, and other files as attachments
   (H58); and image resources are imported, described, picked for Load Image and attached in the
   composer. */

import { readFileSync } from 'node:fs';
import type { Locator, Page } from '@playwright/test';
import { expect, openLayout, overCanvas, test } from './fixtures.ts';

// A 1×1 red PNG.
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg==', 'base64');
// A 1×1 red TIFF, which Chrome doesn't show.
const TIFF =
	'SUkqAAgAAAAKAAABBAABAAAAAQAAAAEBBAABAAAAAQAAAAIBAwADAAAAhgAAAAMBAwABAAAAAQAAAAYBAwABAAAAAgAAABEBBAABAAAAjAAAABUBAwABAAAAAwAAABYBBAABAAAAAQAAABcBBAABAAAAAwAAABwBAwABAAAAAQAAAAAAAAAIAAgACAD/AAA=';

/** A new chat's composer. */
async function newChat(page: Page): Promise<Locator> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	await page.getByRole('button', { name: 'Browse chats' }).click();
	await page.getByRole('menuitem', { name: 'New Chat', exact: true }).click();
	return page.getByRole('group', { name: 'Message composer' });
}

/** Drop a file, its bytes in base64, on the composer. */
async function dropOn(composer: Locator, b64: string, name: string, type: string): Promise<void> {
	const files = await composer.page().evaluateHandle(
		([data, n, t]) => {
			const dt = new DataTransfer();
			dt.items.add(new File([Uint8Array.from(atob(data), (c) => c.charCodeAt(0))], n, { type: t }));
			return dt;
		},
		[b64, name, type]
	);
	await composer.dispatchEvent('drop', { dataTransfer: files });
}

test('a Preview of an image shows it, full size too, and saves it as another format', async ({ page, request }) => {
	expect((await request.put('/api/files/raw?path=red.png', { data: PNG })).ok()).toBe(true);
	// Text Basics, the workflow the Layout opens, becomes: Load Image, its width the Output's
	// text, and a Preview on its image.
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	doc.groups[doc.root].nodes = [
		{ id: 'load', type: 'image.load', position: [-400, 0], values: { path: 'red.png' }, properties: {} },
		{ id: 'view', type: 'utility.preview', position: [-100, 200] },
		{ id: 'out', type: 'core.group_output', position: [200, 0] }
	];
	doc.groups[doc.root].links = [
		{ id: 'l1', from: ['load', 'image'], to: ['view', 'value'] },
		{ id: 'l2', from: ['load', 'width'], to: ['out', 'text'] }
	];
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await openLayout(page);
	await overCanvas(page, 600, 100);
	await page.keyboard.press('Control+Enter');

	const preview = page.locator('.svelte-flow__node').filter({ hasText: 'Preview' });
	const picture = preview.locator('.iv img');
	await expect(picture).toBeVisible();
	await expect.poll(() => picture.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBe(1);

	if (process.env.JIG_SHOTS) await page.locator('.svelte-flow').first().screenshot({ path: `${process.env.JIG_SHOTS}/image-preview.png` });
	await picture.click();
	const full = page.locator('.io img');
	await expect(full).toBeVisible();
	// The image has the keys: nothing acts on the nodes behind it (F2bf).
	for (const key of ['a', 'x', 'Delete', 'Control+z']) await page.keyboard.press(key);
	await page.keyboard.press('Escape');
	await expect(full).toHaveCount(0);
	await expect(page.locator('.svelte-flow__node')).toHaveCount(3);

	await picture.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Save As…' }).click();
	const dialog = page.getByRole('dialog', { name: 'Save Image As' });
	const name = dialog.getByRole('textbox', { name: 'File name' });
	await expect(name).toHaveValue('image.png');
	await name.fill('red copy.png');
	// Format gives the name its extension, as Blender's does.
	await dialog.locator('label.sc-item', { hasText: 'JPEG' }).click();
	await expect(name).toHaveValue('red copy.jpg');
	if (process.env.JIG_SHOTS) await dialog.screenshot({ path: `${process.env.JIG_SHOTS}/image-save-as.png` });
	await dialog.getByRole('button', { name: 'Save' }).click();
	await expect.poll(async () => (await request.get('/api/files/raw?path=red copy.jpg')).headers()['content-type']).toBe('image/jpeg');

	// EXR, with its Depth and Compression in Quality's place (F36h).
	await picture.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Save As…' }).click();
	await expect(name).toHaveValue('image.jpg');
	await dialog.locator('label.sc-item', { hasText: 'EXR' }).click();
	await expect(name).toHaveValue('image.exr');
	await expect(dialog.getByRole('slider', { name: 'Quality' })).toHaveCount(0);
	await dialog.locator('label.sc-item', { hasText: 'Float (Full)' }).click();
	await dialog.locator('label.sc-item', { hasText: 'PIZ' }).click();
	await dialog.getByRole('button', { name: 'Save' }).click();
	await expect.poll(async () => (await request.post('/api/images/load', { data: { path: 'image.exr' } })).json()).toMatchObject({ format: 'exr', depth: 'float' });

	// Keep as Resource imports it into the Resource Manager's Images (F2au).
	await picture.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Keep as Resource' }).click();
	const kept = async () => ((await (await request.get('/api/resources/images')).json()) as { images: unknown[] }).images.length;
	await expect.poll(kept).toBe(1);
});

test('a picture dropped on the chat composer goes with the message, shown in it (F2am)', async ({ page }) => {
	const composer = await newChat(page);
	const drop = () => dropOn(composer, PNG.toString('base64'), 'red.png', 'image/png');
	// Kept in the engine's cache and shown above the text, until it's taken out.
	await drop();
	const attached = composer.getByRole('img', { name: 'Attached', exact: true });
	await expect.poll(() => attached.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBe(1);
	await composer.getByRole('button', { name: 'Remove the picture' }).click();
	await expect(attached).toHaveCount(0);
	// Sent without text, the message shows it; a click opens it full size.
	await drop();
	await expect(attached).toHaveCount(1);
	await composer.getByRole('button', { name: 'Send' }).click();
	await expect(attached).toHaveCount(0);
	const shown = page.locator('.ce-msg--user .mp-picture img');
	await expect.poll(() => shown.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBe(1);
	await shown.click();
	await expect(page.locator('.io img')).toBeVisible();
});

test('a TIFF dropped on the chat composer is shown, kept as a PNG (F2bu)', async ({ page }) => {
	const composer = await newChat(page);
	await dropOn(composer, TIFF, 'red.tiff', 'image/tiff');
	const attached = composer.getByRole('img', { name: 'Attached', exact: true });
	await expect.poll(() => attached.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBe(1);
});

test('a document dropped on the chat composer is kept in the files folder and attached (H58)', async ({ page, request }) => {
	const composer = await newChat(page);
	await dropOn(composer, Buffer.from('a,b\n1,2\n').toString('base64'), 'data.csv', 'text/csv');
	await expect(composer.getByText('data.csv')).toBeVisible();
	// Written under Chat Attachments and the day, an ordinary file.
	const now = new Date();
	const day = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
	expect((await request.get(`/api/files/raw?path=Chat Attachments/${day}/data.csv`)).ok()).toBe(true);
	await composer.getByRole('button', { name: 'Send' }).click();
	await expect(composer.getByText('data.csv')).toHaveCount(0);
	const shown = page.locator('.ce-msg--user .mf-file');
	await expect(shown).toHaveText('data.csv');
	await shown.click({ button: 'right' });
	for (const name of ['Open', 'Show in File Browser', 'Copy Path']) await expect(page.getByRole('menuitem', { name, exact: true })).toBeVisible();
	await page.keyboard.press('Escape');
	// Markdown dropped here is attached, not imported as a prompt as the window would.
	await dropOn(composer, Buffer.from('# Notes').toString('base64'), 'notes.md', 'text/markdown');
	await expect(composer.getByText('notes.md')).toBeVisible();
	await expect(page.getByRole('dialog')).toHaveCount(0);
});

test('the image nodes draw as Generate Image joins them, and say which file is missing (F2ar)', async ({ page, request }) => {
	// Text Basics, the workflow the Layout opens, becomes Generate Image's graph.
	const shipped = JSON.parse(readFileSync('engine/jig/defaults/workflows/default-generate-image.json', 'utf8'));
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	const root = shipped.groups[shipped.root];
	doc.groups[doc.root] = { ...doc.groups[doc.root], interface: root.interface, nodes: root.nodes, links: root.links };
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await openLayout(page);
	const nodes = page.locator('.svelte-flow__node');
	for (const label of ['Load Diffusion Model', 'Encode Prompt', 'Basic Scheduler', 'Sample', 'VAE Decode']) {
		await expect(nodes.filter({ hasText: label }).first()).toBeVisible();
	}
	// Every link is between sockets of one type, so none is drawn as broken.
	await expect(page.locator('.svelte-flow__edge')).toHaveCount(root.links.length);
	await page.keyboard.press('Home');
	if (process.env.JIG_SHOTS) await page.locator('.svelte-flow').first().screenshot({ path: `${process.env.JIG_SHOTS}/generate-image.png` });

	// No files chosen and no default image model: the first loader to run says what to choose.
	await overCanvas(page, 600, 100);
	await page.keyboard.press('Control+Enter');
	await expect(nodes.getByRole('alert').first()).toContainText(/Choose an? [a-zA-Z ]+'s file, or set a default/);
});

test('Generate Video draws whole, its frames linked into Images to Video and its Mode into Menu Switches (F40h, F40i)', async ({ page, request }) => {
	const shipped = JSON.parse(readFileSync('engine/jig/defaults/workflows/default-generate-video.json', 'utf8'));
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	const root = shipped.groups[shipped.root];
	doc.groups[doc.root] = { ...doc.groups[doc.root], interface: root.interface, nodes: root.nodes, links: root.links };
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await openLayout(page);
	const nodes = page.locator('.svelte-flow__node');
	for (const label of ['Empty Video Latent', 'CFG Guider', 'VAE Decode', 'Images to Video', 'Menu Switch']) {
		await expect(nodes.filter({ hasText: label }).first()).toBeVisible();
	}
	// VAE Decode's Images (pictures) link into Images to Video's (JSON), so none is drawn as broken.
	await expect(page.locator('.svelte-flow__edge')).toHaveCount(root.links.length);
	await expect(page.locator('.se--invalid')).toHaveCount(0);
});

test("Load Image's Path picks an image resource, and one dropped on the canvas is a Load Image (F2bm)", async ({ page, request }) => {
	const made = await request.post('/api/resources/images/upload?name=Sky', { data: PNG, headers: { 'content-type': 'image/png' } });
	const key = ((await made.json()) as { key: string }).key;
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	doc.groups[doc.root].nodes = [
		{ id: 'load', type: 'image.load', position: [-400, 0], values: { path: '' }, properties: {} },
		{ id: 'out', type: 'core.group_output', position: [200, 0] }
	];
	doc.groups[doc.root].links = [];
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await openLayout(page);

	const load = page.locator('.svelte-flow__node').filter({ hasText: 'Load Image' });
	await load.getByRole('button', { name: 'Choose Path' }).click();
	const dialog = page.getByRole('dialog');
	await dialog.getByText('Resources', { exact: true }).click();
	await dialog.getByRole('option').filter({ hasText: 'Sky' }).click();
	await dialog.getByRole('button', { name: 'Accept', exact: true }).click();
	// Kept as `image:<id>`, shown by the resource's name (E126).
	await expect(load.getByRole('textbox', { name: 'Path' })).toHaveValue('Sky');
	await expect(load.locator('.pw-field[data-tooltip*="Sky"]')).toHaveCount(1);

	const carried = await page.evaluateHandle((k) => {
		const dt = new DataTransfer();
		dt.setData('application/x-jig-node', k);
		return dt;
	}, key);
	const box = (await page.locator('.svelte-flow').first().boundingBox())!;
	await page.locator('.svelte-flow').first().dispatchEvent('drop', { dataTransfer: carried, clientX: box.x + 300, clientY: box.y + 300 });
	await expect(load).toHaveCount(2);
	await expect(load.nth(1).getByRole('textbox', { name: 'Path' })).toHaveValue('Sky');
});

test("a kept image offers a Preview's actions in the Resource Manager, and no Keep as Resource (F2bn)", async ({ page, request }) => {
	expect((await request.post('/api/resources/images/upload?name=Sky', { data: PNG, headers: { 'content-type': 'image/png' } })).ok()).toBe(true);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();

	const tile = page.getByRole('listbox', { name: 'Resources' }).getByRole('option').filter({ hasText: 'Sky' });
	await tile.click();
	const sidebar = page.getByRole('complementary', { name: 'Resource' });
	await expect(sidebar.getByRole('button', { name: 'Copy Reference' })).toBeVisible();
	await expect(sidebar.getByRole('button', { name: 'Save As…' })).toBeVisible();

	await tile.click({ button: 'right' });
	for (const name of ['View Full Size', 'Copy Reference', 'Save As…']) await expect(page.getByRole('menuitem', { name })).toBeVisible();
	await page.getByRole('menuitem', { name: 'View Full Size' }).click();
	const full = page.locator('.io img');
	await expect(full).toBeVisible();
	// It's kept already, so the full-size view's menu doesn't offer to keep it.
	await full.click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: 'Save As…' })).toBeVisible();
	await expect(page.getByRole('menuitem', { name: 'Keep as Resource' })).toHaveCount(0);
	await page.getByRole('menuitem', { name: 'Save As…' }).click();
	await expect(page.getByRole('dialog', { name: 'Save Image As' })).toBeVisible();
});

test('New › Import Image… keeps a picked file, and the sidebar writes its description (F2bt)', async ({ page, request }) => {
	expect((await request.put('/api/files/raw?path=red.png', { data: PNG })).ok()).toBe(true);
	const images = async () => ((await (await request.get('/api/resources/images')).json()) as { images: { name: string; description: string }[] }).images;
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.getByRole('group', { name: 'New' }).getByRole('button', { name: 'Import Image…', exact: true }).click();
	const dialog = page.getByRole('dialog', { name: 'Import Image' });
	await dialog.getByRole('option', { name: /red\.png/ }).click();
	await dialog.getByRole('button', { name: 'Import', exact: true }).click();
	await expect.poll(async () => (await images()).map((i) => i.name)).toEqual(['red']);

	// It's selected, its sidebar open.
	const description = page.getByRole('complementary', { name: 'Resource' }).getByRole('textbox', { name: 'Description' });
	await description.fill('A red dot.');
	await description.blur();
	await expect.poll(async () => (await images())[0].description).toBe('A red dot.');
});

test("the composer attaches a picture from the Resource Manager's images (F2bt)", async ({ page, request }) => {
	expect((await request.post('/api/resources/images/upload?name=Sky', { data: PNG, headers: { 'content-type': 'image/png' } })).ok()).toBe(true);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Chat', exact: true }).click();
	await page.getByRole('button', { name: 'Browse chats' }).click();
	await page.getByRole('menuitem', { name: 'New Chat', exact: true }).click();
	const composer = page.getByRole('group', { name: 'Message composer' });
	await composer.getByRole('button', { name: 'Attach', exact: true }).click();
	const dialog = page.getByRole('dialog', { name: 'Attach' });
	await dialog.getByText('Resources', { exact: true }).click();
	await dialog.getByRole('option').filter({ hasText: 'Sky' }).click();
	await dialog.getByRole('button', { name: 'Attach', exact: true }).click();
	const attached = composer.getByRole('img', { name: 'Attached', exact: true });
	await expect.poll(() => attached.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBe(1);
});
