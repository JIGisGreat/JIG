/* A renamed Item Field followed (E141, E143,
   docs/editors/layout-editor/interface-and-bindings.md#renaming-an-item-field): a List's field
   renamed in the Layout tab renames it where a widget is shown and placed, one undo step, a
   template's in the Pages drawn in it, and another layout's unsaved draft. Screenshots go to
   `.scratch/e141/` when `E141_SHOTS` is set. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });
const shots = process.env.E141_SHOTS ? '.scratch/e141' : '';
const FIELDS = [{ name: 'Label', kind: 'text' }, { name: 'Link', kind: 'link' }];
const MENU = [{ Label: 'About', Link: 'https://example.org/about/' }];
const TITLED = [{ Title: 'About', Link: 'https://example.org/about/' }];

async function made(page: Page, path: string, data: Record<string, unknown>): Promise<string> {
	const res = await page.request.post(path, { data });
	expect(res.ok(), await res.text()).toBe(true);
	return ((await res.json()) as { key: string }).key;
}

type Doc = { parameters: { default: unknown; fields?: { name: string }[] }[]; components: { id: string; params?: Record<string, { value?: unknown }>; props?: Record<string, { field?: string }> }[] };
const get = async (page: Page, path: string) => (await (await page.request.get(path)).json()) as Doc & { placements: { values: Record<string, unknown> }[] };
const layout = (page: Page, key: string) => get(page, `/api/layouts/${encodeURIComponent(key)}`);

/** The Layout tab's List parameter's field `from` renamed `to`, as typed. */
async function rename(page: Page, from: string, to: string) {
	const tab = page.locator('.wp');
	await tab.getByText('Menu (List)', { exact: true }).click();
	const fields = tab.getByRole('group', { name: 'Item Fields' });
	await fields.getByRole('option', { name: new RegExp(`^${from}`) }).click();
	const name = fields.getByRole('textbox', { name: 'Name', exact: true });
	await name.fill(to);
	await name.press('Enter');
}

test('a renamed Item Field follows into placed widgets and Pages, one undo step (E141)', async ({ page }) => {
	const menuParam = { id: 'menu', name: 'Menu', type: 'list', default: MENU, fields: FIELDS };
	const nav = { id: 'nav', type: 'linklist', props: { items: { kind: 'param', param: 'menu' } } };
	const rep = { id: 'rep', type: 'repeat', props: { items: { kind: 'param', param: 'menu' } } };
	const each = { id: 'each', type: 'text', parent: 'rep', props: { text: { kind: 'item', field: 'Label' } } };
	const header = await made(page, '/api/layouts', { type: 'widget', name: 'Header', parameters: [menuParam], components: [nav, rep, each] });
	const head = { id: 'head', type: 'widget', widget: header, params: { menu: s(MENU) } };
	const slot = { id: 'slot', type: 'slot', props: { name: s('Content') } };
	const site = await made(page, '/api/layouts', { type: 'web_template', name: 'Site Template', parameters: [menuParam], components: [head, slot] });
	const home = await made(page, '/api/layouts', { type: 'page', name: 'Home', template: site, parameters: [{ id: 'm', name: 'Menu', type: 'list', default: MENU }] });
	const board = await made(page, '/api/dashboards', { name: 'Board', placements: [{ id: 'p1', source: header, values: { menu: MENU } }] });

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	const open = async (name: string) => {
		await page.getByRole('button', { name: 'Browse layouts' }).click();
		await page.getByRole('menuitem', { name, exact: true }).click();
		await sidebar.getByRole('tab', { name: 'Layout', exact: true }).click();
	};

	// The widget's field renamed: where the template shows it, and its placement, follow.
	await open('Header');
	const unsaved = page.getByRole('toolbar', { name: 'Layout Editor header' }).getByRole('img', { name: 'Unsaved changes' });
	await expect(unsaved).toHaveCount(0);
	const drawn = page.getByText('About', { exact: true });
	await expect(drawn).not.toHaveCount(0);
	const before = await drawn.count();
	await rename(page, 'Label', 'Title');
	const shown = async () => {
		const [w, t, d] = await Promise.all([layout(page, header), layout(page, site), get(page, `/api/dashboards/${board.split(':')[1]}`)]);
		return [w.parameters[0].fields?.map((f) => f.name), w.parameters[0].default, t.components.find((c) => c.id === 'head')?.params?.menu.value, d.placements[0].values.menu];
	};
	const bound = async () => (await layout(page, header)).components.find((c) => c.id === 'each')?.props?.text.field;
	await expect.poll(shown).toEqual([['Title', 'Link'], TITLED, TITLED, TITLED]);
	await expect(page.locator('.wp').getByRole('group', { name: 'Item Fields' }).getByRole('option')).toHaveText(['Title (Text)', 'Link (Link)']);
	// The Repeat's Text bound to the item's field follows, and still draws it as it did.
	await expect.poll(bound).toBe('Title');
	await expect(drawn).toHaveCount(before);
	if (shots) await page.screenshot({ path: `${shots}/field-renamed.png` });
	// Not unsaved: the rename was saved, everywhere at once.
	await expect(unsaved).toHaveCount(0);

	// One undo puts every one back.
	await page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: /^Undo Rename Field/ }).click();
	await expect.poll(shown).toEqual([['Label', 'Link'], MENU, MENU, MENU]);
	await expect.poll(bound).toBe('Label');

	// A template's field renamed: the Page drawn in it follows.
	await open('Site Template');
	await rename(page, 'Label', 'Title');
	await expect.poll(async () => (await layout(page, home)).parameters[0].default).toEqual(TITLED);
	await expect.poll(async () => (await layout(page, site)).parameters[0].default).toEqual(TITLED);
	if (shots) await page.screenshot({ path: `${shots}/template-field-renamed.png` });
});

test('a layout with unsaved changes keeps the rename in its draft, its Item bindings too, once saved (E141)', async ({ page }) => {
	const menuParam = { id: 'menu', name: 'Menu', type: 'list', default: MENU, fields: FIELDS };
	const rep = { id: 'rep', type: 'repeat', props: { items: { kind: 'param', param: 'menu' } } };
	const each = { id: 'each', type: 'text', parent: 'rep', props: { text: { kind: 'item', field: 'Label' } } };
	const header = await made(page, '/api/layouts', { type: 'widget', name: 'Header Draft', parameters: [menuParam], components: [rep, each] });

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Header Draft', exact: true }).click();
	await sidebar.getByRole('tab', { name: 'Layout', exact: true }).click();
	// An unrelated change, unsaved.
	const unsaved = page.getByRole('toolbar', { name: 'Layout Editor header' }).getByRole('img', { name: 'Unsaved changes' });
	await sidebar.getByRole('textbox', { name: 'Description' }).fill('A header');
	await sidebar.getByRole('textbox', { name: 'Description' }).press('Tab');
	await expect(unsaved).toHaveCount(1);
	await rename(page, 'Label', 'Title');
	// Saved with the rename: its binding is the new name, not the old one the draft held.
	await page.getByRole('toolbar', { name: 'Layout Editor header' }).hover();
	await page.keyboard.press('Control+s');
	const bound = async () => (await layout(page, header)).components.find((c) => c.id === 'each')?.props?.text.field;
	await expect(unsaved).toHaveCount(0);
	await expect.poll(bound).toBe('Title');
	expect(((await layout(page, header)) as unknown as { description: string }).description).toBe('A header');
	await page.reload();
	expect(await bound()).toBe('Title');
	expect((await layout(page, header)).parameters[0].fields?.map((f) => f.name)).toEqual(['Title', 'Link']);
});

test("another layout's unsaved draft follows the rename, so saving it keeps the new name (E143)", async ({ page }) => {
	const menuParam = { id: 'menu', name: 'Menu', type: 'list', default: MENU, fields: FIELDS };
	const header = await made(page, '/api/layouts', { type: 'widget', name: 'Header', parameters: [menuParam] });
	const head = { id: 'head', type: 'widget', widget: header, params: { menu: s(MENU) } };
	const holder = await made(page, '/api/layouts', { type: 'widget', name: 'Holder', components: [head] });

	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	const open = async (name: string) => {
		await page.getByRole('button', { name: 'Browse layouts' }).click();
		await page.getByRole('menuitem', { name, exact: true }).click();
		await sidebar.getByRole('tab', { name: 'Layout', exact: true }).click();
	};
	const unsaved = page.getByRole('toolbar', { name: 'Layout Editor header' }).getByRole('img', { name: 'Unsaved changes' });

	// The holder changed and left unsaved, then the header's field renamed.
	await open('Holder');
	await sidebar.getByRole('textbox', { name: 'Description' }).fill('Holds the header');
	await sidebar.getByRole('textbox', { name: 'Description' }).press('Tab');
	await expect(unsaved).toHaveCount(1);
	await open('Header');
	await rename(page, 'Label', 'Title');
	const given = async () => (await layout(page, holder)).components.find((c) => c.id === 'head')?.params?.menu.value;
	await expect.poll(given).toEqual(TITLED);

	// The holder saved: its own change, and the rename it took, not the old name over it.
	await open('Holder unsaved');
	await expect(unsaved).toHaveCount(1);
	await page.getByRole('toolbar', { name: 'Layout Editor header' }).hover();
	await page.keyboard.press('Control+s');
	await expect(unsaved).toHaveCount(0);
	const saved = (await layout(page, holder)) as Doc & { description: string };
	expect(saved.description).toBe('Holds the header');
	expect(saved.components.find((c) => c.id === 'head')?.params?.menu.value).toEqual(TITLED);
});
