/* The Theme Editor (docs/editors/theme-editor.md): a built-in theme read only until it's
   duplicated, the gallery drawn in the theme edited and the side picked, whatever the window's,
   each change an undo step. */

import { expect, openLayout, test, undoable, type Page } from './fixtures.ts';

const header = (page: Page) => page.getByRole('toolbar', { name: 'Theme Editor header' });
/** Show the theme's light or dark side. */
const side = (page: Page, name: string) => header(page).getByRole('radio', { name }).locator('..').click();
/** A variable as the gallery draws it. */
const drawn = (page: Page, name: string) =>
	page.evaluate((n) => getComputedStyle(document.querySelector('.tg')!).getPropertyValue(n).trim(), name);

interface Theme {
	id: string;
	name: string;
	palettes: Record<string, string>;
	light: Record<string, string>;
	dark: Record<string, string>;
	tokens: Record<string, unknown>;
}

test('the Theme Editor draws a theme on either side, a built-in one read only until duplicated, each change an undo step (268d)', async ({ page, request }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Theme Editor', exact: true }).click();

	// The window's theme, JIG Default, read only.
	const sidebar = page.locator('.tf');
	await expect(sidebar.getByText('JIG’s own themes are read only.')).toBeVisible();
	await expect(sidebar.getByRole('combobox', { name: 'Primary: palette' })).toBeDisabled();

	// The side picked, whatever the window's.
	await side(page, 'Dark');
	await expect.poll(() => drawn(page, 'color-scheme')).toBe('dark');
	const dark_ground = await drawn(page, '--colour-bg-base');
	await side(page, 'Light');
	await expect.poll(() => drawn(page, '--colour-bg-base')).not.toBe(dark_ground);

	await sidebar.getByRole('button', { name: 'Duplicate' }).click();
	await expect(header(page).getByRole('textbox', { name: 'Theme name' })).toHaveValue('JIG Default Copy');
	const copy = async () =>
		((await (await request.get('/api/themes')).json()).themes as Theme[]).find((x) => x.name === 'JIG Default Copy');
	await expect.poll(copy).toBeTruthy();

	// A palette: drawn in the gallery, saved, the window's own left as it is.
	const blue = await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--primitive-primary-500').trim());
	await sidebar.getByRole('combobox', { name: 'Primary: palette' }).click();
	await page.getByRole('option', { name: 'Teal', exact: true }).click();
	const teal = await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--primitive-teal-500').trim());
	await expect.poll(() => drawn(page, '--primitive-primary-500')).toBe(teal);
	await expect.poll(async () => (await copy())?.palettes).toEqual({ primary: 'teal' });
	expect(await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--primitive-primary-500').trim())).toBe(blue);

	// A colour, on the dark side, as a shade of another palette.
	await side(page, 'Dark');
	await sidebar.getByText('Background', { exact: true }).click();
	await sidebar.getByRole('combobox', { name: 'Base: palette' }).click();
	await page.getByRole('option', { name: 'Slate', exact: true }).click();
	await expect.poll(async () => (await copy())?.dark).toEqual({ 'bg-base': 'slate-950' });

	// Undone, one step each.
	await undoable(page, 'Set Base');
	await page.locator('.tg').hover();
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await copy())?.dark).toEqual({});
	await undoable(page, 'Set Primary');
	await page.locator('.tg').hover();
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await copy())?.palettes).toEqual({});
	await expect.poll(() => drawn(page, '--primitive-primary-500')).toBe(blue);
});

test("a kind of control is picked in the gallery, its colours following the theme's own until set (268d)", async ({ page, request }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Theme Editor', exact: true }).click();
	const sidebar = page.locator('.tf');
	await sidebar.getByRole('button', { name: 'Duplicate' }).click();
	await expect(header(page).getByRole('textbox', { name: 'Theme name' })).toHaveValue('JIG Default Copy');
	await side(page, 'Light');
	const copy = async () =>
		((await (await request.get('/api/themes')).json()).themes as Theme[]).find((x) => x.name === 'JIG Default Copy');

	// Clicking an outline button opens Buttons; a field, Text Fields, closing Buttons.
	const gallery = page.locator('.tg');
	await gallery.locator('[data-kind="button"]').getByRole('button', { name: 'Button', exact: true }).click();
	await expect(sidebar.locator('[data-key="button-inner"]')).toBeVisible();
	await expect(gallery.locator('.tg-kind.is-picked[data-kind="button"]').first()).toBeAttached();
	await gallery.locator('[data-kind="field"]').getByRole('textbox', { name: 'A field', exact: true }).click();
	await expect(sidebar.locator('[data-key="field-inner"]')).toBeVisible();
	await expect(sidebar.locator('[data-key="button-inner"]')).toHaveCount(0);
	// A switch, Switches (268d, F29e2): drawn in its kind's colour.
	await gallery.locator('[data-kind="switch"]').getByText('A switch', { exact: true }).click();
	await expect(sidebar.locator('[data-key="switch-inner-selected"]')).toBeVisible();
	await expect(sidebar.locator('[data-key="field-inner"]')).toHaveCount(0);
	// A menu's item, Menu Items (F29e3); a scroll bar, Scroll Bars, which have no roundness.
	await gallery.locator('[data-kind="menu-item"]').getByText('Pointed at', { exact: true }).click();
	await expect(sidebar.locator('[data-key="menu-item-inner-selected"]')).toBeVisible();
	await gallery.locator('[data-kind="scrollbar"]').getByText('Line 1', { exact: true }).click();
	await expect(sidebar.locator('[data-key="scrollbar-item"]')).toBeVisible();
	await expect(sidebar.locator('[data-key="scrollbar-roundness"]')).toHaveCount(0);
	// Whatever else is clicked opens the colours it's drawn in: a message, Feedback; a chart, Ratings and Charts.
	await gallery.getByText('Something worth knowing.', { exact: true }).click();
	await expect(sidebar.locator('[data-key="feedback-info-subtle"]')).toBeVisible();
	await expect(gallery.locator('.tg-kind.is-picked[data-group="feedback"]').first()).toBeAttached();
	await gallery.locator('[data-group="charts"]').locator('.tg-scale').click();
	await expect(sidebar.locator('[data-key="chart-low"]')).toBeVisible();
	await expect(sidebar.locator('[data-key="feedback-info-subtle"]')).toHaveCount(0);
	await gallery.locator('[data-kind="field"]').getByRole('textbox', { name: 'A field', exact: true }).click();

	// A field's Inner follows Surface by JIG Default's; set to follow Base, it's drawn as Base is.
	await expect.poll(async () => (await drawn(page, '--colour-field-inner')) === (await drawn(page, '--colour-bg-surface'))).toBe(true);
	await sidebar.getByRole('combobox', { name: 'Inner: colour followed' }).click();
	await page.getByRole('option', { name: 'Base', exact: true }).click();
	await expect.poll(async () => (await copy())?.light).toEqual({ 'field-inner': '@bg-base' });
	const looks = () =>
		page.evaluate(() => {
			const field = document.querySelector('.tg [data-kind="field"] input')!;
			const probe = document.createElement('div');
			probe.style.background = 'var(--colour-bg-base)';
			document.querySelector('.tg')!.append(probe);
			const want = getComputedStyle(probe).backgroundColor;
			probe.remove();
			return getComputedStyle(field).backgroundColor === want;
		});
	await expect.poll(looks).toBe(true);

	// Its roundness, a token, the same on both sides.
	const round = sidebar.locator('[data-key="field-roundness"]');
	await round.getByRole('slider').focus();
	await page.keyboard.press('Enter');
	await round.getByRole('textbox').fill('2');
	await page.keyboard.press('Enter');
	await expect.poll(async () => (await copy())?.tokens).toEqual({ 'field-roundness': 2 });
});

test('a change still settling is made in its own theme when another is opened (268d)', async ({ page, request }) => {
	const make = async (name: string) => ((await (await request.post('/api/themes', { data: { name } })).json()) as { key: string }).key;
	const [first, second] = [await make('First'), await make('Second')];
	const get = async (key: string) => ((await (await request.get(`/api/themes/${key.slice(6)}`)).json()) as Theme).palettes;
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Theme Editor', exact: true }).click();
	const open = (key: string) => page.evaluate(async (k) => (await import('/src/lib/editors/theme/theme-view.svelte.ts')).showTheme(k), key);
	await open(first);
	await expect(header(page).getByRole('textbox', { name: 'Theme name' })).toHaveValue('First');

	// Teal picked, and Second opened before it settles, as Preferences' Edit in Theme Editor does.
	await page.locator('.tf').getByRole('combobox', { name: 'Primary: palette' }).click();
	await page.getByRole('option', { name: 'Teal', exact: true }).click();
	await open(second);
	await expect(header(page).getByRole('textbox', { name: 'Theme name' })).toHaveValue('Second');
	await expect.poll(() => get(first)).toEqual({ primary: 'teal' });
	expect(await get(second)).toEqual({});
	const blue = await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--primitive-blue-500').trim());
	expect(await drawn(page, '--primitive-primary-500')).toBe(blue);
});

test('no built-in theme is warned about its contrast, on either side (H69)', async ({ page, request }) => {
	// A theme that is, to know the warnings are drawn before each built-in one's are counted.
	const made = (await (await request.post('/api/themes', { data: { name: 'Unreadable' } })).json()) as { key: string };
	const flat = { 'text-on-primary': 'primary-500' };
	expect((await request.patch(`/api/themes/${made.key.slice(6)}`, { data: { light: flat, dark: flat } })).ok()).toBe(true);
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Theme Editor', exact: true }).click();
	// Every section open, so every colour's warning is drawn.
	await page.evaluate(async () => {
		const { areasOf } = await import('/src/lib/app/open-editor.svelte.ts');
		const { themeSpace } = await import('/src/lib/editors/theme/theme-view.svelte.ts');
		const { COLOUR_GROUPS, CONTROL_GROUPS } = await import('/src/lib/editors/theme/theme-fields.ts');
		themeSpace(areasOf('theme')[0]).open = [...COLOUR_GROUPS, ...CONTROL_GROUPS].map((g) => g.id);
	});
	const show = (key: string) => page.evaluate(async (k) => (await import('/src/lib/editors/theme/theme-view.svelte.ts')).showTheme(k), key);
	const warnings = page.locator('.tf').getByRole('img', { name: 'Low contrast' });
	for (const id of ['jig-default', 'jig-classic', 'high-contrast', 'slate', 'warm'])
		for (const name of ['Light', 'Dark']) {
			await show(made.key);
			await side(page, name);
			await expect(warnings.first()).toBeVisible();
			await show(`theme:${id}`);
			await expect(header(page).getByRole('textbox', { name: 'Theme name' })).not.toHaveValue('Unreadable');
			await expect(warnings, `${id}, ${name}`).toHaveCount(0);
		}
});

test('the gallery’s cards keep their gap at any width, and its pie is centred (E98)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Theme Editor', exact: true }).click();
	await expect(page.locator('.tg')).toBeVisible();
	for (const width of [700, 1000, 1300, 1700]) {
		await page.setViewportSize({ width, height: 850 });
		const bad = await page.evaluate(() => {
			const g = document.querySelector('.tg')!;
			const gap = parseFloat(getComputedStyle(g).columnGap);
			const cards = [...g.querySelectorAll(':scope > section')].map((s) => s.getBoundingClientRect());
			// Side by side in a row, a card ends a gap before the next begins.
			return cards.flatMap((a, i) => cards.slice(i + 1).filter((c) => a.top < c.bottom && c.top < a.bottom && c.left >= a.left && c.left - a.right < gap - 1));
		});
		expect(bad, `at ${width}px`).toEqual([]);
	}
	const pie = await page.locator('.tg [data-kind="pie"] > *').boundingBox();
	const card = await page.locator('.tg [data-kind="pie"]').locator('xpath=ancestor::section[1]').boundingBox();
	expect(Math.abs(pie!.x + pie!.width / 2 - (card!.x + card!.width / 2))).toBeLessThan(2);
});
