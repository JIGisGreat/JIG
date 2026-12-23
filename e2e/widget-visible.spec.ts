/* A component's Visible (docs/editors/layout-editor/layout.md#visible): bound to a Switch, or to a
   Choice by Is, it's shown and hidden as the control changes, taking no room while hidden; Edit
   mode draws a hidden one marked, H and Alt+H hide and show; a published page's Switch and Choice
   show and hide by the site's script (docs/library/sites/forms.md#what-a-visitor-can-use) (E129).
   The component tree's eyes hide and show, a drag across them several as one step (E130). */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });
const by = (component: string, equals?: string) => ({ kind: 'control', component, ...(equals ? { equals } : {}) });
const text = (id: string, words: string, visible?: unknown) => ({ id, type: 'text', props: { text: s(words), ...(visible ? { visible } : {}) } });

/** A Switch and a Choice, and what each shows. */
const COMPONENTS = [
	{ id: 'sw', type: 'switch', props: { label: s('More') } },
	text('more', 'Shown by the switch', by('sw')),
	{ id: 'ch', type: 'choice', props: { label: s('Plan'), options: s('One, Two, Three'), value: s('One') } },
	text('two', 'Shown for Two', by('ch', 'Two')),
	text('off', 'Never shown', s(false)),
	text('end', 'After them')
];

async function showLayout(page: Page, name: string): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name }).click();
}

async function editMode(page: Page, on: boolean): Promise<void> {
	await expect(page.locator('.wv [data-wc="end"]')).toBeVisible();
	const now = (await page.locator('.wn.is-edit').count()) > 0;
	if (now !== on) await page.getByRole('toolbar', { name: 'Layout Editor header' }).getByRole('button', { name: 'Edit', exact: true }).click();
	await expect(page.locator('.wn.is-edit').first()).toBeVisible({ visible: on });
}

test('a Switch and a Choice show and hide what their Visible is bound to; Edit mode marks the hidden (E129)', async ({ page }) => {
	await page.request.post('/api/layouts', { data: { name: 'Shows', components: COMPONENTS } });
	await showLayout(page, 'Shows');
	await editMode(page, false);
	const canvas = page.locator('.wv').first();
	const at = (id: string) => canvas.locator(`[data-wc="${id}"]`);

	// Hidden takes no room: none is drawn, so what's after closes up.
	await expect(at('end')).toBeVisible();
	await expect(at('more')).toHaveCount(0);
	await expect(at('two')).toHaveCount(0);
	await expect(at('off')).toHaveCount(0);

	await at('sw').getByText('More').click();
	await expect(at('more')).toHaveText('Shown by the switch');
	await at('ch').getByText('Two').click();
	await expect(at('two')).toHaveText('Shown for Two');
	await at('ch').getByText('Three').click();
	await expect(at('two')).toHaveCount(0);

	// Edit mode draws the hidden, faded and hatched, to be picked; its row has the eye that shows it.
	await editMode(page, true);
	await expect(at('off')).toHaveClass(/is-off/);
	await expect(at('two')).toHaveClass(/is-off/);
	await at('two').click();
	const panel = page.getByRole('combobox', { name: 'Is: Two' });
	await expect(panel).toBeVisible();

	// H hides the selected, Alt+H shows every one hidden by a value; one bound is left to its control.
	await at('end').click();
	await at('end').hover();
	await page.keyboard.press('h');
	await expect(at('end')).toHaveClass(/is-off/);
	await page.keyboard.press('Alt+h');
	await expect(at('end')).not.toHaveClass(/is-off/);
	await expect(at('off')).not.toHaveClass(/is-off/);
	await expect(at('two')).toHaveClass(/is-off/);
	await page.keyboard.press('Control+z');
	await expect(at('off')).toHaveClass(/is-off/);
});

test('the component tree’s eyes hide and show, a drag across several as one step; a bound one doesn’t toggle (E130)', async ({ page }) => {
	await page.request.post('/api/layouts', { data: { name: 'Eyes', components: COMPONENTS } });
	await showLayout(page, 'Eyes');
	await editMode(page, true);
	const canvas = page.locator('.wv').first();
	const at = (id: string) => canvas.locator(`[data-wc="${id}"]`);
	const tree = page.getByRole('tree', { name: 'Components' });
	const eye = (id: string) => tree.locator(`[data-component="${id}"]`).getByRole('button', { name: 'Visible' });

	// Every row typed so has an eye, pressed while it's shown; a bound one has none to press.
	await expect(eye('end')).toHaveAttribute('aria-pressed', 'true');
	await expect(eye('off')).toHaveAttribute('aria-pressed', 'false');
	await expect(tree.locator('[data-component="two"]').getByRole('button', { name: 'Visible' })).toHaveCount(0);
	await expect(tree.locator('[data-component="two"]').getByRole('img', { name: /Shown and hidden by what its Visible is bound to/ })).toBeVisible();

	// A click hides one, without selecting its row, and shows it again.
	await eye('end').click();
	await expect(at('end')).toHaveClass(/is-off/);
	await expect(tree.locator('[data-component="end"]')).toHaveAttribute('aria-selected', 'false');
	await eye('end').click();
	await expect(at('end')).not.toHaveClass(/is-off/);

	// A press dragged from one eye across others sets them all as the first, one undo step.
	const box = async (id: string) => (await eye(id).boundingBox())!;
	const from = await box('sw');
	const to = await box('end');
	await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
	await page.mouse.down();
	await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, { steps: 12 });
	await page.mouse.up();
	for (const id of ['sw', 'ch', 'end']) await expect(at(id)).toHaveClass(/is-off/);
	// The hidden one stays hidden, the bound ones are left to their controls, nothing was dragged.
	await expect(at('off')).toHaveClass(/is-off/);
	await expect(tree.getByRole('treeitem').first()).toHaveAttribute('data-component', 'sw');
	await page.locator('.wv').first().hover();
	await page.keyboard.press('Control+z');
	for (const id of ['sw', 'ch', 'end']) await expect(at(id)).not.toHaveClass(/is-off/);
});

test('a published page’s Switch and Choice show and hide what they’re bound to (E129)', async ({ page }) => {
	const made = await page.request.post('/api/layouts', { data: { type: 'page', name: 'Showing', components: COMPONENTS } });
	expect(made.ok(), await made.text()).toBe(true);
	const layout = ((await made.json()) as { key: string }).key;
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Shows' } })).json()) as { id: string; folder: string };
	const done = await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout, address: '/shows/' } });
	expect(done.ok(), await done.text()).toBe(true);
	// They work there, so neither is said to do nothing.
	expect(((await done.json()) as { still: string[] }).still).toEqual([]);

	await page.route('http://site.test/**', async (route) => {
		const path = new URL(route.request().url()).pathname;
		const file = `${site.folder}${path.endsWith('/') ? `${path}index.html` : path}`;
		const res = await page.request.get(`/api/files/raw?path=${encodeURIComponent(file)}`);
		await route.fulfill({ status: res.status(), body: await res.body(), contentType: res.headers()['content-type'] });
	});
	await page.goto('http://site.test/shows/');
	await expect(page.getByText('After them')).toBeVisible();
	await expect(page.getByText('Shown by the switch')).toBeHidden();
	await expect(page.getByText('Shown for Two')).toBeHidden();
	// Hidden by a value, it isn't in the page at all.
	expect(await page.content()).not.toContain('Never shown');

	await page.getByText('More').click();
	await expect(page.getByText('Shown by the switch')).toBeVisible();
	await expect(page.getByRole('switch').or(page.locator('input[type="checkbox"]')).first()).toBeChecked();
	await page.getByText('Two', { exact: true }).click();
	await expect(page.getByText('Shown for Two')).toBeVisible();
	await expect(page.locator('.radio-item.is-checked')).toHaveText('Two');
	await page.getByText('Three', { exact: true }).click();
	await expect(page.getByText('Shown for Two')).toBeHidden();
	await page.getByText('More').click();
	await expect(page.getByText('Shown by the switch')).toBeHidden();
});
