/* The top bar's workspaces (docs/editors/window/workspaces.md#workspaces): the tab gone to kept
   in view, the list of them all when they don't fit, File › Add going to a workspace that shows
   the editor, and a new install's names in its language. Then a new catalogue's name typed at
   once, and text that isn't translated isolated from the line around it. */

import type { Page } from '@playwright/test';
import { pseudo } from '../src/lib/i18n/translate.ts';
import { expect, make, openLayout, test } from './fixtures.ts';

const tabs = (page: Page) => page.getByRole('tablist', { name: 'Workspaces' }).getByRole('tab');

test('a workspace gone to is kept in view, and the list of them all is there when they don’t fit (QA-134, Q-29b)', async ({ page }) => {
	await page.setViewportSize({ width: 760, height: 700 });
	await openLayout(page);
	const all = page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'All workspaces' });
	await expect(all).toHaveCount(0);
	const add = page.getByRole('menu', { name: 'Add Workspace' });
	for (let i = 0; i < 9; i++) {
		await page.getByRole('button', { name: 'Add workspace' }).click();
		await add.getByRole('tab', { name: 'Duplicate Current', exact: true }).click();
		await expect(add).toHaveCount(0);
	}
	await expect(tabs(page)).toHaveCount(11);
	await expect(tabs(page).last()).toBeInViewport({ ratio: 1 });
	await expect(all).toBeVisible();

	// Home, gone to from the list, is scrolled back into view whole.
	await all.click();
	await page.getByRole('menuitem', { name: 'Home', exact: true }).click();
	await expect(tabs(page).first()).toHaveAttribute('aria-selected', 'true');
	await expect(tabs(page).first()).toBeInViewport({ ratio: 1 });
	// And by key, to the last.
	await page.getByRole('toolbar', { name: 'Top bar' }).hover();
	await page.keyboard.press('Control+PageUp');
	await expect(tabs(page).last()).toHaveAttribute('aria-selected', 'true');
	await expect(tabs(page).last()).toBeInViewport({ ratio: 1 });
});

test('File › Add goes to a workspace that shows the editor, rather than taking an area (Q-29a)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Add workspace' }).click();
	const add = page.getByRole('menu', { name: 'Add Workspace' });
	await add.getByRole('menuitem', { name: 'Agents', exact: true }).click();
	await expect(page.getByRole('tab', { name: 'Agents' })).toHaveAttribute('aria-selected', 'true');
	await page.getByRole('tab', { name: 'Layout' }).click();

	await make(page, 'Agent');
	await expect(page.getByRole('tab', { name: 'Agents' })).toHaveAttribute('aria-selected', 'true');
	await expect(page.getByRole('toolbar', { name: 'Agents header' })).toBeVisible();
	// Layout keeps its node editor.
	await page.getByRole('tab', { name: 'Layout' }).click();
	await expect(page.getByRole('toolbar', { name: 'Node Editor header' })).toBeVisible();
	await expect(page.getByRole('toolbar', { name: 'Agents header' })).toHaveCount(0);
});

test("a new install's workspaces are named in its language, and Home is always the language shown (Q-29c, QA-152)", async ({ page }) => {
	await page.addInitScript(() => localStorage.setItem('jig-translation', JSON.stringify({
		language: 'qps-ploc',
		translate: { interface: true, tooltips: true, messages: true, new_data: true }
	})));
	await page.goto('/');
	const shown = page.getByRole('tablist', { name: pseudo('Workspaces') }).getByRole('tab');
	await expect(shown).toHaveText([pseudo('Home'), pseudo('Layout')], { timeout: 30_000 });
});

test('New Catalogue gives its name in the tree the caret (QA-137)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	const header = page.getByRole('toolbar', { name: 'Resource Manager header' });
	await header.getByRole('button', { name: 'New', exact: true }).click();
	await page.getByRole('menuitem', { name: 'New Catalogue', exact: true }).click();
	await expect(page.getByRole('textbox', { name: 'Catalogue name' })).toBeFocused();
});

test("text that isn't translated is isolated from the line around it, written either way (QA-151)", async ({ page }) => {
	await openLayout(page);
	const bidi = await page.evaluate(() => {
		const el = document.createElement('span');
		el.setAttribute('translate', 'no');
		document.body.append(el);
		const got = getComputedStyle(el).unicodeBidi;
		el.remove();
		return got;
	});
	expect(bidi).toBe('plaintext');
	await expect(page.getByRole('toolbar', { name: 'Node Editor header' }).getByRole('textbox', { name: 'Workflow name' })).toHaveAttribute('dir', 'auto');
});

test('an automation’s switch is named for what it does (QA-149)', async ({ page }) => {
	await openLayout(page);
	await make(page, 'Automation');
	await expect(page.getByRole('checkbox', { name: 'Run “Automation” on its triggers', exact: true }).first()).toBeAttached();
	// And the fields QA named with it: an agent's Name, and Resolution Scale.
	await make(page, 'Agent');
	await expect(page.locator('[data-area]').getByRole('textbox', { name: 'Name', exact: true }).first()).toBeVisible();
	await page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'Edit', exact: true }).click();
	await page.getByRole('menuitem', { name: /^Preferences…/ }).click();
	await page.getByRole('tab', { name: 'Interface', exact: true }).click();
	await expect(page.getByRole('dialog', { name: 'Preferences' }).getByLabel('Resolution Scale', { exact: true })).toBeVisible();
});

test('a narrow window’s status bar shows only whole hints, and a narrow list keeps its names (QA-138, QA-139)', async ({ page }) => {
	await page.setViewportSize({ width: 820, height: 700 });
	await openLayout(page);
	await page.locator('.svelte-flow__pane').hover();
	const cut = await page.locator('.sb-hints').evaluate((el) => {
		const box = el.getBoundingClientRect();
		return [...el.querySelectorAll<HTMLElement>('.sb-hint')].filter((h) => {
			const r = h.getBoundingClientRect();
			const shown = r.top < box.bottom && r.bottom > box.top;
			return shown && (r.right > box.right + 0.5 || r.left < box.left - 0.5);
		}).length;
	});
	expect(cut).toBe(0);

	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.locator('label[data-tooltip="List"]').click();
	// At 600 px the list has about 25rem: its other columns give way before the name's 6rem.
	await page.setViewportSize({ width: 600, height: 700 });
	const name = page.getByRole('listbox', { name: 'Resources' }).getByRole('option').first().locator('.lc').first();
	await expect.poll(async () => (await name.boundingBox())!.width).toBeGreaterThanOrEqual(6 * 16 - 1);
});
