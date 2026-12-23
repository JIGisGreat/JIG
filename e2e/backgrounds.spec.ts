/* Backgrounds (docs/editors/window/backgrounds.md): a picture behind any editor, half dimmed, with
   the effect drawn over it; and a chat's own picture over its agent's and the area's. */

import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import type { APIRequestContext, Page } from '@playwright/test';
import { expect, menu, openLayout, test } from './fixtures.ts';
import { addEffect, area, showEditor } from './backgrounds.ts';

// A 1×1 PNG.
const PNG = Buffer.from(
	'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==',
	'base64'
);
// Another, blue.
const SEA = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGNgYPgPAAEDAQAIicLsAAAAAElFTkSuQmCC', 'base64');

/** Put a picture in the scratch engine's files folder. */
async function picture(request: APIRequestContext, name: string): Promise<void> {
	const health = await (await request.get('/api/health')).json();
	mkdirSync(health.paths.files, { recursive: true });
	writeFileSync(join(health.paths.files, name), PNG);
}

/** Pick a file in the file dialog by typing its name. */
async function pick(page: Page, name: string): Promise<void> {
	await page.getByRole('textbox', { name: 'File' }).fill(name);
	await page.getByRole('dialog').getByRole('button', { name: 'Use Picture', exact: true }).click();
}

test('any editor shows a picture from its Editor Settings, half dimmed (b0b3 7115 4b55)', async ({ page, request }) => {
	await picture(request, 'sky.png');
	await showEditor(page, 'Tasks');
	await page.getByRole('tab', { name: 'Editor Settings' }).click();
	await page.getByRole('button', { name: 'Choose', exact: true }).click();
	await pick(page, 'sky.png');

	const tasks = area(page, 'Tasks');
	await expect(tasks.locator('.bd-picture')).toHaveAttribute('style', /\/api\/backgrounds\/background-/);
	await expect(tasks.locator('.bd-dim')).toHaveAttribute('style', /opacity: 0\.5/);
	// The effect is drawn over the picture (7c98).
	await addEffect(page, 'Grid');
	const order = await tasks.locator('.bd').evaluate((bd) => [...bd.children].map((c) => c.className.split(' ')[0]));
	expect(order).toEqual(['bd-picture', 'bd-dim', 'bd-layer']);

	// It's kept with the layout, saved a moment after it changes.
	await expect.poll(async () => JSON.stringify(await (await request.get('/api/layout')).json())).toContain('"picture":"background-');
	await page.reload();
	await expect(area(page, 'Tasks').locator('.bd-picture')).toHaveAttribute('style', /\/api\/backgrounds\//);
});

test('a picture is picked from the images kept as resources too, the arrow keys moving across them (F2bb, F2bo)', async ({ page, request }) => {
	for (const name of ['Sky', 'Sea']) {
		const made = await request.post(`/api/resources/images/upload?name=${name}`, { data: name === 'Sky' ? PNG : SEA, headers: { 'content-type': 'image/png' } });
		expect(made.ok()).toBe(true);
	}
	await showEditor(page, 'Tasks');
	await page.getByRole('tab', { name: 'Editor Settings' }).click();
	await page.getByRole('button', { name: 'Choose', exact: true }).click();
	const dialog = page.getByRole('dialog');
	await dialog.getByText('Resources', { exact: true }).click();
	// The arrow keys move across the tiles, as the Resource Manager's (F2bo).
	await dialog.getByRole('option').filter({ hasText: 'Sea' }).click();
	await page.keyboard.press('ArrowRight');
	await expect(dialog.getByRole('option', { selected: true })).toHaveText(/Sky/);
	await dialog.getByRole('searchbox', { name: 'Search images' }).fill('sky');
	await dialog.getByRole('option').filter({ hasText: 'Sky' }).click();
	await dialog.getByRole('button', { name: 'Use Picture', exact: true }).click();
	await expect(area(page, 'Tasks').locator('.bd-picture')).toHaveAttribute('style', /\/api\/backgrounds\/background-[0-9a-f]+\.webp/);
	// The next picture's dialog opens on the resources, as this one was left.
	await page.getByRole('button', { name: 'Change', exact: true }).click();
	await expect(page.getByRole('dialog').getByRole('option').filter({ hasText: 'Sky' })).toBeVisible();
});

test("a chat's own picture shows over its agent's and the area's, and undo takes it back (ad84)", async ({ page, request }) => {
	await picture(request, 'sea.png');
	// A new chat isn't saved until its first message, so one made here is shown from Browse.
	await request.post('/api/chats', { data: { agent: 'assistant' } });
	await showEditor(page, 'Chat');
	const chat = area(page, 'Chat');
	await page.getByRole('button', { name: 'Browse chats' }).click();
	await page.getByRole('menuitem', { name: /^New chat/ }).click();

	await menu(page, 'Chat', 'Background Picture…');
	await pick(page, 'sea.png');
	await expect(chat.locator('.bd-picture')).toHaveAttribute('style', /\/api\/chats\/[^/]+\/pictures\/background-/);
	const shown = async () => (await (await request.get('/api/chats')).json()).chats[0].background;
	await expect.poll(shown).toMatch(/^background-/);

	await page.getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: /^Undo Set Chat Background/ }).click();
	await expect.poll(shown).toBeNull();
	await expect(chat.locator('.bd-picture')).toHaveCount(0);
});

test('an import can leave the background pictures out', async ({ page, request }) => {
	await picture(request, 'sky.png');
	const board = await (await request.post('/api/dashboards', { data: { name: 'Sky' } })).json();
	await request.put(`/api/dashboards/${board.id}/picture`, { data: { path: 'sky.png' } });
	await request.post('/api/export', { data: { items: [`dashboard:${board.id}`], path: 'sky.jig' } });
	await request.delete(`/api/dashboards/${board.id}`);

	await openLayout(page);
	await menu(page, 'File', 'Import…');
	await page.getByRole('dialog', { name: 'Import' }).getByText('sky.jig', { exact: true }).dblclick();
	const dialog = page.getByRole('dialog', { name: 'Import “sky.jig”' });
	await dialog.getByText('Background pictures (1)').click();
	await dialog.getByRole('button', { name: 'Import', exact: true }).click();

	await expect.poll(async () => (await request.get(`/api/dashboards/${board.id}`)).status()).toBe(200);
	expect((await (await request.get(`/api/dashboards/${board.id}`)).json()).background.picture).toBeNull();
});

test('effects stack, each layer with its own settings, in the order dragged into (de15 64d9 9fb3 b263 c108)', async ({ page, request }) => {
	await showEditor(page, 'Tasks');
	await page.getByRole('tab', { name: 'Editor Settings' }).click();
	const tasks = area(page, 'Tasks');
	const layers = page.getByRole('list', { name: 'Effects' });
	const drawnOrder = () => tasks.locator('.bd-layer').evaluateAll((ls) => ls.map((l) => l.firstElementChild?.className.match(/rain-wrap|bg-gradient|grid-wrap/)?.[0]));

	await addEffect(page, 'Rain');
	// Sparse unless set, as rain has always been drawn; a new layer opens on its settings.
	const drops = () => tasks.locator('canvas.rain-wrap').evaluateAll((cs) => cs.map((c) => Number((c as HTMLElement).dataset.drops)).reduce((a, b) => a + b, 0));
	await expect.poll(drops).toBe(12);
	await layers.getByRole('combobox', { name: /^Amount: / }).click();
	await page.getByRole('option', { name: 'Dense', exact: true }).click();
	await expect.poll(drops).toBe(50);

	// Another over it, and the same effect twice, each with its own.
	await addEffect(page, 'Gradient');
	await layers.getByRole('listitem', { name: 'Gradient' }).getByRole('combobox', { name: /^Direction: / }).click();
	await page.getByRole('option', { name: '← Left', exact: true }).click();
	await expect(tasks.locator('.bg-gradient')).toHaveClass(/gradient-direction-270/);
	await addEffect(page, 'Rain');
	await expect.poll(drops).toBe(62);
	// Listed top first, drawn bottom first.
	await expect(layers.getByRole('listitem')).toHaveText([/Rain/, /Gradient/, /Rain/]);
	await expect.poll(drawnOrder).toEqual(['rain-wrap', 'bg-gradient', 'rain-wrap']);

	// The gradient dragged under everything: onto the lower half of the last row's head.
	const last = layers.getByRole('listitem').last().getByRole('button', { name: 'Rain', exact: true });
	const box = (await last.boundingBox())!;
	const grip = layers.getByRole('button', { name: 'Move Gradient', exact: true });
	await grip.dragTo(last, { targetPosition: { x: 10, y: box.height - 2 } });
	await expect.poll(drawnOrder).toEqual(['bg-gradient', 'rain-wrap', 'rain-wrap']);

	// Moved a place by keys on its grip, and by its row's right-click (B91).
	await grip.focus();
	await page.keyboard.press('ArrowUp');
	await expect.poll(drawnOrder).toEqual(['rain-wrap', 'bg-gradient', 'rain-wrap']);
	await expect(grip).toBeFocused();
	await page.keyboard.press('ArrowUp');
	await page.keyboard.press('ArrowUp');
	await expect.poll(drawnOrder).toEqual(['rain-wrap', 'rain-wrap', 'bg-gradient']);
	await layers.getByRole('button', { name: 'Gradient', exact: true }).click({ button: 'right' });
	await expect(page.getByRole('menuitem', { name: /Move Up/ })).toBeDisabled();
	await page.getByRole('menuitem', { name: /Move Down/ }).click();
	await expect.poll(drawnOrder).toEqual(['rain-wrap', 'bg-gradient', 'rain-wrap']);
	await grip.click();
	await page.getByRole('menuitem', { name: /Move Down/ }).click();
	await expect.poll(drawnOrder).toEqual(['bg-gradient', 'rain-wrap', 'rain-wrap']);

	// The top one removed; the rest kept with the layout, a moment after they change.
	await page.getByRole('button', { name: 'Remove Rain' }).first().click();
	await expect.poll(drops).toBe(50);
	await expect.poll(async () => {
		const layout = JSON.stringify(await (await request.get('/api/layout')).json());
		const kept = JSON.parse(layout.match(/"layers":(\[[^\]]*\])/)?.[1] ?? 'null') as { effect: string }[] | null;
		return kept?.map(({ id: _id, ...l }: { id?: string; effect: string }) => l);
	}).toEqual([{ effect: 'gradient', direction: '270' }, { effect: 'rain', amount: 'dense' }]);
});

test('effects stop while out of sight, and under Reduce Motion, the system\'s or Preferences\' (de15)', async ({ page, request }) => {
	await showEditor(page, 'Tasks');
	await page.getByRole('tab', { name: 'Editor Settings' }).click();
	const tasks = area(page, 'Tasks');
	await addEffect(page, 'Snow');
	// What the snow's canvas shows, summed: the same twice while it's still.
	const drawn = () => tasks.locator('canvas.snow-wrap').evaluate((c: HTMLCanvasElement) => {
		const d = c.getContext('2d')!.getImageData(0, 0, c.width, c.height).data;
		let n = 0;
		for (let i = 3; i < d.length; i += 4) n += d[i] * (i % 997);
		return n;
	});
	const still = async () => {
		const a = await drawn();
		await page.waitForTimeout(300);
		return a === (await drawn());
	};
	await expect.poll(drawn).toBeGreaterThan(0);
	expect(await still()).toBe(false);

	// The window hidden, as another tab in front does.
	const hide = (hidden: boolean) => page.evaluate((hidden) => {
		Object.defineProperty(document, 'hidden', { value: hidden, configurable: true });
		document.dispatchEvent(new Event('visibilitychange'));
	}, hidden);
	await hide(true);
	await expect(tasks.locator('.bd.is-paused')).toHaveCount(1);
	expect(await still()).toBe(true);
	await hide(false);
	await expect(tasks.locator('.bd.is-paused')).toHaveCount(0);
	expect(await still()).toBe(false);

	// Preferences' own Reduce Motion, kept with the layout.
	await menu(page, 'Edit', /^Preferences/);
	const prefs = page.getByRole('dialog');
	await prefs.getByRole('tab', { name: 'Interface', exact: true }).click();
	await prefs.locator('label').filter({ hasText: 'Reduce Motion' }).click();
	await expect(page.locator('html')).toHaveAttribute('data-motion', 'reduce');
	expect(await still()).toBe(true);
	await expect.poll(async () => JSON.stringify(await (await request.get('/api/layout')).json())).toContain('"reduce_motion":true');
	await page.keyboard.press('Escape');
	await page.reload();
	await expect(page.locator('html')).toHaveAttribute('data-motion', 'reduce');
	await menu(page, 'Edit', /^Preferences/);
	await page.getByRole('dialog').getByRole('tab', { name: 'Interface', exact: true }).click();
	await expect(page.getByRole('dialog').getByRole('checkbox', { name: 'Reduce Motion' })).toBeChecked();
	await page.getByRole('dialog').locator('label').filter({ hasText: 'Reduce Motion' }).click();
	await expect(page.locator('html')).not.toHaveAttribute('data-motion', 'reduce');

	// The system's, with Preferences' off.
	await page.emulateMedia({ reducedMotion: 'reduce' });
	await expect(page.locator('html')).toHaveAttribute('data-motion', 'reduce');
});

/** Type a number into a NumberField, as Enter on it does. */
async function typeNumber(page: Page, scope: ReturnType<Page['locator']>, label: string, value: string): Promise<void> {
	await scope.getByRole('slider', { name: label }).focus();
	await page.keyboard.press('Enter');
	await scope.getByRole('textbox', { name: label }).fill(value);
	await page.keyboard.press('Enter');
}

test("a chat's picture and its agent's have their own dim and blur (3ced)", async ({ page, request }) => {
	await picture(request, 'sea.png');
	const agent = (await (await request.get('/api/agents')).json()).agents[0];
	await request.put(`/api/agents/${agent.id}/pictures/background`, { data: { path: 'sea.png' } });
	await request.patch(`/api/agents/${agent.id}`, { data: { background_dim: 20 } });
	const made = await (await request.post('/api/chats', { data: { agent: agent.key, title: 'Sea' } })).json();

	await showEditor(page, 'Chat');
	const chat = area(page, 'Chat');
	await chat.getByRole('listbox', { name: 'Chats' }).getByText('Sea', { exact: true }).click();
	// The agent's picture, dimmed as the agent says rather than as the area does.
	await expect(chat.locator('.bd-picture')).toHaveAttribute('style', /\/api\/agents\//);
	await expect(chat.locator('.bd-dim')).toHaveAttribute('style', /opacity: 0\.2;/);

	// The chat's own picture has its own pair, set in the sidebar.
	await page.getByRole('toolbar', { name: 'Chat header' }).getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Chat details' });
	await sidebar.getByRole('button', { name: 'Choose', exact: true }).click();
	await pick(page, 'sea.png');
	await expect(chat.locator('.bd-picture')).toHaveAttribute('style', /\/api\/chats\//);
	await expect(chat.locator('.bd-dim')).toHaveAttribute('style', /opacity: 0\.5;/);
	await typeNumber(page, sidebar, 'Dim (%)', '80');
	await typeNumber(page, sidebar, 'Blur (px)', '6');
	await expect(chat.locator('.bd-dim')).toHaveAttribute('style', /opacity: 0\.8;/);
	await expect(chat.locator('.bd-picture')).toHaveAttribute('style', /blur\(6px\)/);
	const saved = async () => (await (await request.get(`/api/chats/${made.id}`)).json()) as { background_dim: number; background_blur: number };
	await expect.poll(async () => { const c = await saved(); return [c.background_dim, c.background_blur]; }).toEqual([80, 6]);
});
