/* A look left to the theme (docs/editors/layout-editor/layout.md#the-themes-value): Theme named by
   what the theme gives it, and None as none at all (E131). */

import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

test('names what the theme gives, and None is none (E131)', async ({ page }) => {
	await page.request.post('/api/layouts', {
		data: {
			name: 'Themed',
			components: [
				{ id: 'k', type: 'card', props: { title: s('Left to the theme') } },
				{ id: 't', type: 'text', props: { text: s('Plain') } }
			]
		}
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Themed' }).click();

	const card = page.locator('[data-wc="k"] .card');
	const padding = await card.evaluate((el) => getComputedStyle(el).paddingTop);
	expect(padding).not.toBe('0px');

	// The card's own look, named by its step; the Text's box has no shadow of the theme's.
	const tree = page.getByRole('tree', { name: 'Components' });
	const sidebar = page.locator('.cp');
	await tree.getByRole('treeitem', { name: /^Card/ }).click();
	await expect(sidebar.getByRole('combobox', { name: 'Padding: SM (Theme)' })).toBeVisible();
	await expect(sidebar.getByRole('combobox', { name: /^Border: .+ \(Theme\)$/ })).toBeVisible();
	await expect(sidebar.getByRole('combobox', { name: /^Background: .+ \(Theme\)$/ })).toBeVisible();
	await expect(sidebar.getByText('Border Colour', { exact: true })).toHaveCount(0);
	await tree.getByRole('treeitem', { name: /^Text/ }).click();
	await expect(sidebar.getByRole('combobox', { name: 'Shadow: None (Theme)' })).toBeVisible();

	// None is none at all: the card loses its padding, and keeps None, not the theme's.
	await tree.getByRole('treeitem', { name: /^Card/ }).click();
	await sidebar.getByRole('combobox', { name: 'Padding: SM (Theme)' }).click();
	await expect(page.getByRole('option', { name: 'SM (Theme)' })).toBeVisible();
	await page.getByRole('option', { name: 'None', exact: true }).click();
	await expect(sidebar.getByRole('combobox', { name: 'Padding: None' })).toBeVisible();
	await expect(card).toHaveCSS('padding-top', '0px');
	// Theme goes back to the theme's.
	await sidebar.getByRole('combobox', { name: 'Padding: None' }).click();
	await page.getByRole('option', { name: 'SM (Theme)' }).click();
	await expect(card).toHaveCSS('padding-top', padding);
});

test('reads a None saved before version 8 as the theme’s (E131)', async ({ page }) => {
	const made = await page.request.post('/api/layouts', {
		data: { version: 7, name: 'Older', components: [{ id: 'k', type: 'card', props: { padding: s('none'), shadow: s('md') } }] }
	});
	const { key } = await made.json();
	const got = await (await page.request.get(`/api/layouts/${key.replace('layout:', '')}`)).json();
	const props = (got.components as { props: Record<string, { value: unknown }> }[])[0].props;
	expect(props.padding.value).toBe('theme');
	expect(props.shadow.value).toBe('md');
});

test('names the theme’s colour, and a pick applies at once (E131)', async ({ page }) => {
	await page.request.post('/api/layouts', {
		data: {
			name: 'Coloured',
			components: [
				{ id: 't', type: 'text', props: { text: s('Plain') } },
				{ id: 'b', type: 'button', props: { label: s('Go') } },
				{ id: 'k', type: 'card', props: { title: s('Outlined'), border: s('sm') } }
			]
		}
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Coloured' }).click();
	const tree = page.getByRole('tree', { name: 'Components' });
	const sidebar = page.locator('.cp');
	const swatch = (label: string) => sidebar.locator('.cc', { has: page.getByRole('combobox', { name: label }) }).locator('.cc-swatch');

	// A Text's Normal is the theme's Text, its swatch the colour it's drawn in.
	await tree.getByRole('treeitem', { name: /^Text/ }).click();
	await expect(sidebar.getByRole('combobox', { name: 'Colour: Text (Theme)' })).toBeVisible();
	const ink = await page.locator('[data-wc="t"] .wn-text').evaluate((el) => getComputedStyle(el).color);
	await expect(swatch('Colour: Text (Theme)')).toHaveCSS('background-color', ink);

	// A Button's is its kind's own; Accent picked shows at once, not after typing settles, and
	// Normal still names the theme's.
	await tree.getByRole('treeitem', { name: /^Button/ }).click();
	const combo = sidebar.getByRole('combobox', { name: 'Colour: Primary (Theme)' });
	await expect(combo).toBeVisible();
	const button = page.locator('[data-wc="b"] .btn-solid');
	const fill = await button.evaluate((el) => getComputedStyle(el).backgroundColor);
	await expect(swatch('Colour: Primary (Theme)')).toHaveCSS('background-color', fill);
	await combo.click();
	await page.getByRole('option', { name: 'Accent', exact: true }).click();
	await expect(button).not.toHaveCSS('background-color', fill, { timeout: 400 });
	await sidebar.getByRole('combobox', { name: 'Colour: Accent' }).click();
	await expect(page.getByRole('option', { name: 'Primary (Theme)' })).toBeVisible();
	await page.keyboard.press('Escape');

	// A Border Colour's Normal is the theme's Border.
	await tree.getByRole('treeitem', { name: /^Card/ }).click();
	await expect(sidebar.getByRole('combobox', { name: 'Border Colour: Border (Theme)' })).toBeVisible();
});
