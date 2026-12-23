/* What the background specs share (backgrounds.spec.ts, background-effects.spec.ts). */

import type { Page } from '@playwright/test';
import { expect, openLayout } from './fixtures.ts';

/** The Layout workspace with its first area made the editor named. */
export async function showEditor(page: Page, editor: string): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: editor, exact: true }).click();
	await expect(page.getByRole('toolbar', { name: `${editor} header` })).toBeVisible();
}

/** Add an effect to the top of the stack shown. */
export async function addEffect(page: Page, effect: string): Promise<void> {
	await page.getByRole('button', { name: 'Add Effect' }).click();
	await page.getByRole('menuitem', { name: effect, exact: true }).click();
}

/** The area showing the editor named. */
export const area = (page: Page, editor: string) =>
	page.locator('[data-area]').filter({ has: page.getByRole('toolbar', { name: `${editor} header` }) });
