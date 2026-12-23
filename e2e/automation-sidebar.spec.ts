/* The Automations editor's sidebar (docs/editors/automations.md#sidebar): a new automation off until
   it has a workflow, the workflow picker with JIG's own folded under JIG and a missing one named so,
   Once starting in the future, and a time zone typed that names none said rather than dropped. */

import type { APIRequestContext, Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

type Info = { enabled: boolean; run: { workflow?: string }; triggers: { repeat?: string; at?: string; timezone?: string }[] };
const info = async (request: APIRequestContext, id: string) => (await (await request.get(`/api/automations/${id}`)).json()) as Info;

async function openAutomations(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Automations', exact: true }).click();
	return page.getByRole('complementary', { name: 'Sidebar' });
}

/** Ctrl+Shift+Z until `done`: a key pressed while the undo before it is still settling is passed
    over, and one with nothing left to redo does nothing. */
async function redoUntil(page: Page, done: () => Promise<boolean>) {
	await expect(async () => {
		await page.keyboard.press('Control+Shift+z');
		expect(await done()).toBe(true);
	}).toPass();
}

/** A workflow asset of the user's own: a copy of a shipped one under another id. */
async function ownWorkflow(request: APIRequestContext): Promise<string> {
	const wf = await (await request.get('/api/workflows/default-summarize')).json();
	expect((await request.put('/api/workflows/my-digest', { data: { ...wf, id: 'my-digest', name: 'My Digest' } })).ok()).toBe(true);
	return 'lib:my-digest:root';
}

test("New is off until it's given a workflow; JIG's own are folded under JIG (QA-103, QA-104)", async ({ page, request }) => {
	const mine = await ownWorkflow(request);
	const sidebar = await openAutomations(page);
	await page.getByRole('toolbar', { name: 'Automations header' }).getByRole('button', { name: 'New', exact: true }).click();
	await expect(sidebar.getByText('Disabled until it has a workflow or an agent to run.')).toBeVisible();
	// Off, it lists no next runs (QA-176); the seven days fit the trigger's card (QA-174).
	await expect(sidebar.getByText('Next runs')).toHaveCount(0);
	const card = (await sidebar.locator('.tf').first().boundingBox())!;
	const sunday = (await sidebar.getByRole('group', { name: 'Days of the week' }).getByRole('button').last().boundingBox())!;
	expect(sunday.x + sunday.width).toBeLessThanOrEqual(card.x + card.width);
	const made = ((await (await request.get('/api/automations')).json()).automations as { id: string; name: string }[]).find((a) => a.name === 'Automation')!;
	expect((await info(request, made.id)).enabled).toBe(false);
	// Assets are listed, so no hint to mark one.
	await expect(sidebar.getByText("Mark a workflow as an asset (the node editor's Node menu) to choose it here.")).toHaveCount(0);

	await sidebar.getByRole('combobox', { name: 'Workflow to run' }).click();
	const listbox = page.getByRole('listbox', { name: 'Workflow to run' });
	await expect(listbox.getByRole('option', { name: 'My Digest' })).toBeVisible();
	await expect(listbox.getByRole('option', { name: /Summarize Text/ })).toHaveCount(0);
	const jig = listbox.getByRole('button', { name: 'JIG', exact: true });
	await expect(jig).toHaveAttribute('aria-expanded', 'false');
	await jig.click();
	await expect(listbox.getByRole('option', { name: /Summarize Text/ })).toBeVisible();
	// Each group is one of the listbox, named by its heading.
	await expect(listbox.getByRole('group', { name: 'JIG', exact: true }).getByRole('option', { name: /Summarize Text/ })).toBeVisible();
	await listbox.getByRole('option', { name: 'My Digest' }).click();
	await expect.poll(async () => (await info(request, made.id)).enabled).toBe(true);
	expect((await info(request, made.id)).run.workflow).toBe(mine);
	await expect(sidebar.getByText('Next runs')).toBeVisible();
	// Undo takes Enabled back with the workflow, and redo brings both.
	await expect(sidebar.getByRole('checkbox', { name: 'Enabled' })).toBeChecked();
	await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await info(request, made.id)).run.workflow ?? null).toBe(null);
	expect((await info(request, made.id)).enabled).toBe(false);
	await redoUntil(page, async () => (await info(request, made.id)).run.workflow === mine);
	expect((await info(request, made.id)).enabled).toBe(true);

	// Its workflow deleted: Missing, never its key.
	expect((await request.delete('/api/workflows/my-digest')).ok()).toBe(true);
	await expect(sidebar.getByRole('combobox', { name: 'Workflow to run' })).toHaveText(/Missing/);
	await expect(sidebar.getByText('lib:my-digest:root')).toHaveCount(0);
});

test('Once starts an hour on, and a time zone that names none is said, not saved (QA-96, QA-102)', async ({ page, request }) => {
	const made = await (await request.post('/api/automations', { data: { name: 'Zoned', enabled: false, triggers: [{ kind: 'schedule', repeat: 'days', days: [0], times: ['08:00'] }] } })).json();
	const sidebar = await openAutomations(page);
	await page.getByText('Zoned', { exact: true }).first().click();

	await sidebar.getByText('Once', { exact: true }).click();
	await expect.poll(async () => (await info(request, made.id)).triggers[0].repeat).toBe('once');
	const at = (await info(request, made.id)).triggers[0].at!;
	expect(new Date(at).getTime()).toBeGreaterThan(Date.now() + 30 * 60_000);
	await expect(sidebar.getByText("It won't run again")).toHaveCount(0);

	const zone = sidebar.getByRole('combobox', { name: 'Time zone' });
	await zone.fill('Mars/Olympus');
	await zone.blur();
	await expect(sidebar.locator('[data-tooltip*="isn\'t a time zone"]')).toHaveCount(1);
	expect((await info(request, made.id)).triggers[0].timezone ?? '').toBe('');
	// Enter takes the one zone the text is part of, in any case.
	await zone.fill('toronto');
	await zone.press('Enter');
	await expect.poll(async () => (await info(request, made.id)).triggers[0].timezone).toBe('America/Toronto');
});

test("only JIG's own workflows: the hint says to mark one of the user's (QA-103)", async ({ page }) => {
	const sidebar = await openAutomations(page);
	await page.getByRole('toolbar', { name: 'Automations header' }).getByRole('button', { name: 'New', exact: true }).click();
	await expect(sidebar.getByText("Mark a workflow as an asset (the node editor's Node menu) to choose it here.")).toBeVisible();
	// The sidebar's tag fields are the window's undo steps; Ctrl+Z there is the window's.
	await expect(sidebar.getByRole('textbox', { name: 'At' })).toHaveAttribute('data-window-undo', '');
});

/** The wall-clock time `ms` from now in `zone`, as the trigger keeps it. */
const wallIn = (zone: string, ms: number) => {
	const p = Object.fromEntries(
		new Intl.DateTimeFormat('en-CA', { timeZone: zone, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
			.formatToParts(new Date(Date.now() + ms))
			.map((x) => [x.type, x.value])
	);
	return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;
};

test("Once starts an hour on in the trigger's own time zone; Enter on a zone saved makes no step (QA-96)", async ({ page, request }) => {
	// A zone far from any the browser could be in.
	const zone = 'Pacific/Kiritimati';
	const made = await (await request.post('/api/automations', { data: { name: 'Far', enabled: false, triggers: [{ kind: 'schedule', repeat: 'days', days: [0], times: ['08:00'] }] } })).json();
	const sidebar = await openAutomations(page);
	await page.getByText('Far', { exact: true }).first().click();

	const field = sidebar.getByRole('combobox', { name: 'Time zone' });
	await field.fill(zone);
	await expect.poll(async () => (await info(request, made.id)).triggers[0].timezone).toBe(zone);
	// Enter on the zone already saved: nothing more to undo than the change itself.
	await field.press('Enter');
	await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
	// Its step pushed once the engine's answer is in.
	await page.waitForTimeout(500);
	await page.keyboard.press('Control+z');
	await expect.poll(async () => (await info(request, made.id)).triggers[0].timezone ?? '').toBe('');
	await redoUntil(page, async () => (await info(request, made.id)).triggers[0].timezone === zone);

	await sidebar.getByText('Once', { exact: true }).click();
	await expect.poll(async () => (await info(request, made.id)).triggers[0].repeat).toBe('once');
	const at = (await info(request, made.id)).triggers[0].at!;
	expect(at >= wallIn(zone, 55 * 60_000) && at <= wallIn(zone, 65 * 60_000)).toBe(true);
});
