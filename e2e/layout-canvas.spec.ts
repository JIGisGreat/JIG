/* Placing on a page (docs/editors/layout-editor/pages.md#placing-on-a-page): a fixed-size page
   drawn at its size in the Layout Editor, its components dragged, snapped, resized, nudged and
   aligned, each an undo step, its size from the Layout tab; and a Layout's pages over their
   templates (F28c). */

import { expect, openLayout, test } from './fixtures.ts';
import type { Page } from '@playwright/test';

const s = (value: unknown) => ({ kind: 'static', value });
type Box = { x: number; y: number; w: number; h: number };

async function showLayout(page: Page, name: string) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name }).click();
	await expect(page.locator('.pc-page')).toBeVisible();
}

/** The page's zoom, from its transform. */
const zoomOf = (page: Page) => page.locator('.pc-page').evaluate((el) => new DOMMatrix(getComputedStyle(el).transform).a);

/** Drag from the middle of `from` by `dx`, `dy` on screen, in steps. */
async function drag(page: Page, from: { x: number; y: number }, dx: number, dy: number, before?: () => Promise<void>) {
	await page.mouse.move(from.x, from.y);
	await page.mouse.down();
	for (let i = 1; i <= 8; i++) await page.mouse.move(from.x + (dx * i) / 8, from.y + (dy * i) / 8);
	await before?.();
	await page.mouse.up();
}

const near = (got: number, want: number) => expect(Math.abs(got - want)).toBeLessThanOrEqual(1);

test('places components on a page: dragged, snapped, resized, nudged and aligned (F28c)', async ({ page }) => {
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'page', name: 'Card', page: { w: 600, h: 400 },
			components: [
				{ id: 't', type: 'text', props: { text: s('Title') }, box: { x: 40, y: 40, w: 200, h: 60 } },
				{ id: 'u', type: 'badge', props: { text: s('New') }, box: { x: 40, y: 200, w: 100, h: 100 } }
			]
		}
	});
	const { id } = (await made.json()) as { id: string };
	await showLayout(page, 'Card');
	await expect(page.getByText('600 × 400 pixels')).toBeVisible();
	const z = await zoomOf(page);
	const at = async (cid: string) => {
		const b = (await page.locator(`.pc-box[data-root="${cid}"]`).boundingBox())!;
		return { x: b.x + b.width / 2, y: b.y + b.height / 2 };
	};
	const placed = async (cid: string): Promise<Box> =>
		page.locator(`.pc-box[data-root="${cid}"]`).evaluate((el) => {
			const st = (el as HTMLElement).style;
			return { x: parseFloat(st.left), y: parseFloat(st.top), w: parseFloat(st.width), h: parseFloat(st.height) };
		});

	// Dragged to within 2 of the page's centre, it snaps there, a guide showing it while dragged.
	await drag(page, await at('t'), 162 * z, 0, async () => expect(page.locator('.pc-guide').first()).toBeVisible());
	expect(await placed('t')).toEqual({ x: 200, y: 40, w: 200, h: 60 });
	await expect(page.locator('.pc-guide')).toHaveCount(0);

	// Selected, its handles resize it.
	await page.locator('[data-wc="u"]').click();
	await expect(page.locator('.pc-box[data-root="u"] .pc-handle')).toHaveCount(8);
	const corner = (await page.locator('.pc-box[data-root="u"] .pc-handle--se').boundingBox())!;
	await drag(page, { x: corner.x + corner.width / 2, y: corner.y + corner.height / 2 }, 30 * z, 20 * z);
	const sized = await placed('u');
	expect([sized.x, sized.y]).toEqual([40, 200]);
	near(sized.w, 130);
	near(sized.h, 120);

	// The arrow keys nudge it, a run of them one undo step.
	await page.mouse.move((await at('u')).x, (await at('u')).y + 400 * z);
	for (let i = 0; i < 3; i++) await page.keyboard.press('ArrowRight');
	await page.keyboard.press('Shift+ArrowDown');
	expect([(await placed('u')).x, (await placed('u')).y]).toEqual([43, 210]);
	// The step comes once the presses settle; the top bar's Edit undoes it.
	const edit = page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'Edit', exact: true });
	await expect(async () => {
		await edit.click();
		await page.getByRole('menuitem', { name: /^Undo Nudge\b/ }).click({ timeout: 250 });
	}).toPass();
	await expect.poll(async () => [(await placed('u')).x, (await placed('u')).y]).toEqual([40, 200]);

	// Both selected, Align Top lines them up with the higher.
	await page.locator('[data-wc="t"]').click();
	await page.locator('[data-wc="u"]').click({ modifiers: ['Shift'] });
	await page.locator('[data-wc="u"]').click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Align', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Align Top' }).click();
	await expect.poll(async () => (await placed('u')).y).toBe(40);

	// The Layout tab's Page Size.
	await page.getByRole('tab', { name: 'Layout', exact: true }).click();
	await page.getByRole('combobox', { name: 'Size: Custom' }).click();
	await page.getByRole('option', { name: /^Slides 16:9 \(1,?280 × 720\)$/ }).click();
	await expect(page.getByText(/^1,?280 × 720 pixels$/)).toBeVisible();

	await page.getByRole('button', { name: 'Save', exact: true }).first().click();
	await expect.poll(async () => ((await (await page.request.get(`/api/layouts/${id}`)).json()) as { page: unknown }).page).toEqual({ w: 1280, h: 720 });
	const got = (await (await page.request.get(`/api/layouts/${id}`)).json()) as { components: { id: string; box: Box }[] };
	expect(got.components.find((c) => c.id === 't')!.box).toEqual({ x: 200, y: 40, w: 200, h: 60 });
	expect(got.components.find((c) => c.id === 'u')!.box.y).toBe(40);
});

test('shows a Layout’s pages over their templates, and adds to the one shown (F28c)', async ({ page }) => {
	const post = async (data: unknown) => (await (await page.request.post('/api/layouts', { data })).json()) as { id: string; key: string };
	const tpl = await post({ type: 'page_template', name: 'Letterhead', page: { w: 600, h: 400 }, components: [{ id: 'h', type: 'text', props: { text: s('Letterhead') }, box: { x: 10, y: 10, w: 300, h: 40 } }] });
	const deck = await post({
		type: 'layout', name: 'Deck', page: { w: 600, h: 400 },
		pages: [
			{ id: 'p1', components: [{ id: 'a', type: 'text', props: { text: s('First') }, box: { x: 20, y: 100, w: 200, h: 40 } }] },
			{ id: 'p2', template: tpl.key, components: [{ id: 'b', type: 'text', props: { text: s('Second') }, box: { x: 20, y: 100, w: 200, h: 40 } }] }
		]
	});
	await showLayout(page, 'Deck');
	await expect(page.getByText(/^Page 1 of 2/)).toBeVisible();
	await expect(page.locator('.pc-page').getByText('First')).toBeVisible();
	await expect(page.locator('.pc-under')).toHaveCount(0);

	await page.getByRole('button', { name: 'Page After' }).click();
	await expect(page.getByText(/^Page 2 of 2/)).toBeVisible();
	await expect(page.locator('.pc-page').getByText('Second')).toBeVisible();
	await expect(page.locator('.pc-under').getByText('Letterhead')).toBeVisible();
	await expect(page.locator('.pc-page').getByText('First')).toHaveCount(0);

	// Added to the page shown, centred across and placed under the text it would cover.
	const sheet = (await page.locator('.pc-sheet').boundingBox())!;
	await page.mouse.move(sheet.x + 5, sheet.y + 5);
	await page.keyboard.press('Shift+A');
	await page.keyboard.type('Badge');
	await page.keyboard.press('Enter');
	await expect(page.locator('.pc-page > .pc-box')).toHaveCount(2);
	await page.getByRole('button', { name: 'Save', exact: true }).first().click();
	await expect.poll(async () => {
		const got = (await (await page.request.get(`/api/layouts/${deck.id}`)).json()) as { pages: { components: { box?: Box }[] }[] };
		return [got.pages[0].components.length, got.pages[1].components.length, got.pages[1].components[1]?.box];
	}).toEqual([1, 2, { x: 140, y: 156, w: 320, h: 160 }]);
});
