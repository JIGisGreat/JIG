/* The tray (docs/editors/window/tray.md): the clock and Notifications at the right of the top
   bar, a task coming due toasted under it and listed in its pop-up, opened from there, and Do Not
   Disturb; its icons on one side of the clock and the speaker's volumes; the footer's pop-up is System Notifications. */

import { expect, openLayout, test } from './fixtures.ts';

const pad = (n: number) => String(n).padStart(2, '0');
const local = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;

test('a task coming due is toasted under the tray, listed and opened from it', async ({ page, request }) => {
	await openLayout(page);
	const tray = page.getByRole('button', { name: 'Notifications', exact: true });
	await expect(tray).toBeVisible();
	await expect(tray).toHaveText(/\d:\d\d/);

	const due = local(new Date(Date.now() - 60_000));
	await request.post('/api/tasks', { data: { title: 'Send the report', due } });
	// Its time a minute ago: it was due (QA-132), or overdue just after midnight.
	const toast = page.locator('.toaster-top-right').getByText(/“Send the report” (was due at|is overdue)/);
	await expect(toast).toBeVisible();
	await expect(tray.getByText('1', { exact: true })).toBeVisible();

	await tray.click();
	const panel = page.locator('.tp');
	await expect(panel.locator('.tp-day')).toHaveText(new Date().toLocaleDateString('en-CA', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' }));
	await panel.getByText('Do Not Disturb').click();
	await expect(tray).toHaveAttribute('data-tooltip', /Do Not Disturb is on/);

	// Do Not Disturb: a new one is listed, not toasted.
	await request.post('/api/tasks', { data: { title: 'Call back', due } });
	await expect(panel.getByRole('button', { name: /“Call back” (was|is)/ })).toBeVisible();
	await expect(page.locator('.toaster-top-right').getByText(/“Call back”/)).toHaveCount(0);

	await panel.getByRole('button', { name: /“Send the report” (was|is)/ }).click();
	await expect(page.getByRole('textbox', { name: 'Title' }).first()).toHaveValue('Send the report');
	await page.getByRole('button', { name: 'Done', exact: true }).click();
	await tray.click();
	await expect(panel.getByRole('button', { name: /“Send the report” (was|is)/ })).toHaveCount(0);
	await panel.getByRole('button', { name: 'Clear All' }).click();
	await expect(panel.getByText('No notifications')).toBeVisible();
});

test("the status bar's pop-up is System Notifications", async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'System Notifications' }).click();
	await expect(page.getByRole('dialog', { name: 'System Notifications' })).toBeVisible();
});

test("the tray's icons are on one side, the project's, the speaker's and the bell, then the clock (E111)", async ({ page }) => {
	await openLayout(page);
	const bar = page.getByRole('toolbar', { name: 'Top bar' });
	const x = async (name: string) => (await bar.getByRole('button', { name, exact: true }).boundingBox())!.x;
	const tray = bar.getByRole('button', { name: 'Notifications', exact: true });
	const bell = (await tray.locator('.tr-bell').boundingBox())!.x;
	const clock = (await tray.locator('.tr-clock').boundingBox())!.x;
	expect(await x('Project')).toBeLessThan(await x('Volume'));
	expect(await x('Volume')).toBeLessThan(bell);
	expect(bell).toBeLessThan(clock);

	// The speaker's pop-out is the volumes; the tray's pop-up no longer has them.
	// Centred under the speaker where there's room, and only moved inside the window where not.
	const speaker = bar.getByRole('button', { name: 'Volume', exact: true });
	const volumes = page.getByRole('dialog', { name: 'Volume' });
	const middle = (b: { x: number; width: number }) => b.x + b.width / 2;
	await speaker.click();
	await expect(volumes.getByRole('slider', { name: 'Master Volume' })).toBeVisible();
	expect(Math.abs(middle((await volumes.boundingBox())!) - middle((await speaker.boundingBox())!))).toBeLessThan(1);
	await page.keyboard.press('Escape');
	await expect(volumes).toHaveCount(0);
	await page.setViewportSize({ width: 600, height: 700 });
	await speaker.click();
	const edge = (await volumes.boundingBox())!;
	expect(edge.x + edge.width).toBeCloseTo(600 - 4, 0);
	await page.keyboard.press('Escape');
	await expect(volumes).toHaveCount(0);
	await page.setViewportSize({ width: 1400, height: 850 });
	await speaker.click();
	await tray.click();
	await expect(page.getByRole('dialog', { name: 'Volume' })).toHaveCount(0);
	await expect(page.locator('.tp').getByRole('slider')).toHaveCount(0);
});
