/* Icons' colours (docs/editors/window/forms.md#icons): the Icon dialog shows the icon in its colour
   and keeps both only on Done; a workspace's tab and a group's instances draw it, a group's only
   where it stands out on the header (E45), in the theme shown (B43). */

import { expect, openLayout, test } from './fixtures.ts';
import type { APIRequestContext, Locator, Page } from '@playwright/test';

const ink = (l: Locator) => l.evaluate((el) => getComputedStyle(el).color);

/** A CSS colour as the page resolves it (a token's value). */
const resolved = (page: Page, css: string) =>
	page.evaluate((css) => {
		const probe = document.createElement('span');
		probe.style.color = css;
		document.body.appendChild(probe);
		const out = getComputedStyle(probe).color;
		probe.remove();
		return out;
	}, css);

const savedLayout = async (request: APIRequestContext) =>
	((await (await request.get('/api/layout')).json()).workspaces ?? []) as { name: string; icon?: string; icon_colour?: string }[];

test('a workspace’s icon takes a colour, kept on Done (E45)', async ({ page, request }) => {
	await openLayout(page);
	const layout = page.getByRole('tab', { name: 'Layout' });
	const open = async () => {
		await layout.click({ button: 'right' });
		await page.getByRole('menuitem', { name: 'Icon…' }).click();
		return page.getByRole('dialog', { name: 'Icon for “Layout”' });
	};

	// Cancel keeps neither.
	let dialog = await open();
	const before = (await savedLayout(request)).find((w) => w.name === 'Layout')?.icon;
	await dialog.getByRole('searchbox', { name: 'Search icons' }).fill('rocket');
	await dialog.getByRole('option', { name: 'rocket', exact: true }).click();
	await expect(dialog.getByRole('img', { name: 'Preview: rocket' })).toBeVisible();
	await dialog.getByRole('button', { name: 'Cancel' }).click();
	await expect(dialog).toHaveCount(0);
	expect((await savedLayout(request)).find((w) => w.name === 'Layout')?.icon).toBe(before);

	// The preview is drawn in the colour chosen, and Done keeps both.
	dialog = await open();
	await dialog.getByRole('searchbox', { name: 'Search icons' }).fill('rocket');
	await dialog.getByRole('option', { name: 'rocket', exact: true }).click();
	await dialog.getByRole('combobox', { name: 'Colour' }).click();
	await page.getByRole('option', { name: 'Accent' }).click();
	const accent = await resolved(page, 'var(--colour-accent)');
	expect(await ink(dialog.getByRole('img', { name: 'Preview: rocket' }).locator('svg'))).toBe(accent);
	// The swatch beside the field is the whole button, with no box round it.
	const swatch = (await dialog.getByLabel('Choose a colour of your own', { exact: true }).boundingBox())!;
	const button = (await dialog.getByRole('button', { name: 'Choose a colour of your own' }).boundingBox())!;
	expect([button.width, button.height]).toEqual([swatch.width, swatch.height]);
	await dialog.getByRole('button', { name: 'Done' }).click();
	await expect.poll(async () => (await savedLayout(request)).find((w) => w.name === 'Layout')).toMatchObject({ icon: 'lucide:rocket', icon_colour: 'accent' });
	expect(await ink(layout.locator('.tb-icon svg'))).toBe(accent);
});

test('a group’s icon colour shows on its header only where it stands out (E45)', async ({ page, request }) => {
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	const empty = (name: string) => ({
		name,
		icon: 'lucide:rocket',
		interface: { inputs: [], outputs: [] },
		nodes: [{ id: 'out', type: 'core.group_output', position: [0, 0] }],
		links: []
	});
	doc.groups.bright = empty('Bright');
	doc.groups.hidden = empty('Hidden');
	doc.groups[doc.root].nodes = [
		{ id: 'b', type: 'core.group', group: 'bright', position: [-400, 0] },
		{ id: 'h', type: 'core.group', group: 'hidden', position: [-400, 200] },
		{ id: 'out', type: 'core.group_output', position: [200, 0] }
	];
	doc.groups[doc.root].links = [];
	const put = async () => expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await put();
	await openLayout(page);

	// The header's colour, as the page paints it.
	const header = (name: string) => page.locator('.svelte-flow__node').filter({ hasText: name }).locator('.gn-header');
	const bg = await header('Hidden').evaluate((el) => {
		const c = document.createElement('canvas').getContext('2d')!;
		c.fillStyle = getComputedStyle(el).backgroundColor;
		c.fillRect(0, 0, 1, 1);
		return '#' + [...c.getImageData(0, 0, 1, 1).data].slice(0, 3).map((b) => b.toString(16).padStart(2, '0')).join('');
	});
	// WCAG's relative luminance: black reads better on it than white past 0.179.
	const [r, g, b] = bg.slice(1).match(/../g)!.map((h) => parseInt(h, 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
	const light = 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.179;
	// Black or white, whichever stands out; and the header's own colour, which can't.
	doc.groups.bright.icon_colour = light ? '#000000' : '#ffffff';
	doc.groups.hidden.icon_colour = bg;
	await put();
	await openLayout(page);

	await expect.poll(() => ink(header('Bright').locator('.gn-icon svg'))).toBe(light ? 'rgb(0, 0, 0)' : 'rgb(255, 255, 255)');
	expect(await ink(header('Hidden').locator('.gn-icon svg'))).toBe(await ink(header('Hidden')));
});

test('a group’s icon is checked again when the System theme changes with the OS (B43)', async ({ page, request }) => {
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	doc.groups.g = { name: 'Grp', icon: 'lucide:rocket', interface: { inputs: [], outputs: [] }, nodes: [{ id: 'out', type: 'core.group_output', position: [0, 0] }], links: [] };
	doc.groups[doc.root].nodes = [{ id: 'g', type: 'core.group', group: 'g', position: [-400, 0] }, { id: 'out', type: 'core.group_output', position: [200, 0] }];
	doc.groups[doc.root].links = [];
	const put = async () => expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await put();
	await page.emulateMedia({ colorScheme: 'light' });
	await openLayout(page);
	const header = page.locator('.svelte-flow__node').filter({ hasText: 'Grp' }).locator('.gn-header');
	const luminance = () => header.evaluate((el) => {
		const c = document.createElement('canvas').getContext('2d')!;
		c.fillStyle = getComputedStyle(el).backgroundColor;
		c.fillRect(0, 0, 1, 1);
		const [r, g, b] = [...c.getImageData(0, 0, 1, 1).data].slice(0, 3).map((v) => v / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
		return 0.2126 * r + 0.7152 * g + 0.0722 * b;
	});
	const light = await luminance();
	await page.emulateMedia({ colorScheme: 'dark' });
	await expect.poll(luminance).not.toBe(light);
	const dark = await luminance();
	// A grey that's under 3:1 on the light theme's header and over it on the dark one's.
	const contrast = (a: number, b: number) => (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
	const grey = Array.from({ length: 256 }, (_, v) => v).find((v) => {
		const c = v / 255;
		const l = c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
		return contrast(l, light) < 2.8 && contrast(l, dark) > 3.2;
	})!;
	expect(grey).toBeDefined();
	const hex = grey.toString(16).padStart(2, '0');
	doc.groups.g.icon_colour = `#${hex}${hex}${hex}`;
	await put();
	await page.emulateMedia({ colorScheme: 'light' });
	await openLayout(page);
	const icon = header.locator('.gn-icon svg');
	await expect.poll(async () => (await ink(icon)) === (await ink(header))).toBe(true);

	// The OS goes dark, and the icon stands out in its own colour.
	await page.emulateMedia({ colorScheme: 'dark' });
	await expect.poll(() => ink(icon)).toBe(`rgb(${grey}, ${grey}, ${grey})`);
});

test('a task list’s icon and its colour show in its row, its tasks’ and the List select (E46)', async ({ page, request }) => {
	const work = await (await request.post('/api/task-lists', { data: { name: 'Work' } })).json();
	await request.post('/api/tasks', { data: { title: 'Report', list: work.id } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Tasks header' });
	const row = page.locator('.tl-row').filter({ hasText: 'Work' });

	// From the list's right-click; Default Icon is the list's own.
	await row.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Icon…' }).click();
	let dialog = page.getByRole('dialog', { name: 'Icon for “Work”' });
	await expect(dialog.getByRole('img', { name: 'Preview: list' })).toBeVisible();
	await dialog.getByRole('searchbox', { name: 'Search icons' }).fill('briefcase');
	await dialog.getByRole('option', { name: 'briefcase', exact: true }).click();
	await dialog.getByRole('combobox', { name: 'Colour' }).click();
	await page.getByRole('option', { name: 'Accent' }).click();
	await dialog.getByRole('button', { name: 'Done' }).click();
	const saved = async () => ((await (await request.get('/api/tasks')).json()).lists as { id: string; icon?: string; icon_colour?: string }[]).find((l) => l.id === work.id);
	await expect.poll(saved).toMatchObject({ icon: 'lucide:briefcase', icon_colour: 'accent' });

	const accent = await resolved(page, 'var(--colour-accent)');
	await expect.poll(() => ink(row.locator('svg').first())).toBe(accent);
	// All Lists names each task's list with its icon, and the sidebar's List select shows it.
	await page.locator('.tl-row').filter({ hasText: 'All Lists' }).click();
	const task = page.getByText('Report', { exact: true });
	await task.click();
	expect(await ink(page.locator('.tr-meta').filter({ hasText: 'Work' }).locator('svg'))).toBe(accent);
	expect(await ink(page.getByRole('combobox', { name: 'List: Work' }).locator('svg').first())).toBe(accent);

	// From the List menu, Default Icon takes it away again.
	await row.click();
	await header.getByRole('button', { name: 'List', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Icon…' }).click();
	dialog = page.getByRole('dialog', { name: 'Icon for “Work”' });
	await dialog.getByRole('button', { name: 'Default Icon' }).click();
	await expect(dialog.getByRole('img', { name: 'Preview: list' })).toBeVisible();
	await dialog.getByRole('button', { name: 'Done' }).click();
	await expect.poll(async () => (await saved())?.icon ?? null).toBeNull();
});

test('a task’s icon shows before its title in its row, its card and the Task editor (E47)', async ({ page, request }) => {
	const pack = await (await request.post('/api/tasks', { data: { title: 'Pack' } })).json();
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Tasks', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Tasks header' });
	const row = page.locator('.tr-row').filter({ hasText: 'Pack' });
	// None until one's chosen: not its list's.
	await expect(row.locator('.tr-own')).toHaveCount(0);

	// From the task's right-click.
	await row.click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Icon…' }).click();
	let dialog = page.getByRole('dialog', { name: 'Icon for “Pack”' });
	await dialog.getByRole('searchbox', { name: 'Search icons' }).fill('plane');
	await dialog.getByRole('option', { name: 'plane', exact: true }).click();
	await dialog.getByRole('combobox', { name: 'Colour' }).click();
	await page.getByRole('option', { name: 'Accent' }).click();
	await dialog.getByRole('button', { name: 'Done' }).click();
	const saved = async () => (await (await request.get(`/api/tasks/${pack.id}`)).json()) as { icon: string | null; icon_colour: string | null };
	await expect.poll(saved).toMatchObject({ icon: 'lucide:plane', icon_colour: 'accent' });

	const accent = await resolved(page, 'var(--colour-accent)');
	await expect.poll(() => ink(row.locator('.tr-own svg'))).toBe(accent);
	// On the board, before the card's title.
	await header.getByRole('button', { name: 'View', exact: true }).click();
	await page.getByRole('menuitem', { name: 'As a Board' }).click();
	const card = page.locator('.kc-root').filter({ hasText: 'Pack' });
	expect(await ink(card.locator('.kc-icon svg'))).toBe(accent);

	// The sidebar's Icon field opens the same dialog; No Icon takes it away.
	await card.click();
	await page.getByRole('button', { name: 'Icon', exact: true }).click();
	dialog = page.getByRole('dialog', { name: 'Icon for “Pack”' });
	await dialog.getByRole('button', { name: 'No Icon' }).click();
	await dialog.getByRole('button', { name: 'Done' }).click();
	await expect.poll(async () => (await saved()).icon).toBeNull();
	await expect(card.locator('.kc-icon')).toHaveCount(0);
});
